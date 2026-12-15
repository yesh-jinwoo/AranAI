"""Post-evaluation regressions. Do not rescore the original browser run."""

import pytest
from test_phase72 import ask as ask  # noqa: PLC0414


@pytest.mark.parametrize(
    "verb", ["accidentally sent", "mistakenly transferred", "accidentally paid"]
)
def test_explicit_payer_mistake(ask, verb):
    data, meta = ask(f"I {verb} money to the wrong UPI recipient.")
    assert "[npci]" in data["messages"][0]["content"]
    assert not meta["classification"] and not meta["ollama"]
    assert not data["incidentPatch"]["description"]["value"]


def test_deception_still_triggers_urgent_guidance(ask):
    data, _ = ask(
        "I mistakenly transferred UPI money to the wrong recipient because a scammer tricked me."
    )
    assert "1930" in data["messages"][0]["content"]
    assert "[npci]" not in data["messages"][0]["content"]


@pytest.mark.parametrize(
    "followup",
    [
        "எந்த இணைப்பை சொன்னீர்கள்?",
        "எந்தச் சுட்டி என்றேன், இணைப்பை மீண்டும் காட்டுங்கள்",
        "எந்த இணைப்பு?",
    ],
)
def test_tamil_link_cases_reuse_authorized_citation(ask, followup):
    ask("என் இன்ஸ்டாகிராம் கணக்கை மீட்பது எப்படி?")
    d, meta = ask(followup)
    assert "https://www.instagram.com/hacked/" in d["messages"][0]["content"]
    assert meta["primary"] == "links" and not meta["classification"]


@pytest.mark.parametrize(
    "text",
    [
        "நான் 1400 ரூபாய் இழக்கவில்லை.",
        "Naan 1200 roobai izhakkala.",
        "I didn't lose Rs. 2,500.",
    ],
)
def test_denial_not_substituted_for_loss(ask, text):
    for prior in [False, True]:
        if prior:
            ask("My GPay account had an unauthorized debit of 5120.")
        d, t = ask(text)
        assert (
            t["primary"] == "uncertain" and not t["classification"] and not t["ollama"]
        )
        amount = d["incidentPatch"]["financialLoss"]["value"]
        assert amount["amount"] == 5120 if prior else not amount


def test_recall_after_denied_amount_with_no_record(ask):
    ask("நான் 1400 ரூபாய் இழக்கவில்லை.")
    d, t = ask("இழப்பு எவ்வளவு?")
    assert "பதிவாகவில்லை" in d["messages"][-1]["content"]
    assert "1400" not in d["messages"][-1]["content"]
    assert not t["classification"] and not t["ollama"]
