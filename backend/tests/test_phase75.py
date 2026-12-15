"""Source selection, isolation of provider requests and query counts."""

import json
import os
from datetime import date, timedelta

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from test_phase72 import ask as ask  # noqa: PLC0414

from app.knowledge.ingest import CATALOG, ingest
from app.knowledge.models import Source
from app.knowledge.retrieval import retrieve


@pytest.mark.parametrize(
    "question,source",
    [
        ("என் ஜிமெயில் கணக்கை மீட்பது எப்படி?", "google"),
        ("இன்ஸ்டாகிராம் கணக்கை மீட்பது எப்படி?", "meta"),
        ("வாட்ஸ்அப் கணக்கை மீட்பது எப்படி?", "whatsapp"),
        ("ஜிமெயில் இல்லை, அவுட்லுக் கணக்கை மீட்பது எப்படி?", "ms"),
        ("Instagram illa Gmail account recover epdi?", "google"),
    ],
)
def test_provider(ask, question, source):
    data, meta = ask(question)
    assert not meta["classification"]
    assert meta["retrieval"] and not meta["ollama"]
    content = data["messages"][-1]["content"]
    assert f"[{source}]" in content
    if source != "google":
        assert "[google]" not in content


def test_no_reuse_for_unsupported_product(ask):
    ask("How do I recover my Gmail account?")
    data, meta = ask("How can I recover my Google Pay account?")
    assert not meta.get("sections")
    assert "payment app" in data["messages"][-1]["content"]
    assert "[google]" not in data["messages"][-1]["content"]


def test_two_questions(ask):
    data, meta = ask("What evidence do I need and how do I track it?")
    result = data["messages"][-1]["content"]
    assert "[checklist]" in result and "[ncrp]" in result
    assert len(meta["sections"]) == 2 and "retrieval_ms" in meta


def check_batch(db):
    ingest(db, json.loads(CATALOG.read_text()))
    db.flush()
    calls = []
    engine = db.get_bind()

    def count(*_):
        calls.append(1)

    event.listen(engine, "before_cursor_execute", count)
    try:
        hits = retrieve(db, "How do I file a complaint?")
        assert len(calls) == 1
        assert [c.topic for c, _ in hits] == ["report", "evidence", "submit", "track"]
        db.get(Source, "checklist").active = False
        db.flush()
        chosen = ["evidence", "track", "track", "submit", "report"]
        hits = retrieve(db, "?", selected_topics=chosen, top_k=2)
        assert [c.topic for c, _ in hits] == ["track", "submit"]
        db.get(Source, "ncrp").verified = date.today() - timedelta(days=181)
        db.flush()
        assert not retrieve(db, "?", selected_topics=chosen)
    finally:
        event.remove(engine, "before_cursor_execute", count)


def test_sqlite_batch(db):
    check_batch(db)


def test_postgres_batch():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL not set")
    engine = create_engine(url)
    try:
        with Session(engine) as db:
            check_batch(db)
    finally:
        engine.dispose()
