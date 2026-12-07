"""Controlled domain transitions. Safety notices do not change workflow state."""

from app.agent.contracts import Context, State

ALLOWED = {
    State.NEW: {State.IDENTIFY, State.CLARIFY},
    State.IDENTIFY: {State.CLARIFY, State.COLLECT},
    State.CLARIFY: {State.IDENTIFY, State.COLLECT, State.READY},
    State.COLLECT: {State.CLARIFY, State.IDENTIFY, State.READY},
    State.READY: {State.COLLECT, State.CLARIFY, State.IDENTIFY, State.COMPLETED},
    State.COMPLETED: {State.COLLECT, State.IDENTIFY},
}


def transition(context: Context, target: State) -> None:
    if target == context.state:
        return
    if target not in ALLOWED[context.state]:
        raise ValueError("Invalid conversation state transition.")
    if target in {State.READY, State.COMPLETED} and not context.category_confirmed:
        raise ValueError("Category confirmation is required before review.")
    context.state = target
