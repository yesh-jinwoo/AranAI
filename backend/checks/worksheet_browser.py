"""Synthetic worksheet checks for ops/start-demo.sh. Each run creates a new session."""
from playwright.sync_api import expect, sync_playwright

UI = "http://localhost:5173"
API = "http://localhost:18000/api/v1/incidents"


def check(page):
    page.set_default_timeout(8000)
    api = page.context.request
    created = api.post(API, data={"source": "web"})
    assert created.status == 201
    key = created.json()["id"]
    path = f"{API}/{key}"

    def change(**fields):
        assert api.patch(path, data=fields).ok

    def click(name):
        page.get_by_role("button", name=name, exact=True).click()

    change(description="Synthetic test incident", platform="Gmail")
    page.goto(f"{UI}/c/{key}")
    dialog = page.get_by_role("dialog", name="Report review", exact=True)
    click("Review report")
    click("Edit draft")
    dialog.get_by_label("Incident narrative").fill("Reviewed synthetic narrative")
    click("Save draft")
    click("Confirm reviewed report")
    expect(dialog.get_by_text("Save as PDF")).to_be_visible()
    change(platform="Outlook")
    click("Save as PDF")
    expect(dialog.get_by_text("Your incident has changed")).to_be_visible()
    expect(dialog.get_by_text("Copy filing details")).to_have_count(0)
    expect(dialog.get_by_text("Update draft")).to_be_disabled()
    dialog.get_by_label("Keep draft · Reviewed synthetic narrative").check()
    expect(dialog.get_by_text("Update draft")).to_be_disabled()
    dialog.get_by_label("Use latest · Outlook").check()
    # Another tab updates the incident while the first comparison is open.
    change(platform="WhatsApp")
    click("Update draft")
    expect(dialog.get_by_label("Use latest · WhatsApp")).to_be_visible()
    expect(dialog.get_by_text("Update draft")).to_be_disabled()
    expect(dialog.get_by_label("Keep draft · Reviewed synthetic narrative")).not_to_be_checked()
    dialog.get_by_label("Keep draft · Reviewed synthetic narrative").check()
    dialog.get_by_label("Use latest · WhatsApp").check()
    click("Update draft")
    expect(dialog.get_by_text("Confirm reviewed report")).to_be_visible()
    expect(dialog.get_by_text("Save as PDF")).to_have_count(0)
    page.reload()
    click("Review report")
    expect(dialog.get_by_text("Reviewed synthetic narrative", exact=True)).to_be_visible()
    expect(dialog.get_by_text("WhatsApp", exact=True)).to_be_visible()
    click("Edit draft")
    narrative = dialog.get_by_role("textbox", name="Incident narrative", exact=True)
    narrative.fill("My unsaved account")
    saved = api.get(path + "/report").json()
    competing = api.patch(path + "/report", data={
        "revision": saved["revision"],
        "changes": {"description": "Other tab account", "timeline": "Other tab timeline"},
    })
    assert competing.ok
    click("Save draft")
    click("Review latest version")
    expect(narrative).to_have_value("My unsaved account")
    expect(dialog.get_by_label("Sequence of events")).to_have_value("Other tab timeline")
    expect(dialog.get_by_text("Save draft")).to_be_disabled()
    click("Keep my text")
    click("Save draft")
    expect(dialog.get_by_text("Confirm reviewed report")).to_be_visible()
    expect(dialog.get_by_text("My unsaved account", exact=True)).to_be_visible()
    expect(dialog.get_by_text("Other tab timeline", exact=True)).to_be_visible()
    print("PASS concurrent draft edit recovery and preservation of unrelated edits")
    print("PASS stale print blocked, explicit choices, draft persistence and reapproval required")


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        try:
            check(browser.new_page(extra_http_headers={"Origin": UI}))
        finally:
            browser.close()
