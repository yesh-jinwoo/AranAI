"""Synthetic multilingual intake, safety and recall through the chat API."""

import pytest
from test_phase72 import ask as ask  # noqa: PLC0414

from app.agent.extraction import loss_amount
from app.llm.language import language


@pytest.mark.parametrize(
    "text",
    [
        "Loss evlo?",
        "Enoda loss evvalavu?",
        "Evalo?",
        "Sonna app edhu?",
        "Nethu kaalai",
        "Endha thethi sonnen?",
        "Tamil in English letters",
    ],
)
def test_tanglish(text):
    assert language(text) == "ta-Latn"


@pytest.mark.parametrize(
    "text",
    [
        "நான் ₹3500 இழக்கவில்லை.",
        "₹2500 இழந்தேனா?",
        "₹1500 இழந்தேன் என்று சொன்னார்",
        "ஒருவேளை ₹1900 இழந்தால்",
        "Naan 3600 roobai izhandhen?",
        "₹500 pochu illa",
        "₹1500 pochu or 2400",
        "₹800 pochu maybe",
        "OTP 4567 pochu",
        "₹1,22 pochu",
        "$500 pochu",
        "₹12.345 pochu",
        "₹900 pochu, ₹400 pochu",
        "இழப்பு ₹3000 இல்லை",
    ],
)
def test_uncertain_or_unrelated_numbers(text):
    assert loss_amount(text, "financialLoss", False, False) is None


@pytest.mark.parametrize(
    "intro,amount,queries",
    [
        (
            "நேற்று மாலை ஜிபே மூலம் ரூ. 3,450 இழந்தேன்.",
            3450,
            [
                ("இழப்பு எவ்வளவு?", "தெரிவித்த இழப்பு: INR 3450"),
                ("எந்த செயலி என்று சொன்னேன்?", "செயலி: Google Pay"),
                ("நான் சொன்ன தேதி என்ன?", "நேற்று"),
                ("எந்த நேரம் என்று சொன்னேன்?", "மாலை"),
            ],
        ),
        (
            "Nethu kaalai GPay-la 2450 roobai izhandhen.",
            2450,
            [
                ("Enoda loss evvalavu?", "Sonna izhappu: INR 2450"),
                ("Sonna app edhu?", "Seyali: Google Pay"),
                ("Enna neram sonnen?", "kaalai"),
                ("Endha thethi sonnen?", "nethu"),
            ],
        ),
    ],
)
def test_local_incident(ask, intro, amount, queries):
    d, _ = ask(intro)
    patch = d["incidentPatch"]
    assert patch["financialLoss"]["value"]["amount"] == amount
    assert patch["occurredAt"]["value"] == "yesterday"
    assert "OTP" in d["messages"][0]["content"]
    assert "Which best" not in d["messages"][-1]["content"]
    for question, expected in queries:
        d, t = ask(question)
        assert expected in d["messages"][-1]["content"]
        assert not t["classification"] and t["primary"] == "recall"
        assert patch["version"] == d["incidentPatch"]["version"]


def test_language_switch_and_correction(ask):
    ask("My GPay account had an unauthorized debit of 5000.")
    for question, expected in [
        ("Loss evlo?", "Sonna izhappu: INR 5000"),
        ("இழப்பை 3200 ஆக மாற்றுங்கள்", "3200"),
        ("Evlo loss?", "Sonna izhappu: INR 3200"),
        ("What was my loss?", "You reported a loss of INR 3200"),
        ("Reply in Tamil from now on", "தமிழில்"),
        ("How much did I lose?", "தெரிவித்த இழப்பு: INR 3200"),
        ("Say it in English", "You reported a loss of INR 3200"),
        ("What amount did I mention?", "தெரிவித்த இழப்பு: INR 3200"),
    ]:
        d, t = ask(question)
        assert expected in d["messages"][-1]["content"]
        assert not t["classification"]
