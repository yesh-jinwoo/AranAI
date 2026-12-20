"""Local synthetic Chrome voice test. Pass a six-second WAV saying 'My account was hacked.'"""

import sys
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


def smoke(browser):
    page = browser.new_page(viewport={"width": 360, "height": 740})
    sends = []
    remote = []

    def observe(request):
        if request.method not in {"GET", "OPTIONS", "HEAD"}:
            sends.append(request.method)
        if urlsplit(request.url).hostname not in {"localhost", "127.0.0.1"}:
            remote.append(request.resource_type)

    page.on("request", observe)
    page.goto("http://localhost:5173", wait_until="networkidle")
    field = page.locator("#chat-input")
    button = page.get_by_label("Start voice typing")
    stop = page.get_by_label("Stop voice typing")
    start = monotonic()
    button.click()
    stop.wait_for(timeout=120000)
    page.wait_for_timeout(5200)
    stop.click()
    page.get_by_text("Undo dictation").wait_for(timeout=95000)
    print("ready for review", round(monotonic() - start, 3), "s", flush=True)
    assert field.input_value().lower().strip(". ") == "my account was hacked"
    assert not sends and not remote
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    field.fill(field.input_value() + " It was Instagram.")
    with page.expect_response(
        lambda r: r.url.endswith("/messages") and r.request.method == "POST",
        timeout=140000,
    ) as event:
        page.get_by_label("Send message").click()
    reply = event.value
    assert reply.ok and reply.json()["messages"]
    assert "It was Instagram." in reply.request.post_data
    page.get_by_label("Start voice typing").wait_for()
    field.fill("Keep this draft")
    count = len(sends)
    button.click()
    stop.wait_for(timeout=120000)
    page.get_by_text("Cancel", exact=True).click()
    assert field.input_value() == "Keep this draft" and len(sends) == count
    assert not remote
    print(
        "PASS recognition, no automatic POST, manual edit and send, API response, in-chat cancel"
    )


if __name__ == "__main__":
    clip = Path(sys.argv[1]).resolve(strict=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="chrome",
            args=[
                "--use-fake-device-for-media-stream",
                "--use-fake-ui-for-media-stream",
                f"--use-file-for-fake-audio-capture={clip}%",
            ],
        )
        try:
            smoke(browser)
        finally:
            browser.close()
