"""Synthetic API-level memory and revision checks."""

import json
import os
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_conversations import send, start
from test_phase72 import ask as ask  # noqa: PLC0414

from app.agent.engine import restore
from app.core.config import Settings
from app.db.session import get_engine
from app.knowledge.ingest import CATALOG, ingest
from app.knowledge.models import Source
from app.llm.memory import load
from app.main import create_app
from app.models.domain import Incident

TWO = "My transaction was ₹8100 but my actual loss was ₹3100."


def answer(d):
    return d["messages"][-1]["content"]


def test_different_entities_and_ellipsis(ask):
    d, _ = ask(TWO)
    version = d["incidentPatch"]["version"]
    for prompt, expected in [
        ("What was the transaction amount?", 8100),
        ("And the other amount?", 3100),
        ("Can you repeat that number?", 3100),
        ("அதை மீண்டும் சொல்லுங்கள்", 3100),
        ("Adha marubadi sollunga", 3100),
        ("பரிவர்த்தனை தொகை என்ன?", 8100),
        ("Loss evlo?", 3100),
    ]:
        d, t = ask(prompt)
        assert str(expected) in answer(d) and str(11200 - expected) not in answer(d)
        assert t["primary"] == "recall" and not t["classification"]
        assert d["incidentPatch"]["version"] == version and d["nextField"] == "category"
        assert str(expected) not in json.dumps(t)


def test_disambiguation_and_selection(ask):
    ask(TWO)
    d, t = ask("Which amount did I mention?")
    assert t["ambiguity"] == "reference" and "Transaction" in answer(d)
    d, t = ask("The transaction")
    assert "8100" in answer(d) and not t["classification"]
    d, t = ask("Change it to 4900")
    assert (
        t["ambiguity"]
        and d["incidentPatch"]["financialLoss"]["value"]["amount"] == 3100
    )


def test_earlier_amount_after_interruption(ask):
    ask(TWO)
    ask("What was the transaction amount?")
    for _ in range(6):
        ask("What personal information have you saved?")
    d, t = ask("Repeat the previous figure please")
    assert "8100" in answer(d) and "3100" not in answer(d)
    assert not t["classification"]


def test_earlier_source_still_requires_verification(ask):
    ask("How do I file a complaint?")
    for _ in range(6):
        ask("What personal information have you saved?")
    q = "Which website did you mention earlier?"
    d, t = ask(q)
    assert "https://cybercrime.gov.in/" in answer(d) and not t["classification"]
    with Session(get_engine()) as db, db.begin():
        db.get(Source, "ncrp").active = False
    d, t = ask(q)
    assert "https://" not in answer(d)


def test_proposal_not_confirmed_by_recall(ask):
    d, _ = ask("Someone has taken over my Instagram account.")
    assert d["classification"]["status"] == "proposed"
    d, t = ask("What category did you suggest?")
    assert (
        "not yet confirmed" in answer(d) and d["classification"]["status"] == "proposed"
    )
    assert not t["classification"]


def test_actions_not_instructions(ask):
    ask("My GPay account had an unauthorized debit of 7000.")
    ask("I called my bank.")
    ask("I have not blocked my card.")
    d, _ = ask("What actions have I already taken?")
    assert "called" in answer(d) and "blocked" not in answer(d)


def test_revision_recall_and_prompt(app):
    with TestClient(app) as c:
        key = start(c)
        send(c, key, "My GPay account had an unauthorized debit of 5820.")
        send(c, key, "Change my loss to 4120")
        for q in ("What did I correct?", "Repeat that number"):
            reply = answer(send(c, key, q).json())
            assert "4120" in reply and "5820" not in reply
        with Session(get_engine()) as db:
            item = db.get(Incident, UUID(key))
            mem = load(db, item, restore(item.conversation_context), None)
            assert "5820" not in json.dumps(mem.history)
            assert "4120" in json.dumps(mem.incident)
        c.patch(
            f"/api/v1/incidents/{key}", json={"financialLoss": None}
        ).raise_for_status()
        assert "4120" not in answer(send(c, key, "Repeat that number").json())


@pytest.mark.parametrize("n", [1, 2])
def test_receipts_require_confirmation_and_live_entity(app, n):
    with TestClient(app) as c:
        key = start(c)
        base = f"/api/v1/incidents/{key}/evidence"
        send(c, key, "My GPay account had an unauthorized debit of 5000.")
        for i in range(n):
            value = str(4701 + i)
            doc = (
                c.post(
                    base,
                    files={"file": ("test.txt", f"INR {value}".encode(), "text/plain")},
                )
                .raise_for_status()
                .json()["evidence"]
            )
            if not i:
                d = answer(send(c, key, "What is the amount on the receipt?").json())
                assert value not in d and "5000" not in d
            path = base + "/" + doc["id"]
            c.patch(
                path, json={"revision": 0, "index": 0, "value": value}
            ).raise_for_status()
        d = answer(send(c, key, "What was the receipt amount?").json())
        assert ("4701" in d) == (n == 1)
        if n == 2:
            assert "EVID-002" in d
            d = answer(send(c, key, "What amount was on EVID-002?").json())
            assert "4702" in d and "4701" not in d
        assert value in answer(send(c, key, "Can you repeat that amount?").json())
        c.delete(path).raise_for_status()
        d = send(c, key, "Can you repeat that amount?").json()
        assert value not in answer(d) and "5000" not in answer(d)
        assert d["incidentPatch"]["financialLoss"]["value"]["amount"] == 5000


def test_owner_restart_and_approval():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL not set")
    settings = Settings(database_url=url, llm_enabled=False)
    with TestClient(create_app(settings)) as c:
        with Session(get_engine()) as db, db.begin():
            ingest(db, json.loads(CATALOG.read_text()))
        key = start(c)
        send(c, key, TWO)
        send(c, key, "What was my transaction amount?")
        cookies = c.cookies
    with (
        TestClient(create_app(settings)) as c,
        TestClient(create_app(settings)) as other,
    ):
        c.cookies.update(cookies)
        assert "3100" in answer(send(c, key, "What about the other amount?").json())
        assert send(other, key, "Can you repeat that amount?").status_code == 404
        alt = start(c)
        assert "3100" not in answer(send(c, alt, "Can you repeat that amount?").json())
        base = f"/api/v1/incidents/{key}"
        c.patch(
            base, json={"platform": "PhonePe", "occurredAt": "2026-11-11"}
        ).raise_for_status()
        review = c.post(base + "/reports/review", json={}).raise_for_status().json()
        report = base + "/reports/" + review["reportId"]
        approved = (
            c.post(
                report + "/approve",
                json={
                    "expectedReportRevision": review["reportRevision"],
                    "expectedIncidentRevision": review["sourceIncidentRevision"],
                    "acknowledgeReview": True,
                    "acknowledgeConflicts": True,
                },
            )
            .raise_for_status()
            .json()
        )
        assert approved["exportEligible"]
        for q in [
            "What platform did I mention?",
            "Where can I report this?",
            "What amount did I mention?",
            "Which website did you mention earlier?",
        ]:
            d = send(c, key, q).raise_for_status().json()
            assert d["incidentPatch"]["latestReport"]["exportEligible"]
        updated = (
            send(c, key, "Change the financial loss to Rs. 2,340")
            .raise_for_status()
            .json()
        )
        assert updated["incidentPatch"]["financialLoss"]["value"]["amount"] == 2340
        assert c.get(report).json()["stale"]
        c.delete(base).raise_for_status()
        assert send(c, key, "Repeat that number").status_code == 404


def test_date_and_payment_ordinal(app):
    with TestClient(app) as c:
        key = start(c)
        c.patch(
            f"/api/v1/incidents/{key}",
            json={
                "description": "First payment was ₹7500 and second payment was ₹3200.",
                "occurredAt": "2026-10-14",
            },
        ).raise_for_status()
        for question, expected in [
            ("What date did I mention?", "2026-10-14"),
            ("What was the payment amount?", "Which"),
            ("The second payment", "3200"),
            ("And the other amount?", "7500"),
        ]:
            reply = answer(send(c, key, question).raise_for_status().json())
            assert expected in reply, (question, reply)
