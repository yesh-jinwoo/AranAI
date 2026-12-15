"""State and routing regression checks for the second remediation."""

import pytest
from test_phase72 import ask as ask  # noqa: PLC0414 - shared API fixture

from app.agent.contracts import Context
from app.agent.objective import recognize


@pytest.mark.parametrize(
    "q",
    [
        "Could you help me figure this out?",
        "Would you fix this one for me?",
        "அதை எப்படிச் செய்வது?",
        "தயவு செய்து உதவி செய்யுங்கள்",
        "Adha konjam explain pannunga",
        "Endha one nu puriyala",
    ],
)
def test_no_antecedent(ask, q):
    d, t = ask(q)
    assert t["ambiguity"] and not t["classification"]
    assert not d["incidentPatch"]["description"]["value"]


@pytest.mark.parametrize(
    "q",
    [
        "The value needs changing to 2880",
        "மதிப்பை 2880 ஆக மாற்ற வேண்டும்",
        "Indha value 2880 ku maathidu",
    ],
)
def test_competing_value(ask, q):
    ask("My transaction was ₹8000 but my actual loss was ₹3000.")
    d, t = ask(q)
    assert t["ambiguity"] == "money_target"
    assert d["incidentPatch"]["financialLoss"]["value"]["amount"] == 3000


def test_verified_amount_and_action(ask):
    ask("My GPay account had an unauthorized debit of 5000.")
    d, t = ask("After checking my statement the correct loss is 4826 rupees")
    assert d["incidentPatch"]["financialLoss"]["value"]["amount"] == 4826
    d, t = ask("Lunch ku apram police station ku call pannen")
    assert t["primary"] == "completed"
    assert len(d["incidentPatch"]["actionsTaken"]["value"]) == 1


@pytest.mark.parametrize(
    "q",
    [
        "Show me the latest report for inspection",
        "சரிபார்க்க சமீபத்திய அறிக்கையைக் காட்டு",
        "Check panna latest report kaatunga",
    ],
)
def test_review_only(ask, q):
    d, t = ask(q)
    assert (
        t["primary"] == "review"
        and not d.get("reportDraft")
        and not d["incidentPatch"]["latestReport"]
    )


@pytest.mark.parametrize(
    "q,expected",
    [
        ("கணக்கை மாற்றுவது பற்றி யோசிக்கிறேன்", "uncertain"),
        ("Library computer la logout pannala", "negated"),
        ("அறிக்கையை மீண்டும் உருவாக்கு", "regenerate"),
        ("Remove my draft report", "delete"),
        ("என் வழக்கின் நிலையை பார்க்க எந்த எண் வேண்டும்?", "track"),
        ("என் பெயரில் கடன் வாங்கியிருக்கிறார்கள்", "new"),
    ],
)
def test_proposals(q, expected):
    assert recognize(q, Context()).primary == expected


@pytest.mark.parametrize(
    "q",
    [
        "The caller asked me to change the amount to 3000",
        "My bank says my loss is 4600",
        "அவர் இழப்பை 4200 என மாற்ற சொன்னார்",
        "Loss 3200 nu maatha sonnanga",
    ],
)
def test_third_party_does_not_correct_loss(ask, q):
    ask("My GPay account had an unauthorized debit of 5000.")
    d, t = ask(q)
    assert t["ambiguity"] == "money_target"
    assert d["incidentPatch"]["financialLoss"]["value"]["amount"] == 5000


@pytest.mark.parametrize(
    "q",
    [
        "I forgot whether I blocked my card",
        "I can't remember if I called my bank",
        "வங்கியை அழைத்தேனா என்று தெரியவில்லை",
        "Card block pannena nu theriyala",
    ],
)
def test_uncertain_actions(ask, q):
    d, t = ask(q)
    assert t["primary"] == "uncertain"
    assert not d["incidentPatch"]["actionsTaken"]["value"]


@pytest.mark.parametrize(
    "q,recorded",
    [
        ("I notified the anti-fraud team this morning", True),
        ("I called the scam prevention unit", True),
        ("மோசடி தடுப்பு மையத்தை அழைத்தேன்", True),
        ("Bank fraud department ku call panniten", True),
        ("I never contacted the fraud department", False),
        ("Should I call the fraud unit?", False),
        ("What if I called the fraud department?", False),
        ("They called me pretending to be the fraud team", False),
        ("Fraud department ku call pannala", False),
        ("மோசடி தடுப்பு மையத்தை அழைக்கவில்லை", False),
    ],
)
def test_service_unit_as_action_object(ask, q, recorded):
    ask("My GPay account had an unauthorized debit of 4000.")
    ask("I blocked my card.")
    d, _ = ask(q)
    assert d["incidentPatch"]["actionsTaken"]["value"] == ["I blocked my card."] + (
        [q] if recorded else []
    )
