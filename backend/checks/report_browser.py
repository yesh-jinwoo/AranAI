"""Exercise the actual review and download controls on a disposable API-mode UI."""
import os
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import expect, sync_playwright

ui = os.environ["ARAN_VERIFY_UI"]
assert urlsplit(ui).hostname in {"localhost", "127.0.0.1"}
output = Path(os.environ["ARAN_VERIFY_OUTPUT"])
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    for locale, narrative in [
        ("en", "I lost INR 4200 through an unauthorized payment on PhonePe."),
        ("ta", "எனது அனுமதியின்றி பணம் எடுக்கப்பட்டது. எனது வங்கிக்குத் தெரிவித்தேன்."),
    ]:
        page = browser.new_page()
        page.goto(ui)
        page.locator("#chat-input").fill(narrative)
        with page.expect_response(lambda r: r.url.endswith("/messages") and r.request.method == "POST") as sent:
            page.get_by_role("button", name="Send message").click()
        assert sent.value.status == 200
        if locale == "ta":
            page.locator("#chat-input").fill("Please switch to Tamil")
            with page.expect_response(lambda r: r.url.endswith("/messages") and r.request.method == "POST"):
                page.get_by_role("button", name="Send message").click()
        page.set_viewport_size({"width":390, "height":844})
        page.get_by_role("button", name="Details", exact=True).click()
        page.set_viewport_size({"width":1280, "height":900})
        expect(page.get_by_role("dialog")).to_be_visible()
        page.get_by_role("button", name="Review & approve", exact=False).click()
        dialog = page.get_by_role("dialog", name="Interactive report review")
        expect(dialog).to_be_visible(timeout=30000)
        expect(dialog.get_by_role("button", name="Download PDF").first).to_be_disabled()
        for link in dialog.get_by_role("navigation").get_by_role("link").all():
            link.click()
        dialog.get_by_role("button", name="Edit report").click()
        dialog.get_by_label("Report title").fill("Payment review" if locale == "en" else "பணப் பரிவர்த்தனை அறிக்கை")
        with page.expect_request(lambda r: r.method == "PATCH" and "/reports/" in r.url) as edited:
            dialog.get_by_role("button", name="Save changes").click()
        assert edited.value.post_data_json["narrative"].keys() == {"title"}
        assert "facts" not in edited.value.post_data_json
        expect(dialog.get_by_text("Changes saved and validated.")).to_be_visible()
        for box in dialog.get_by_role("checkbox").all():
            box.check()
        dialog.get_by_role("button", name="Approve report").click()
        download = dialog.get_by_role("button", name="Download PDF").first
        expect(download).to_be_enabled()
        with page.expect_download() as received:
            download.click()
        path = output / f"{locale}.pdf"
        received.value.save_as(path)
        assert path.read_bytes().startswith(b"%PDF-")
        print(locale, path.stat().st_size, "bytes exported", flush=True)
        page.context.close()
    browser.close()
