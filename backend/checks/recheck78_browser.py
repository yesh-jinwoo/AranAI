"""Repeat affected cases only. Keep the original evaluation separate."""

import asyncio

from playwright.async_api import async_playwright

from checks.evaluation78_browser import CASES
from checks.intent73_browser import exercise


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="chrome")
        try:
            for case, checks in [
                (8, [("[npci]", "1930"), ("does not submit", "")]),
                (
                    12,
                    [
                        ("[meta]", "[google]"),
                        ("instagram.com/hacked/", "எந்தப் பகுதியில்"),
                    ],
                ),
                (15, [("பதிவு செய்யவில்லை", "1400"), ("பதிவாகவில்லை", "1400")]),
            ]:
                await exercise(
                    browser,
                    case,
                    [
                        (q, want, reject)
                        for q, (want, reject) in zip(
                            CASES[case - 1], checks, strict=True
                        )
                    ],
                )
            await exercise(
                browser,
                "evidence",
                [
                    (
                        "What evidence do I need for online payment fraud?",
                        "[checklist]",
                        "Specify missing details",
                    ),
                ],
            )
        finally:
            await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
