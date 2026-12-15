"""Isolated synthetic sequential and overlapping Chrome traffic."""

import asyncio

from playwright.async_api import async_playwright

from checks.intent73_browser import exercise


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="chrome")
        try:
            report = ("How do I file a complaint?", "[ncrp]", "has been submitted")
            evidence = (
                "What evidence do I need for online payment fraud?",
                "[checklist]",
                "submitted for you",
            )
            track = ("How do I track a complaint?", "[ncrp]", "has been submitted")
            await exercise(browser, "single", [report, evidence, track])
            await asyncio.gather(
                exercise(browser, "overlapA", [track]),
                exercise(browser, "overlapB", [evidence]),
            )
        finally:
            await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
