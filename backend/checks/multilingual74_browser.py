"""Chrome verification against the synthetic isolated API stack."""

import asyncio

from playwright.async_api import async_playwright

from checks.intent73_browser import exercise


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="chrome")
        try:
            await exercise(
                browser,
                "Tamil",
                [
                    ("நேற்று மாலை ஜிபே மூலம் ரூ. 3,450 இழந்தேன்.", "சம்பவ", "Which best"),
                    ("இழப்பு எவ்வளவு?", "இழப்பு: INR 3450", ""),
                    ("எந்த செயலி என்று சொன்னேன்?", "செயலி: Google Pay", ""),
                    ("நான் சொன்ன தேதி என்ன?", "நேற்று", "yesterday"),
                    ("எந்த நேரம் என்று சொன்னேன்?", "மாலை", "evening"),
                    ("இழப்பை 3200 ஆக மாற்றுங்கள்", "3200", "3450"),
                    ("Loss evlo?", "Sonna izhappu: INR 3200", "3450"),
                    ("Reply in Tamil from now on", "தமிழில்", ""),
                    ("How much did I lose?", "இழப்பு: INR 3200", ""),
                    ("Say it in English", "You reported a loss", ""),
                    ("What amount did I mention?", "இழப்பு: INR 3200", ""),
                ],
            )
            await exercise(
                browser,
                "Tanglish",
                [
                    (
                        "Nethu kaalai GPay-la 2450 roobai izhandhen.",
                        "sambavam",
                        "Which best",
                    ),
                    ("Enoda loss evvalavu?", "Sonna izhappu: INR 2450", "3200"),
                    ("Sonna app edhu?", "Seyali: Google Pay", ""),
                    ("Enna neram sonnen?", "kaalai", "morning"),
                    ("Endha thethi sonnen?", "nethu", "yesterday"),
                    ("What was my loss?", "You reported a loss of INR 2450", "3200"),
                ],
            )
        finally:
            await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
