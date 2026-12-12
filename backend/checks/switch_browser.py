"""Regression for an in-flight answer that arrives after switching conversations."""
import os
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

ui, api = os.environ["ARAN_VERIFY_UI"], os.environ["ARAN_VERIFY_API"]
assert all(urlsplit(url).hostname in {"127.0.0.1", "localhost"} for url in (ui, api))
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    context = browser.new_context()
    # The actual backend processes both incidents. Delay delivery of one response to React.
    context.add_init_script("""const send = window.fetch;
        window.fetch = async (...args) => {
          const response = await send(...args);
          if (args[1]?.method === 'POST' && response.url.endsWith('/messages')) {
            await new Promise(resolve => { window.releaseTestTurn = resolve; });
          }
          return response;
        };""")
    target = api + "/api/v1/incidents"
    first, second = [context.request.post(target, data={}).json()["id"] for _ in range(2)]
    page = context.new_page()
    page.goto(ui + "/c/" + first)
    page.locator("#chat-input").fill("What documents should I prepare for a complaint?")
    page.get_by_role("button", name="Send message").click()
    page.wait_for_function("typeof window.releaseTestTurn === 'function'")
    with page.expect_response(lambda r:r.url.endswith(f"/{second}/messages")):
        page.locator(f'a[href="/c/{second}"]').click()
    expect(page).to_have_url(ui + "/c/" + second)
    expect(page.locator("#chat-input")).to_be_visible()
    expect(page.get_by_role("button",name="Clear this conversation")).to_be_disabled()
    page.evaluate("window.releaseTestTurn()")
    # Drain the real fetch continuation and UI update before checking the new conversation.
    page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
    expect(page.locator("a[href*='Crime_AuthoLogin']")).to_have_count(0)
    assert not context.request.get(f"{target}/{second}/messages").json()["items"]
    print("PASS late reply stayed in its originating conversation")
    browser.close()
