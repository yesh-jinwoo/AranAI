"""Admission control, bounded failure and generation/validation separation."""

from threading import Timer
from time import monotonic

from test_local_generation import chat as chat  # noqa: PLC0414

from app.agent.diagnostics import measure_turn
from app.core.config import Settings
from app.llm.provider import Ollama


def test_short_overlap_can_reuse_released_slot():
    provider = Ollama(Settings(llm_concurrency=1))
    provider.slots.acquire()
    timer = Timer(0.05, provider.slots.release)
    timer.start()
    try:
        with measure_turn() as timing:
            assert provider.reserve(monotonic() + 10)
            assert "queue_ms" in timing
        assert not provider.slots.acquire(blocking=False)
        provider.slots.release()
    finally:
        timer.join()


def test_admission_is_bounded_and_reusable():
    provider = Ollama(Settings(llm_concurrency=1))
    with provider.slots:
        with provider.waiters:
            assert not provider.reserve(monotonic() + 10)
        assert not provider.reserve(monotonic() + 0.1)
        assert not provider.reserve(monotonic() - 1)
    assert provider.reserve(monotonic() + 1)
    provider.slots.release()


def test_generation_constraints_are_not_facts(chat):
    provider, turn = chat
    calls = []

    def infer(system, data, schema, deadline, tokens):
        calls.append((data, deadline))
        if "candidate" in data:
            return {"supported": False}
        return {"1": "Choose the applicable reporting option on the official portal."}

    provider.infer = infer
    msg = turn("Where should I report my incident?")["messages"][0]
    assert msg["generation"] == "unsupported_claim"
    (initial, start), (verification, end) = calls
    assert start == end
    assert "FAQ" not in initial["supports"][0]["text"]
    assert "preserve" in initial["supports"][0]
    assert "preserve" not in verification["supports"][0]
    assert verification["supports"][0]["text"] == initial["supports"][0]["text"]
    assert "https://cybercrime.gov.in/" in msg["content"]
    assert provider.slots.acquire(blocking=False)
    provider.slots.release()


def test_reusable_prefix_excludes_private_context_and_hints(chat):
    from app.llm.provider import wire_data

    provider, turn = chat
    requests = []

    def infer(system, data, schema, deadline, tokens):
        requests.append((system, wire_data(data)))
        if "candidate" in data:
            return {"supported": True}
        return {
            "1": "Choose the applicable reporting option on the official portal and complete mobile verification only there."
        }

    provider.infer = infer
    msg = turn("How do I file a complaint?")["messages"][-1]
    assert msg["generation"] == "ollama"
    (first_system, draft), (last_system, check) = requests
    assert first_system == last_system
    assert list(draft.items())[:2] == list(check.items())[:2]
    assert draft["question"] and draft["preserve"]
    assert set(check) == {"language", "supports", "task", "candidate"}
    assert check["task"] == "verify"
    assert len(draft["supports"]) == 1
    assert "leave unknown facts unspecified" in msg["content"]
    assert "submit the complaint yourself" in msg["content"]
    assert msg["content"].count("[checklist]") == 2


def test_evidence_condition_once_after_verification(chat):
    provider, turn = chat
    msg = turn("Which documents should I gather for payment fraud?")["messages"][-1]
    assert msg["generation"] == "ollama"
    assert (
        "leave unknown facts unspecified"
        not in provider.calls[0]["supports"][0]["text"]
    )
    assert msg["content"].count("leave unknown facts unspecified") == 1


def test_diagnostics_are_numeric_bounded_and_request_local():
    from app.agent.diagnostics import inference_stats

    with measure_turn() as timing:
        inference_stats(
            dict(
                prompt_eval_count=121,
                eval_count=24,
                message="private",
                load_duration=-1,
                eval_duration=5_124_999,
                prompt_eval_duration=True,
            ),
            verification=False,
        )
        inference_stats(
            dict(
                eval_count="secret", prompt_eval_count=10**60, eval_duration=8_000_000
            ),
            verification=True,
        )
    assert timing == dict(
        draft_prompt_tokens=121,
        draft_output_tokens=24,
        draft_decode_ms=5,
        verify_decode_ms=8,
    )
    with measure_turn() as fresh:
        assert not fresh


def test_expired_deadline_does_not_consume_a_free_slot():
    provider = Ollama(Settings(llm_concurrency=1))
    assert not provider.reserve(monotonic() - 1)
    assert provider.slots.acquire(blocking=False)
    provider.slots.release()


def test_exact_draft_is_distinguished_from_backend_steps(chat):
    from sqlalchemy.orm import Session

    from app.agent.contracts import Context
    from app.db.session import get_engine
    from app.knowledge.retrieval import retrieve
    from app.llm.composition import compose

    provider, _ = chat
    question = "How do I file a complaint?"
    with Session(get_engine()) as db, measure_turn() as timing:
        hits = retrieve(db, question)
        _, outcome = compose(provider, Context(), question, [], hits, "guidance", "en")
    assert outcome == "ollama"
    assert timing["exact_supports"] == timing["drafted_sections"] == 1
    assert timing["attached_sections"] == len(hits) - 1 == 3
    assert len(provider.calls) == 1
