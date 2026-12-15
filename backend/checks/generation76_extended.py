"""Additional synthetic Chrome cases. Run only on an isolated, seeded test stack."""

import asyncio

from playwright.async_api import async_playwright

from checks.intent73_browser import exercise


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="chrome")
        try:
            for case, question in [
                ("tanglish", "Pugaar status epdi paakradhu?"),
                ("tamil", "புகாரின் நிலை எப்படி பார்க்கலாம்?"),
            ]:
                await exercise(
                    browser, case, [(question, "[ncrp]", "has been submitted")]
                )

            # Exercise the more expensive checklist before the shorter lookup.
            evidence = asyncio.create_task(
                exercise(
                    browser,
                    "checklist",
                    [
                        (
                            "What documents should I prepare before filing a cybercrime complaint?",
                            "[checklist]",
                            "Specify missing details",
                        ),
                    ],
                )
            )
            await asyncio.sleep(1)
            await asyncio.gather(
                evidence,
                exercise(
                    browser,
                    "status",
                    [
                        (
                            "How can I check my complaint status?",
                            "[ncrp]",
                            "has been submitted",
                        ),
                    ],
                ),
            )
        finally:
            await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
