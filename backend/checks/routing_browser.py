"""Browser regression on synthetic turns. Point ARAN_VERIFY_UI at a local test frontend."""

import os
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

UI = os.getenv("ARAN_VERIFY_UI", "http://localhost:5173")
assert urlsplit(UI).hostname in {"localhost", "127.0.0.1"}
turns = [
    "Someone stole ₹15,000 from my UPI account. Where should I report this?",
    "How do I register a cybercrime complaint step by step?",
    "What documents should I prepare before filing a cybercrime complaint?",
]
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    page = browser.new_page()
    page.goto(UI)

    def send(turn, expected=None):
        page.locator("#chat-input").fill(turn)
        with page.expect_response(
            lambda r: (
                r.request.method == "POST"
                and urlsplit(r.url).path.endswith("/messages")
            )
        ) as received:
            page.get_by_role("button", name="Send message").click()
        response = received.value
        assert response.status == 200
        data = response.json()
        replies = [m["content"] for m in data["messages"]]
        print(
            response.status,
            data["nextField"],
            [s.splitlines()[0] for s in replies],
            flush=True,
        )
        if expected:
            assert expected in replies[0], replies
            expect(page.get_by_text(expected, exact=False).last).to_be_visible()
        return data

    if os.getenv("ARAN_VERIFY_FAULTS"):
        # Isolated DB with the checklist disabled and a deliberately absent artifact.
        assert (
            send("Someone stole money from my UPI account")["classification"][
                "confidence"
            ]
            is None
        )
        send(turns[2], "do not have verified guidance")
        send(turns[1], "In India, open")
    else:
        for i, turn in enumerate(turns):
            data = send(
                turn, ["1930", "In India, open", "Prepare the incident date"][i]
            )
            assert (
                data["nextField"] == "category"
                and data["classification"]["status"] == "proposed"
            )
            assert all(m.get("guidance") for m in data["messages"])
            assert "Please confirm or change" not in data["messages"][0]["content"]
            expect(page.locator("#classification-heading")).to_have_count(0)
        send("Yes, the suggested category is correct.", "Approximately when")
        send(turns[2], "Prepare the incident date")
        assert (
            send("How can I track my complaint?", "Keep the acknowledgement")[
                "nextField"
            ]
            == "occurredAt"
        )
        corrected = send("Change category to phishing")
        assert corrected["classification"]["category"]["code"] == "phishing"
        send("How do I recover my Gmail account?", "Google")
        send("How do I check my account balance?", "balance check")
        send("புகார் எப்படி", "ஆதார இணைப்புகள்")
        send("pugaar epdi", "ஆதார இணைப்புகள்")
        send("What is the filing deadline on Mars?", "do not have verified guidance")
        page.goto(UI)
        assert send(turns[1], "In India, open")["classification"] is None
        page.goto(UI)
        assert send("zxqx zzxxqq")["classification"] is None
    browser.close()
