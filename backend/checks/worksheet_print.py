"""Exercise confirmed worksheet printing with synthetic data and headless Chrome."""
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright
from checks.worksheet_browser import API, UI


def extract(pdf):
    return subprocess.check_output(["pdftotext", str(pdf), "-"], text=True)


def run(browser, folder, language, narrative):
    page = browser.new_page(extra_http_headers={"Origin": UI})
    page.set_default_timeout(10000)
    client = page.context.request
    key = client.post(API, data={"source": "web"}).json()["id"]
    path = f"{API}/{key}"
    assert client.patch(path, data={"description": "PrivateChatMarker", "platform": "WhatsApp"}).ok
    # Replace the OS print dialog only. Render with real print CSS via Chrome.
    page.add_init_script("window.print = () => document.body.dataset.printRequested = 'yes'")
    page.goto(f"{UI}/c/{key}")

    def click(label):
        page.get_by_role("button", name=label, exact=True).click()

    click("Review report")
    sheet = page.get_by_role("dialog", name="Report review", exact=True)
    click("Edit draft")
    sheet.get_by_label("Incident narrative").fill(narrative)
    click("Save draft")
    expect(sheet.get_by_text("Confirm reviewed report")).to_be_visible()
    pdf = folder / f"{language}.pdf"
    page.pdf(path=pdf, prefer_css_page_size=True)
    assert not extract(pdf).strip(), "Draft visible in native print"
    click("Confirm reviewed report")
    click("Save as PDF")
    page.wait_for_selector("body[data-print-requested=yes]", state="attached")
    page.pdf(path=pdf, prefer_css_page_size=True)
    text = extract(pdf)
    assert "PrivateChatMarker" not in text and "Edit draft" not in text
    assert "WhatsApp" in text and "Confirmed" in text and "FinalMarker" in text
    assert "cybercrime.gov.in" in text
    assert all(part.strip() for part in text.rstrip("\f").split("\f"))
    pages = text.rstrip("\f").split("\f")
    if language == "long":
        assert "Synthetic event" in pages[0], "Narrative displaced from first page"
        assert " ".join(text.split()).count("Synthetic event with evidence.") == 120
    else:
        assert len(pages) == 1, "Short worksheet should fit one A4 sheet"
    if language == "ta":
        assert "Tamil" in subprocess.check_output(["pdffonts", str(pdf)], text=True)
    page.evaluate("window.dispatchEvent(new Event('afterprint'))")
    expect(page.locator(".report-print-root")).to_have_count(0)
    page.close()
    print("PASS", language, text.count("\f"), "pages")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, sync_playwright() as p:
        out = Path(sys.argv[1] if len(sys.argv) > 1 else tmp)
        out.mkdir(exist_ok=True)
        browser = p.chromium.launch(channel="chrome")
        try:
            run(browser, out, "en", "Someone accessed my account last week. FinalMarker")
            run(browser, out, "ta", "கடந்த வாரம் எனது கணக்கை யாரோ பயன்படுத்தினர். FinalMarker")
            run(browser, out, "long", "Synthetic event with evidence. " * 120 + "FinalMarker")
        finally:
            browser.close()
