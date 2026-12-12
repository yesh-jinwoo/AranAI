"""Desktop navigation and partial incident edits on a disposable local frontend."""
import os
import re
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
ui = os.environ["ARAN_VERIFY_UI"]
assert urlsplit(ui).hostname in {"127.0.0.1", "localhost"}

with sync_playwright() as p:
    browser=p.chromium.launch(channel="chrome")
    page=browser.new_page()
    page.set_default_timeout(8000)
    page.goto(ui)
    def btn(name):
        return page.get_by_role("button",name=name,exact=True)
    textbox=page.locator("#chat-input")
    expect(btn("Send message")).to_be_disabled()
    starters=page.get_by_label("Example starting points").get_by_role("button")
    for starter in starters.all():
        starter.click()
        expect(textbox).to_have_value(starter.inner_text())
    print("PASS",starters.count(),"starters",flush=True)
    btn("Collapse sidebar").click()
    btn("Expand sidebar").click()
    textbox.fill("I lost INR 1500 on PhonePe.")
    textbox.press("Shift+Enter")
    assert "\n" in textbox.input_value()
    with page.expect_response(lambda r:r.url.endswith("/messages") and r.request.method=="POST"):
        textbox.press("Enter")
    btn("Details").click()
    btn("Review and edit details").first.click()
    page.get_by_label("Platform or service").fill("Paytm")
    with page.expect_request(lambda request: request.method == "PATCH") as saved:
        btn("Save changes").click()
    assert set(saved.value.post_data_json) == {"platform","expectedVersion"}
    assert saved.value.post_data_json["platform"] == "Paytm"
    btn("Details").click()
    btn("Generate draft").click()
    draft=page.get_by_role("dialog",name="Draft report preview")
    expect(draft).to_be_visible()
    draft.get_by_role("button",name=re.compile("regenerate draft",re.I)).click()
    draft.get_by_role("button",name="Close",exact=True).click()
    btn("Review report").click()
    sheet=page.get_by_role("dialog",name="Report review",exact=True)
    sheet.get_by_role("button",name="Edit draft").click()
    sheet.get_by_label("Sequence of events").fill("Synthetic purchase followed by a call to my bank.")
    sheet.get_by_role("button",name="Save draft").click()
    sheet.get_by_role("button",name="Confirm reviewed report").click()
    expect(sheet.get_by_role("button",name="Save as PDF")).to_be_visible()
    sheet.get_by_role("button",name="Close",exact=True).click()
    btn("Clear this conversation").click()
    btn("Cancel").click()
    btn("Clear this conversation").click()
    btn("Clear conversation").click()
    page.reload()
    expect(btn("Clear this conversation")).to_be_disabled()
    page.get_by_role("button",name=re.compile("^Delete conversation:")).first.click()
    btn("Delete conversation").click()
    expect(page.get_by_role("heading",name="How can ARAN AI help you today?")).to_be_visible()
    print("PASS sidebar, composer, incident editing, draft regeneration, worksheet edit/confirmation, clear, reload and delete",flush=True)
    browser.close()
