"""Phase 7.8.1 read-only turns, intake and model-output regression cases."""

from pathlib import Path

import pytest
from test_local_generation import chat as chat  # noqa: PLC0414
from test_phase72 import ask as ask  # noqa: PLC0414

from app.agent.contracts import Context
from app.agent.objective import G, recognize


def prompts(name):
    path = Path(__file__).parents[1] / "checks" / (name + ".psv")
    return [row.split("|")[2:] for row in path.read_text().splitlines()]


original = prompts("holdout78")
variants = prompts("remediation781")


def answer(result):
    return "\n".join(m["content"] for m in result["messages"])


@pytest.mark.parametrize(
    "turns,terms",
    [
        (original[1][:2], ["instagram.com/hacked/"]),
        (variants[0], ["support.google.com"]),
        (original[2], ["no information"]),
        (variants[1], ["no information"]),
        (original[4], ["Outlook", "Tuesday", "first", "same week"]),
        (variants[2], ["Facebook", "Wednesday", "first", "same week"]),
        (original[5], ["does not submit"]),
        (variants[3], ["does not submit"]),
        (original[6], ["does not submit"]),
        (variants[4], ["does not submit"]),
        (original[8], ["Identity Theft", "not yet confirmed"]),
        (variants[6], ["don’t have a reliable category", "misused or affected"]),
        (original[17], ["2710", "இழப்பு"]),
        (variants[7], ["1970", "இழப்பு"]),
    ],
)
def test_read_only_follow_up(ask, turns, terms):
    first, _ = ask(turns[0])
    for question in turns[1:]:
        result, trace = ask(question)
        assert not trace["classification"]
        assert trace["incident_revision"] == first["incidentPatch"]["version"]
    assert all(t in answer(result) for t in terms), answer(result)
    assert "Use 'applicable'" not in answer(result)


@pytest.mark.parametrize(
    "turns,platform", [(original[7], "Facebook"), (variants[5], "Instagram")]
)
def test_threat_intake(ask, turns, platform):
    _, trace = ask(turns[0])
    assert trace["classification"] and trace["primary"] == "new"
    assert platform in answer(ask(turns[1])[0])


def test_privacy_and_negation_guards(ask):
    assert recognize("What do you keep about me?", Context()).primary == G.PRIVACY
    ask("I clicked a phishing link.")
    result, _ = ask("Did I say I shared my credentials?")
    assert "no information" not in answer(result)
    assert "cannot tell" in answer(result)


def test_model_must_not_repeat_internal_hint(chat):
    provider, turn = chat

    def infer(system, data, *args):
        if "candidate" in data:
            return {"supported": True}
        return {"1": data["supports"][0]["preserve"]}

    provider.infer = infer
    result = turn("How do I file a complaint?")
    assert result["messages"][0]["generation"] == "unsupported_claim"
    assert "Use 'applicable'" not in answer(result)
    assert "cybercrime.gov.in" in answer(result)


@pytest.mark.parametrize(
    "text",
    [
        "They keep posting threats about me on Facebook.",
        "Someone posted threats about me in their Instagram story.",
    ],
)
def test_harassment_is_not_retention(ask, text):
    result, trace = ask(text)
    assert trace["primary"] == "new" and trace["classification"]
    assert "stores chat messages" not in answer(result)


def test_disclosure_does_not_ignore_conflicting_statement(ask):
    ask(
        "I clicked a phishing link and never entered any details but later shared my credentials."
    )
    assert "cannot tell" in answer(ask("Did I say I shared my credentials?")[0])


def test_tanglish_storage_question():
    goal = recognize("En contact details inga store pannuveengala?", Context())
    assert goal.primary == G.PRIVACY
