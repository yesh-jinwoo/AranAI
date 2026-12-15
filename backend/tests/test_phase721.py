"""Remediation regressions. All examples use synthetic state."""

import pytest
from test_phase72 import ask as ask  # noqa: PLC0414 - re-export the shared pytest fixture

from app.agent.contracts import AnswerStatus, Context, Fact
from app.agent.objective import recognize


@pytest.mark.parametrize(
    "text,expected",
    [
        ("I changed my password.", "completed"),
        ("I should change my password.", "guidance"),
        ("Should I change my password?", "guidance"),
        ("I haven't changed my password.", "negated"),
        ("I might change my password.", "uncertain"),
        ("What if I change my password?", "hypothetical"),
        ("கடவுச்சொல்லை மாற்றிவிட்டேன்", "completed"),
        ("கடவுச்சொல்லை மாற்றவில்லை", "negated"),
        ("கடவுச்சொல்லை மாற்ற வேண்டுமா?", "guidance"),
        ("நான் கடவுச்சொல்லை மாற்றினால் என்ன ஆகும்?", "hypothetical"),
        ("Password change pannala", "negated"),
        ("Password maathiten", "completed"),
        ("Password change pannalaam nu irukken", "uncertain"),
        ("Password change pannanuma?", "guidance"),
        ("Password change pannina enna aagum?", "hypothetical"),
    ],
)
def test_action_writes(ask, text, expected):
    d, t = ask(text)
    assert t["primary"] == expected
    assert bool(d["incidentPatch"]["actionsTaken"]["value"]) == (
        expected == "completed"
    )
    assert not t["classification"]


@pytest.mark.parametrize(
    "q",
    [
        "Change transaction amount to 3100",
        "I lost another ₹1000",
        "The loss might be 750",
        "Change the amount to 19 days",
        "Actually, it was 2800, not 9000",
        "இழப்பு 3100 ஆக மாற்ற வேண்டாம்",
        "What if I lost ₹7200?",
        "Actually it was 3 attempts",
        "Actually it was 2025-05-11",
        "Change loss to -400",
        "Loss was not 2400",
        "Change amount to 45,12",
    ],
)
def test_no_destructive_revision(ask, q):
    ask("My GPay account had an unauthorized debit of 6900.")
    d, _ = ask(q)
    assert d["incidentPatch"]["financialLoss"]["value"]["amount"] == 6900


def test_tamil_revision(ask):
    ask("My GPay account had an unauthorized debit of 6300.")
    d, t = ask("இழப்பை 3800 ஆக மாற்றி அறிக்கை உருவாக்கு")
    assert t["primary"] == "correct" and t["secondary"] == ["draft"]
    assert (
        d["reportDraft"]["metadata"]["sourceRevision"] == d["incidentPatch"]["version"]
    )
    assert d["incidentPatch"]["financialLoss"]["value"]["amount"] == 3800


def test_conflicting_targets(ask):
    ask("My transaction was ₹8000 but my actual loss was ₹3500.")
    d, t = ask("Adha 4000 nu maathunga")
    assert t["ambiguity"] == "money_target"
    assert d["incidentPatch"]["financialLoss"]["value"]["amount"] == 3500
    d, t = ask("Loss 4000 nu maathunga")
    assert d["incidentPatch"]["financialLoss"]["value"]["amount"] == 4000


def test_evidence_target_is_read_only():
    ctx = Context(
        facts={
            "financialLoss": Fact({"amount": 4000}, AnswerStatus.PROVIDED, "turn"),
            "evidence_receipt": Fact(
                [{"key": "amount", "value": "2600", "confirmed": True}],
                AnswerStatus.PROVIDED,
                "doc",
            ),
        }
    )
    assert recognize("Actually make it 3400", ctx).ambiguity
    assert recognize("Change my loss to 3400", ctx).correction == 3400
    assert recognize("Change receipt amount to 3400", ctx).correction is None


def test_short_reference(ask):
    d, t = ask("Which one was it?")
    assert t["primary"] == "ambiguous"
    ask("My GPay account had an unauthorized debit of 1850.")
    for q in [
        "Which sum did I report?",
        "What did I tell you earlier?",
        "நான் முன்பு என்ன சொன்னேன்?",
        "Can you remind me?",
    ]:
        d, t = ask(q)
        assert t["primary"] == "recall" and "1850" in d["messages"][0]["content"]
    d, t = ask("Adhukaprom enna?")
    assert t["primary"] == "followup"


@pytest.mark.parametrize(
    "q",
    [
        "கணக்கை முடக்குவது பற்றி யோசிக்கிறேன்",
        "பழைய செயலியை நீக்க விரும்புகிறேன்",
        "கடவுச்சொல்லை மாற்ற முயல்கிறேன்",
    ],
)
def test_present_tense_not_persisted(ask, q):
    ask("Someone took over my Instagram profile.")
    d, _ = ask(q)
    assert not d["incidentPatch"]["actionsTaken"]["value"]


@pytest.mark.parametrize(
    "q",
    [
        "Please remove my draft report from the list",
        "புதிய விவரங்களுடன் அறிக்கையை மீண்டும் உருவாக்கவும்",
    ],
)
def test_conflicting_draft_commands_do_not_create_new_drafts(ask, q):
    ask("I lost 2400 in an online payment scam.")
    d, t = ask(q)
    assert not d.get("reportDraft")
    assert t["generation"] == "clarification"
