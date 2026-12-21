"""Synthetic loss statements through the chat API and its numeric boundary."""

import pytest
from app.agent.extraction import loss_amount
from test_phase72 import ask as ask  # noqa: PLC0414


@pytest.mark.parametrize(
    "statement,question,value",
    [
        ("I lost 7.5k in a UPI scam on GPay.", "How much did I lose?", 7500),
        ("Nethu PhonePe scam la 8k pochu.", "Evlo kaasu pochu?", 8000),
        ("நேற்று ஜிபே மோசடியில் 12 ஆயிரம் ரூபாய் இழந்தேன்.", "நான் எவ்வளவு இழந்தேன்?", 12000),
        (
            "I lost ₹1.2 lakh in an investment scam.",
            "What amount did I report?",
            120000,
        ),
    ],
)
def test_scaled_recall(ask, statement, question, value):
    initial, _ = ask(statement)
    patch = initial["incidentPatch"]
    assert patch["financialLoss"]["value"] == {"amount": value, "currency": "INR"}
    reply, trace = ask(question)
    assert not trace["classification"]
    assert reply["incidentPatch"]["version"] == patch["version"]
    assert str(value) in reply["messages"][0]["content"]


def test_scaled_revision(ask):
    ask("I lost 7.5k in a UPI scam on GPay.")
    ask("Sorry, my loss was 6.2k.")
    for phrase in [
        "Maybe my loss was 1 lakh.",
        "Correction: my loss was 5k or 7k.",
        "How much did I lose?",
    ]:
        reply, _ = ask(phrase)
        assert reply["incidentPatch"]["financialLoss"]["value"]["amount"] == 6200
    assert "6200" in reply["messages"][0]["content"]


@pytest.mark.parametrize(
    "text",
    [
        "I lost ₹1.2 lakh or ₹2 lakh",
        "If I lost ₹3k",
        "I lost ₹2.333k",
        "I lost ₹1.2 lakh followers",
        "I lost $3k",
        "They requested ₹2 lakh",
        "I never lost ₹7k",
        "₹5k was the balance",
        "I lost ₹2 lakh 5000",
        "I lost ₹9000 lakh",
        "I lost ₹1.5k?",
        "I lost ₹3kg",
        "I lost ₹1.2 million",
    ],
)
def test_unsafe_shortcuts(text):
    assert loss_amount(text, "financialLoss", False, False) is None


@pytest.mark.parametrize(
    "phrase,value",
    [
        ("₹2.35 lakh", 235000),
        ("4 thousand rupees", 4000),
        ("1.05K", 1050),
        ("2 லட்சம்", 200000),
        ("6 aayiram", 6000),
    ],
)
def test_direct_loss_reply(phrase, value):
    assert loss_amount(phrase, "financialLoss", False, False) == value
    assert loss_amount(phrase, "platform", False, False) is None


@pytest.mark.parametrize("change", ["சரியான தொகை 7 ஆயிரம்", "sariyana thogai 7k"])
def test_local_revision(ask, change):
    ask("Nethu PhonePe scam la 8k pochu.")
    updated, _ = ask(change)
    assert updated["incidentPatch"]["financialLoss"]["value"]["amount"] == 7000
