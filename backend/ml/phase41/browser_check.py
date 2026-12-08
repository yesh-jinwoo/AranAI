"""Drive a fresh local Chrome profile against the isolated stack in README.md."""
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.request import urlopen
from uuid import UUID

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from websockets.sync.client import connect
from app.models.domain import Incident


def smoke(socket, db_url):
    sequence = 0
    responses = []

    def call(method, params=None):
        nonlocal sequence
        sequence += 1
        socket.send(json.dumps({"id": sequence, "method": method, "params": params or {}}))
        while True:
            message = json.loads(socket.recv(timeout=10))
            if message.get("method") == "Network.responseReceived":
                event = message["params"]
                url = event["response"]["url"]
                if event["type"] == "Fetch" and url.startswith("http://127.0.0.1:38612/api/v1/incidents/") and url.endswith("/messages"):
                    responses.append(event)
            if message.get("id") == sequence:
                if "error" in message:
                    raise RuntimeError(message["error"]["message"])
                return message["result"]

    def js(expression):
        return call("Runtime.evaluate", {"expression": expression, "returnByValue": True})["result"].get("value")

    def wait(expression):
        deadline = monotonic() + 15
        while monotonic() < deadline:
            if js(expression):
                return
            sleep(.1)
        raise RuntimeError("Timed out waiting for the frontend")

    call("Network.enable")
    call("Page.navigate", {"url": "http://127.0.0.1:38611"})
    wait("!!document.querySelector('#chat-input')")
    js("document.querySelector('#chat-input').focus()")
    call("Input.insertText", {"text": "My Instagram is posting stories without me"})
    wait("""!document.querySelector('button[aria-label="Send message"]').disabled""")
    js("""document.querySelector('button[aria-label="Send message"]').click()""")
    wait("document.querySelector('#classification-heading')?.textContent.includes('Social Media')")
    for event in responses:
        data = json.loads(call("Network.getResponseBody", {"requestId": event["requestId"]})["body"])
        proposal = data.get("classification")
        if not proposal:
            continue
        assert event["response"]["status"] == 200 and proposal["category"]["code"] == "social_media_hacking"
        incident_id = UUID(event["response"]["url"].split("/")[-2])
        with Session(create_engine(db_url)) as db:
            context = db.get(Incident, incident_id).conversation_context
            assert context["category_method"] == "prototype_ml"
            assert context["category_confidence"] == proposal["confidence"]
        print("PASS: Chrome rendered the live ML proposal and PostgreSQL stored its score.", proposal["confidence"])
        return
    raise RuntimeError("No live API classification response")


def main():
    db_url = os.environ["TEST_DATABASE_URL"]
    with TemporaryDirectory(prefix="aran-chrome-") as directory:
        chrome = subprocess.Popen(["google-chrome", "--headless=new", "--disable-background-networking",
                                   "--no-first-run", "--remote-debugging-port=0",
                                   f"--user-data-dir={directory}", "about:blank"],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            port_file = Path(directory) / "DevToolsActivePort"
            for _ in range(100):
                if port_file.exists():
                    break
                sleep(.1)
            port = port_file.read_text().splitlines()[0]
            with urlopen(f"http://127.0.0.1:{port}/json/list", timeout=5) as response:
                pages = json.load(response)
            page = next(p for p in pages if p["type"] == "page")
            with connect(page["webSocketDebuggerUrl"], proxy=None) as socket:
                smoke(socket, db_url)
                socket.send(json.dumps({"id": 100000, "method": "Browser.close"}))
                chrome.wait(timeout=10)
        finally:
            if chrome.poll() is None:
                chrome.terminate()
            chrome.wait(timeout=15)


if __name__ == "__main__":
    main()
