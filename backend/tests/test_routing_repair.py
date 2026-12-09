"""Main message contract with a real fitted model and indexed reviewed sections."""

import json
from uuid import UUID
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from app.db.session import get_engine
from app.knowledge.ingest import CATALOG, ingest
from app.knowledge.models import Source
from app.models.domain import Incident
from app.ml import classifier
from test_conversations import start, send

MIXED = "Someone stole ₹15,000 from my UPI account. Where should I report this?"
REPORT = "How do I register a cybercrime complaint step by step?"
EVIDENCE = "What documents should I prepare before filing a cybercrime complaint?"


def context(key):
    with Session(get_engine()) as db:
        return db.get(Incident, UUID(key)).conversation_context


@pytest.fixture
def chat(app):
    with Session(get_engine()) as db, db.begin():
        ingest(db, json.loads(CATALOG.read_text()))
    client = TestClient(app)
    key = start(client)

    def turn(text):
        response = send(client, key, text)
        assert response.status_code == 200
        return response.json()

    return key, turn


def test_same_conversation(chat, caplog):
    caplog.set_level("DEBUG", logger="uvicorn.error")
    key, turn = chat
    first = turn(MIXED)
    initial = context(key)
    assert initial["category"] == "upi_fraud" and not initial["category_confirmed"]
    assert initial["facts"]["financialLoss"]["value"]["amount"] == 15000
    assert "Where should" not in initial["facts"]["description"]["value"]
    assert "1930" in first["messages"][0]["content"]
    assert (
        "'inference': True" in caplog.text
        and "'prediction': 'ml_family_rule_subtype'" in caplog.text
    )
    for text, start_text in [
        (REPORT, "In India, open"),
        (EVIDENCE, "Prepare the incident date"),
    ]:
        caplog.clear()
        reply = turn(text)
        assert reply["messages"][0]["content"].startswith("1. " + start_text)
        assert reply["messages"][0]["guidance"] and reply["nextField"] == "category"
        assert context(key) == initial and "'inference': False" in caplog.text
        assert "'retrieval': True" in caplog.text and text not in caplog.text
    assert turn("Yes, the suggested category is correct.")["nextField"] == "occurredAt"
    confirmed = context(key)
    assert confirmed["category_confirmed"]
    for q in (
        REPORT,
        EVIDENCE,
        "Which website should I visit?",
        "How can I track my complaint?",
    ):
        assert turn(q)["messages"][0]["guidance"] and context(key) == confirmed
    turn("Change category to phishing")
    assert context(key)["category"] == "phishing"


@pytest.mark.parametrize(
    "query,fragment",
    [
        ("Please list the evidence for my complaint", "Prepare the incident"),
        ("How do I recover my Gmail account?", "Google"),
        ("How do I check my account balance?", "balance check"),
        ("புகார் எப்படி", "https://cybercrime.gov.in/"),
        ("pugaar epdi", "https://cybercrime.gov.in/"),
        ("What is the filing deadline on Mars?", "do not have verified guidance"),
    ],
)
def test_question_before_incident(chat, query, fragment):
    key, turn = chat
    answer = turn(query)
    assert fragment in answer["messages"][0]["content"]
    assert not context(key)["facts"] and not context(key)["category"]


def test_disabled_sources_and_model_abstention(
    chat, app, tmp_path, monkeypatch, caplog
):
    key, turn = chat
    caplog.set_level("DEBUG", logger="uvicorn.error")
    turn("zxqx zzxxqq")
    assert "'prediction': 'abstain'" in caplog.text
    monkeypatch.setattr(classifier, "RELEASE", tmp_path)
    app.state.agent.detector = classifier.load_detector()
    turn("My UPI account had an unauthorized debit")
    assert "'fallback': 'no_trained_detector'" in caplog.text
    before = context(key)
    with Session(get_engine()) as db, db.begin():
        db.get(Source, "checklist").active = False
    result = turn(EVIDENCE)
    assert (
        "do not have verified guidance" in result["messages"][0]["content"]
        and context(key) == before
    )


@pytest.mark.parametrize(
    "query,fragment",
    [
        ("I need to lodge a complaint", "In India, open"),
        ("Could you list the paperwork for a complaint", "Prepare the incident date"),
        ("Where should I report online harassment?", "In India, open"),
        ("Actually, where should I report this?", "In India, open"),
        ("Thanks!", "You can continue"),
    ],
)
def test_paraphrase_does_not_answer_pending_field(chat, query, fragment):
    key, turn = chat
    turn(MIXED)
    before = context(key)
    result = turn(query)
    assert fragment in result["messages"][0]["content"] and context(key) == before
