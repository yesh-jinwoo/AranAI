"""Extra synthetic Chrome checks on an isolated running API stack."""

import asyncio
import json

from playwright.async_api import async_playwright


async def chat(browser, case, questions):
    context = await browser.new_context()
    page = await context.new_page()
    try:
        await page.goto("http://localhost:5173", wait_until="networkidle")
        for q in questions:
            await page.locator("#chat-input").fill(q)
            async with page.expect_response(
                lambda r: r.url.endswith("/messages") and r.request.method == "POST",
                timeout=145000,
            ) as response:
                await page.get_by_role("button", name="Send message").click()
            r = await response.value
            assert r.ok
            d = await r.json()
            m = d["messages"][-1]
            await page.get_by_text(m["content"][:30], exact=False).first.wait_for(
                timeout=5000
            )
            patch = d["incidentPatch"]
            loss = (patch["financialLoss"]["value"] or {}).get("amount")
            print(
                json.dumps(
                    [
                        case,
                        q,
                        m["generation"],
                        m["content"],
                        loss,
                        patch["actionsTaken"]["value"],
                        d["nextField"],
                    ],
                    ensure_ascii=False,
                ),
                flush=True,
            )
            if case == "A":
                assert loss == (5000 if q == questions[0] else 4826)
                if q == questions[-1]:
                    assert len(patch["actionsTaken"]["value"]) == 1
            elif case == "B":
                assert loss == 3100
                if q == questions[1]:
                    assert m["generation"] == "clarification"
                if q == questions[-1]:
                    assert "3100" in m["content"] and "4826" not in m["content"]
            elif case == "C":
                if q == questions[0]:
                    assert (
                        d["nextField"] == "category"
                        and not patch["description"]["value"]
                    )
                else:
                    assert d["classification"]["status"] == "confirmed"
    finally:
        await context.close()


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome")
        await asyncio.gather(
            chat(
                b,
                "A",
                [
                    "My GPay account had an unauthorized debit of 5000.",
                    "After checking my statement the correct loss is 4826 rupees",
                    "Lunch ku apram police station ku call pannen",
                ],
            ),
            chat(
                b,
                "B",
                [
                    "My transaction was ₹8100 but my actual loss was ₹3100.",
                    "மதிப்பை 2880 ஆக மாற்ற வேண்டும்",
                    "How much did I lose?",
                ],
            ),
        )
        await chat(b, "C", ["I need help", "phishing"])
        await b.close()


if __name__ == "__main__":
    asyncio.run(main())
