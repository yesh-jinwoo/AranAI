"""Verify provider-specific citations in Chrome, with no model paraphrasing."""

import asyncio

from playwright.async_api import async_playwright

from checks.intent73_browser import exercise


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="chrome")
        try:
            await exercise(
                browser,
                "recovery",
                [
                    ("என் ஜிமெயில் கணக்கை மீட்பது எப்படி?", "[google]", "[ms]"),
                    (
                        "How can I recover my Google Pay account?",
                        "payment app",
                        "[google]",
                    ),
                    ("இன்ஸ்டாகிராம் கணக்கை மீட்பது எப்படி?", "[meta]", "[google]"),
                    ("வாட்ஸ்அப் கணக்கை மீட்பது எப்படி?", "[whatsapp]", "[meta]"),
                    ("Gmail illa Outlook account recover epdi?", "[ms]", "[google]"),
                ],
            )
        finally:
            await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
