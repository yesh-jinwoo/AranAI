"""Run against isolated test services with one inference slot. Check arrival order."""

import asyncio

from playwright.async_api import async_playwright

from checks.intent73_browser import exercise


async def run():
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="chrome")

        async def ask(delay, case, q, token):
            await asyncio.sleep(delay)
            await exercise(
                browser,
                case,
                [(q, token, "has been submitted")],
                reply_index=0 if case == "urgent" else -1,
            )

        try:
            await asyncio.gather(
                ask(0, "first", "How do I file a complaint?", "[ncrp]"),
                ask(1, "waiting", "How do I track a complaint?", "[ncrp]"),
                ask(3, "overflow", "What documents do I need?", "[checklist]"),
                ask(
                    3,
                    "urgent",
                    "Someone stole INR 5200 from my UPI account just now.",
                    "1930",
                ),
            )
        finally:
            await browser.close()


if __name__ == "__main__":
    asyncio.run(run())
