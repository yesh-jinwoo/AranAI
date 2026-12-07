import pytest

from app.agent.contracts import AnswerStatus, Context, Fact, State
from app.agent.state import transition


def test_controlled_state_path_and_correction():
    context = Context()
    transition(context, State.IDENTIFY)
    transition(context, State.CLARIFY)
    context.category = "upi_fraud"
    context.category_confirmed = True
    transition(context, State.COLLECT)
    transition(context, State.READY)
    transition(context, State.COLLECT)
    assert context.state == State.COLLECT


def test_invalid_transition_does_not_mutate_context():
    context = Context()
    with pytest.raises(ValueError, match="Invalid"):
        transition(context, State.COMPLETED)
    assert context.state == State.NEW


def test_unconfirmed_category_cannot_be_ready():
    context = Context(state=State.COLLECT)
    with pytest.raises(ValueError, match="confirmation"):
        transition(context, State.READY)
    assert context.state == State.COLLECT


@pytest.mark.parametrize("status", [AnswerStatus.PROVIDED, AnswerStatus.SKIPPED, AnswerStatus.UNKNOWN])
def test_addressed_questions_include_explicit_unknown_and_skip(status):
    context = Context(facts={"occurredAt": Fact(None, status, "synthetic-message")})
    assert context.answered("occurredAt")


def test_inferred_information_requires_confirmation():
    context = Context(facts={"platform": Fact("Example", AnswerStatus.INFERRED, "synthetic-message")})
    assert not context.answered("platform")
    assert not context.answered("financialLoss")
