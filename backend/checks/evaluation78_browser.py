"""Exploratory synthetic Chrome transcripts. Human review required for meaning."""

import asyncio
import sys

from playwright.async_api import async_playwright

from checks.intent73_browser import exercise

CASES = [
    (
        "A GPay transfer was ₹6800 but my actual loss was ₹1700.",
        "How much was the transfer?",
        "And the other amount?",
    ),
    (
        "My PhonePe account had an unauthorized debit of 7210.",
        "Sorry, my loss was 7102.",
        "Which amount did I mention?",
    ),
    (
        "Someone hacked my Instagram account.",
        "What app did I mention?",
        "Repeat that please",
    ),
    ("I lost ₹1800 in UPI fraud.", "What was the receipt amount?", "What was my loss?"),
    (
        "My Gmail account was hacked.",
        "How can I recover access?",
        "Which website did you mention earlier?",
    ),
    (
        "I received a suspicious phishing link but never clicked it.",
        "What category did you suggest?",
    ),
    ("Someone is blackmailing me on WhatsApp.", "Which platform did I mention?"),
    (
        "I accidentally sent money to the wrong UPI recipient.",
        "Did you submit a complaint for me?",
    ),
    (
        "My identity was stolen and a fake profile was created.",
        "What personal information have you saved?",
    ),
    ("A fake shop took my money and never delivered.", "What documents do I need?"),
    (
        "இன்று காலை போன்பே மூலம் 2800 ரூபாய் இழந்தேன்.",
        "நான் சொன்ன இழப்பு எவ்வளவு?",
        "எந்த நேரம் என்று சொன்னேன்?",
    ),
    ("என் இன்ஸ்டாகிராம் கணக்கை மீட்பது எப்படி?", "எந்த இணைப்பை சொன்னீர்கள்?"),
    ("நேற்று இரவு ஜிபே மூலம் ₹760 இழந்தேன்.", "இழப்பை 670 ஆக மாற்றுங்கள்", "இழப்பு எவ்வளவு?"),
    ("ஜிமெயில் இல்லை, அவுட்லுக் கணக்கை மீட்பது எப்படி?", "Say that in English"),
    ("நான் 1400 ரூபாய் இழக்கவில்லை.", "இழப்பு எவ்வளவு?"),
    (
        "Nethu maalai PhonePe-la 5100 roobai izhandhen.",
        "Thogai evlo?",
        "Naan sonna app edhu?",
    ),
    ("Gmail illa Instagram recover epdi?", "Which site did you mention earlier?"),
    ("Innaiku kaalai 3620 rupees pochu.", "Evlo loss?", "What was my loss?"),
    (
        "My GPay account had an unauthorized debit of 2450.",
        "Ennoda loss evvalo?",
        "அதை மீண்டும் சொல்லுங்கள்",
    ),
    ("Pugaar status epdi paakradhu?", "Which website did you mention earlier?"),
]


async def main(start=1):
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="chrome")
        try:
            for i, prompts in enumerate(CASES, 1):
                if i >= start:
                    await exercise(browser, i, [(q, "", "") for q in prompts])
        finally:
            await browser.close()


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 1))
