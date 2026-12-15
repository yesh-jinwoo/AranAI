"""Run only against a fresh local synthetic stack. Chromium and Playwright required."""

import asyncio
import json
import sys
import time
from pathlib import Path

from playwright.async_api import async_playwright

CASES = Path(__file__).with_suffix(".txt").read_text().splitlines()


if "--remediation" in sys.argv:
    for name in ("intent721_browser.txt", "intent721_guard_browser.txt"):
        CASES.extend(Path(__file__).with_name(name).read_text().splitlines())


async def conversation(browser, index):
    context = await browser.new_context()
    try:
        page = await context.new_page()
        await page.goto("http://localhost:5173", wait_until="networkidle")
        for question in CASES[index].split("|"):
            await page.locator("#chat-input").fill(question)
            start = time.monotonic()
            async with page.expect_response(
                lambda r: r.url.endswith("/messages") and r.request.method == "POST",
                timeout=155000,
            ) as result:
                await page.get_by_role("button", name="Send message").click()
            response = await result.value
            assert response.ok, response.status
            body = await response.json()
            await page.wait_for_timeout(500)
            visible = await page.locator("body").inner_text()
            print(
                json.dumps(
                    {
                        "actions": body["incidentPatch"]["actionsTaken"]["value"],
                        "rendered": all(
                            m["content"].removeprefix("1. ")[:32] in visible
                            for m in body["messages"]
                        ),
                        "case": chr(65 + index),
                        "question": question,
                        "seconds": round(time.monotonic() - start, 3),
                        "next": body["nextField"],
                        "answers": [
                            (m.get("generation"), m["content"])
                            for m in body["messages"]
                        ],
                        "loss": body["incidentPatch"]["financialLoss"]["value"],
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )
    finally:
        await context.close()


async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(channel="chrome")
        for i in range(len(CASES)):
            await conversation(browser, i)
        if "--remediation" not in sys.argv:
            await asyncio.gather(conversation(browser, 1), conversation(browser, 3))
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
