"""Synthetic smoke test for the loopback-only TLS rehearsal. No session output."""

import base64
import hashlib
import os
import ssl
import subprocess
from pathlib import Path
from time import monotonic
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

ORIGIN = "https://localhost:8443"
API = ORIGIN + "/api/v1"


def submit(page, text):
    page.locator("#chat-input").fill(text)
    start = monotonic()
    with page.expect_response(
        lambda r: (
            r.url.startswith(API + "/incidents/")
            and r.url.endswith("/messages")
            and r.request.method == "POST"
        ),
        timeout=140000,
    ) as event:
        page.get_by_role("button", name="Send message").click()
    response = event.value
    assert response.ok and response.headers["cache-control"] == "no-store"
    messages = response.json()["messages"]
    if os.getenv("ARAN_REQUIRE_GENERATION") == "1" and text.startswith("Where can I file"):
        if not any(m["generation"] == "ollama" for m in messages):
            raise RuntimeError("Expected accepted Ollama generation, got " + str([m["generation"] for m in messages]))
    snippet = messages[-1]["content"].removeprefix("1. ").splitlines()[0][:24]
    page.get_by_text(snippet, exact=False).last.wait_for()
    print(
        "turn",
        round(monotonic() - start, 3),
        "s",
        [m["generation"] for m in messages],
        flush=True,
    )
    return response.url, "\n".join(m["content"] for m in messages)


def smoke(browser):
    owner = browser.new_context()
    other = browser.new_context()
    page = owner.new_page()
    ui = page.goto(ORIGIN)
    assert ui.ok and "connect-src 'self';" in ui.headers["content-security-policy"]
    for header, value in (
        ("x-frame-options", "DENY"),
        ("x-content-type-options", "nosniff"),
        ("referrer-policy", "no-referrer"),
    ):
        assert ui.headers[header] == value
    history, _ = submit(page, "I lost INR 4920 in a UPI scam yesterday.")
    cookie = next(c for c in owner.cookies() if c["name"] == "aran_session")
    assert cookie["secure"] and cookie["httpOnly"] and cookie["sameSite"] == "Strict"
    assert "aran_session" not in page.evaluate("document.cookie")
    assert other.request.get(history).status == 404
    assert other.request.delete(history).status == 404
    assert (
        owner.request.post(
            API + "/incidents",
            data={"source": "web"},
            headers={"Origin": "https://unrelated.invalid"},
        ).status
        == 403
    )
    assert owner.request.get(history).ok
    url, reply = submit(page, "How much did I lose?")
    assert history == url and "4920" in reply
    url, reply = submit(page, "Where can I file a complaint about this?")
    assert history == url and "https://cybercrime.gov.in/" in reply
    assert any(
        "4920" in message["content"]
        for message in owner.request.get(history).json()["items"]
    )
    print(
        "PASS TLS, browser, cookies, isolation, origin, recall, reporting and persistence"
    )


if __name__ == "__main__":
    cert = Path(os.environ["ARAN_QA_TLS"]) / "local.crt"
    context = ssl.create_default_context(cafile=str(cert))
    with urlopen(API + "/health", context=context, timeout=10) as response:
        assert response.status == 200
    public = subprocess.check_output(
        ["openssl", "x509", "-in", str(cert), "-pubkey", "-noout"]
    )
    der = subprocess.check_output(
        ["openssl", "pkey", "-pubin", "-outform", "der"], input=public
    )
    pin = base64.b64encode(hashlib.sha256(der).digest()).decode()
    os.environ["NODE_EXTRA_CA_CERTS"] = str(cert)
    with sync_playwright() as p:
        chrome = p.chromium.launch(
            channel="chrome", args=["--ignore-certificate-errors-spki-list=" + pin]
        )
        try:
            smoke(chrome)
        finally:
            chrome.close()
