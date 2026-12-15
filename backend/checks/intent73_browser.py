"""Run from backend against an isolated stack with a seeded catalogue and Chrome."""

import asyncio
import json
from time import monotonic

from playwright.async_api import async_playwright


async def exercise(browser, case, turns, *, reply_index=-1):
    ctx = await browser.new_context()
    page = await ctx.new_page()
    try:
        await page.goto("http://localhost:5173", wait_until="networkidle")
        for question, expected, excluded in turns:
            await page.locator("#chat-input").fill(question)
            start = monotonic()
            async with page.expect_response(
                lambda r: r.url.endswith("/messages") and r.request.method == "POST",
                timeout=145000,
            ) as result:
                await page.get_by_role("button", name="Send message").click()
            response = await result.value
            assert response.ok, response.status
            data = await response.json()
            msg = data["messages"][reply_index]
            content = msg["content"]
            print(
                json.dumps(
                    [
                        case,
                        question,
                        content,
                        msg["generation"],
                        data["incidentPatch"]["version"],
                        round(monotonic() - start, 3),
                    ],
                    ensure_ascii=False,
                ),
                flush=True,
            )
            assert expected in content and (not excluded or excluded not in content)
            snippet = content.removeprefix("1. ").splitlines()[0][:26]
            await page.get_by_text(snippet, exact=False).last.wait_for(timeout=5000)
    finally:
        await ctx.close()


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="chrome")
        try:
            await asyncio.gather(
                exercise(
                    browser,
                    "A",
                    [
                        (
                            "My transaction was ₹8100 but my actual loss was ₹3100.",
                            "",
                            "",
                        ),
                        ("What amount did I mention?", "Which", "4200"),
                        ("The transaction", "8100", "3100"),
                        ("And the other amount?", "3100", "8100"),
                        ("What is the amount on the receipt?", "no confirmed", "3100"),
                    ],
                ),
                exercise(
                    browser,
                    "B",
                    [
                        ("My GPay account had an unauthorized debit of 5000.", "", ""),
                        ("Actually, I lost Rs. 4,200.", "4200", "5000"),
                        ("Can you repeat that number?", "4200", "5000"),
                        ("Which platform did I mention?", "Google Pay", "8100"),
                        ("அதை மீண்டும் சொல்லுங்கள்", "செயலி", "3100"),
                        ("Loss evlo?", "4200", "5000"),
                    ],
                ),
            )
            await exercise(
                browser,
                "C",
                [
                    ("How do I file a complaint?", "cybercrime.gov.in", ""),
                    *[("What personal information have you saved?", "", "4200")] * 6,
                    (
                        "Which website did you mention earlier?",
                        "https://cybercrime.gov.in/",
                        "",
                    ),
                ],
            )
        finally:
            await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
