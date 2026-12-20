"""Run fresh synthetic cases on the isolated local stack. Keep JSONL private."""

import argparse
import asyncio
import json
from pathlib import Path
from time import monotonic

from playwright.async_api import async_playwright

CASES = [
    line.split("|")
    for line in Path(__file__).with_suffix(".psv").read_text().splitlines()
]


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="chrome")
        try:
            for i, (_, _, *turns) in enumerate(CASES, 1):
                ctx = await browser.new_context()
                try:
                    page = await ctx.new_page()
                    await page.goto("http://localhost:5173", wait_until="networkidle")
                    for n, q in enumerate(turns, 1):
                        await page.locator("#chat-input").fill(q)
                        start = monotonic()
                        async with page.expect_response(
                            lambda r: (
                                r.url.endswith("/messages")
                                and r.request.method == "POST"
                            ),
                            timeout=135000,
                        ) as event:
                            await page.get_by_role(
                                "button", name="Send message"
                            ).click()
                        response = await event.value
                        assert response.ok, response.status
                        result = await response.json()
                        elapsed = round(monotonic() - start, 3)
                        messages = result["messages"]
                        snippet = (
                            messages[-1]["content"]
                            .removeprefix("1. ")
                            .splitlines()[0][:24]
                        )
                        await page.get_by_text(snippet, exact=False).last.wait_for(
                            timeout=5000
                        )
                        print(
                            json.dumps(
                                {
                                    "case": i,
                                    "turn": n,
                                    "q": q,
                                    "messages": messages,
                                    "seconds": elapsed,
                                    "revision": result["incidentPatch"]["version"],
                                },
                                ensure_ascii=False,
                            ),
                            flush=True,
                        )
                except Exception as exc:  # noqa: BLE001 - isolate a failed case without logging private details
                    print(
                        json.dumps({"case": i, "error": type(exc).__name__}), flush=True
                    )
                finally:
                    await ctx.close()
        finally:
            await browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--variants", action="store_true")
    if parser.parse_args().variants:
        CASES = [
            line.split("|")
            for line in Path(__file__)
            .with_name("remediation781.psv")
            .read_text()
            .splitlines()
        ]
    asyncio.run(main())
