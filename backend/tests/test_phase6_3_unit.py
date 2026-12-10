"""Phase 6.3 Intelligent Incident Timeline Generation Engine unit tests."""

from datetime import UTC, datetime
import json
from uuid import uuid4

from pydantic import ValidationError
import pytest
from sqlalchemy.orm import Session

from app.agent.contracts import State
from app.knowledge.ingest import CATALOG, ingest
from app.models.domain import (
    AnonymousSession,
    Evidence,
    Incident,
    Message,
    MessageKind,
    MessageRole,
)
from app.schemas.consolidated import (
    Assessment,
    AttachmentFacts,
    Completeness,
    ConsolidatedIncident,
    IncidentFact,
    Money,
    ReviewedValue,
)
from app.schemas.timeline import IncidentTimeline, TimelineEvent
from app.services.report_composition import compose_report_draft
from app.services.timeline import build_timeline


def _create_db_incident(db: Session, *, created_at: datetime | None = None, context: dict | None = None) -> Incident:
    now = created_at or datetime(2026, 12, 9, 10, 0, 0, tzinfo=UTC)
    sess = AnonymousSession(
        id=uuid4(),
        secret_hash=f"hash-{uuid4()}",
        expires_at=datetime(2026, 12, 31, tzinfo=UTC),
    )
    db.add(sess)
    inc = Incident(
        id=uuid4(),
        owner_session_id=sess.id,
        reference=f"ARAN-{str(uuid4())[:8]}",
        version=1,
        conversation_context=context or {},
        created_at=now,
        updated_at=now,
    )
    db.add(inc)
    db.flush()
    return inc


def _make_consolidated(
    incident_id=None,
    *,
    facts: dict | None = None,
    evidence: list[AttachmentFacts] | None = None,
    category: str | None = "upi_fraud",
) -> ConsolidatedIncident:
    now = datetime(2026, 12, 9, 10, 0, 0, tzinfo=UTC)
    return ConsolidatedIncident(
        incidentId=incident_id or uuid4(),
        revision=2,
        createdAt=now,
        updatedAt=now,
        status="draft_ready",
        consolidatedAt=now,
        state=State.READY,
        preferredLanguage="en",
        classification=Assessment(
            suggestedFamily="financial_fraud",
            suggested=category,
            confirmed=category,
            confirmationStatus="confirmed" if category else "unclassified",
            method="user" if category else None,
        ),
        facts=facts or {},
        evidence=evidence or [],
        conflicts=[],
        verifiedGuidanceSections=[],
        guidanceGiven=[],
        completeness=Completeness(
            available=list((facts or {}).keys()),
            essentialMissing=[],
            optionalMissing=[],
            unknown=[],
            skipped=[],
            unconfirmed=[],
            notApplicable=[],
            followUpQuestions=[],
            draftReady=True,
            reasons=[],
        ),
    )


def test_timeline_schemas_forbid_extra():
    with pytest.raises(ValidationError):
        IncidentTimeline.model_validate({"unexpected": 1})
    with pytest.raises(ValidationError):
        TimelineEvent.model_validate({"unexpected": 1})


def test_exact_dates_times_ambiguous_and_invalid_values(db):
    inc = _create_db_incident(db)
    db.add_all([
        Message(
            incident_id=inc.id,
            role=MessageRole.user,
            kind=MessageKind.text,
            content="Received phishing SMS on 2026-12-05 at 10:30 AM. Clicked link on 06 December 2026 around 8 PM.",
        ),
        Message(
            incident_id=inc.id,
            role=MessageRole.user,
            kind=MessageKind.text,
            content="Transferred INR 2000 on 08/12/2026. Also saw invalid 2026-02-30 and 25:99.",
        ),
    ])
    db.flush()

    tl = build_timeline(db, inc, timezone_name="Asia/Kolkata")
    assert len(tl.events) == 2
    assert tl.events[0].occurredDate == "2026-12-05"
    assert tl.events[0].occurredTime == "10:30"
    assert tl.events[0].precision == "exact_datetime"
    assert tl.events[1].occurredDate == "2026-12-06"
    assert tl.events[1].occurredTime == "20:00"
    assert tl.events[1].precision == "approximate_datetime"

    # Ambiguous 08/12/2026 goes to uncertainOrderEvents, not events
    assert any(ev.originalExpression == "08/12/2026" and ev.reviewRequired for ev in tl.uncertainOrderEvents)
    # Invalid date/time goes to undatedEvents with uncertain=True
    assert any(ev.uncertain and ev.occurredDate is None for ev in tl.undatedEvents)


def test_evening_never_invents_1800(db):
    inc = _create_db_incident(db)
    db.add(
        Message(
            incident_id=inc.id,
            role=MessageRole.user,
            kind=MessageKind.text,
            content="On 2026-12-07 in the evening I noticed unauthorized login.",
        )
    )
    db.flush()
    tl = build_timeline(db, inc, timezone_name="Asia/Kolkata")
    assert len(tl.events) == 1
    assert tl.events[0].occurredTime is None


def test_relative_expressions_english_tamil_tanglish_with_and_without_timezone(db):
    msg_time = datetime(2026, 12, 9, 6, 0, 0, tzinfo=UTC)  # 11:30 IST on 2026-12-09
    inc = _create_db_incident(db, created_at=msg_time)
    db.add_all([
        Message(
            incident_id=inc.id,
            role=MessageRole.user,
            kind=MessageKind.text,
            content="Yesterday I received a phishing SMS.",
            created_at=msg_time,
        ),
        Message(
            incident_id=inc.id,
            role=MessageRole.user,
            kind=MessageKind.text,
            content="நேற்று இரவு பணம் எடுக்கப்பட்டது.",
            created_at=msg_time,
        ),
        Message(
            incident_id=inc.id,
            role=MessageRole.user,
            kind=MessageKind.text,
            content="Nethu evening around 7 mani unauthorized debit nadandhuchu.",
            created_at=msg_time,
        ),
        Message(
            incident_id=inc.id,
            role=MessageRole.user,
            kind=MessageKind.text,
            content="Two days ago I clicked the link.",
            created_at=msg_time,
        ),
    ])
    db.flush()

    # Without timezone -> NEVER fabricates exact dates from Message.created_at
    tl_no_tz = build_timeline(db, inc, timezone_name=None)
    assert all(ev.occurredDate is None for ev in tl_no_tz.events + tl_no_tz.uncertainOrderEvents)
    assert len(tl_no_tz.uncertainOrderEvents) == 4

    # With Asia/Kolkata timezone -> resolves relative expressions accurately
    tl_ist = build_timeline(db, inc, timezone_name="Asia/Kolkata")
    dates = [ev.occurredDate for ev in tl_ist.events]
    assert "2026-12-07" in dates  # two days ago
    assert dates.count("2026-12-08") == 3  # yesterday / நேற்று இரவு / nethu
    assert any(ev.occurredTime == "19:00" for ev in tl_ist.events)


def test_chronological_sorting_not_message_order_and_undated_separation(db):
    inc = _create_db_incident(db)
    # User reports Dec 8 first, then Dec 5, plus an undated detail
    db.add_all([
        Message(
            incident_id=inc.id,
            role=MessageRole.user,
            kind=MessageKind.text,
            content="On 2026-12-08 I contacted my bank.",
            created_at=datetime(2026, 12, 9, 10, 0, tzinfo=UTC),
        ),
        Message(
            incident_id=inc.id,
            role=MessageRole.user,
            kind=MessageKind.text,
            content="On 2026-12-05 at 09:00 I received a suspicious call. 10 minutes later INR 3000 was debited.",
            created_at=datetime(2026, 12, 9, 10, 5, tzinfo=UTC),
        ),
        Message(
            incident_id=inc.id,
            role=MessageRole.user,
            kind=MessageKind.text,
            content="I also saved screenshots of the chat.",
            created_at=datetime(2026, 12, 9, 10, 10, tzinfo=UTC),
        ),
    ])
    db.flush()

    tl = build_timeline(db, inc, timezone_name="Asia/Kolkata")
    assert [ev.occurredDate for ev in tl.events] == ["2026-12-05", "2026-12-05", "2026-12-08"]
    assert tl.events[0].occurredTime == "09:00"
    assert tl.events[1].occurredTime == "09:10"
    assert len(tl.events[1].relationships) == 1
    assert tl.events[1].relationships[0].relation == "approximately_after"
    assert len(tl.undatedEvents) == 1
    assert tl.undatedEvents[0].eventType == "evidence_collected"


def test_duplicate_events_vs_distinct_identical_amount_transactions(db):
    inc = _create_db_incident(db)
    ev1 = Evidence(
        id=uuid4(),
        incident_id=inc.id,
        file_name="tx1.png",
        storage_key=f"k-{uuid4()}",
        mime_type="image/png",
        size_bytes=100,
    )
    ev2 = Evidence(
        id=uuid4(),
        incident_id=inc.id,
        file_name="tx2.png",
        storage_key=f"k-{uuid4()}",
        mime_type="image/png",
        size_bytes=100,
    )
    db.add_all([ev1, ev2])
    db.flush()

    consolidated = _make_consolidated(
        inc.id,
        facts={
            "occurredAt": IncidentFact(value="2026-12-06", origin="user_corrected", status="provided", precision="date"),
            "description": IncidentFact(value="Unauthorized UPI debit on PhonePe.", origin="user", status="provided"),
        },
        evidence=[
            AttachmentFacts(
                id=ev1.id,
                mimeType="image/png",
                confirmed=[
                    ReviewedValue(key="amount", value=Money(amount="5000.00", currency="INR"), method="ocr"),
                    ReviewedValue(key="date", value="2026-12-06", method="ocr"),
                ],
                pendingCount=0,
                confirmationStatus="confirmed",
            ),
            AttachmentFacts(
                id=ev2.id,
                mimeType="image/png",
                confirmed=[
                    ReviewedValue(key="amount", value=Money(amount="5000.00", currency="INR"), method="ocr"),
                    ReviewedValue(key="date", value="2026-12-07", method="ocr"),
                ],
                pendingCount=1,  # unconfirmed fields must be ignored!
                confirmationStatus="partial",
            ),
        ],
    )
    tl = build_timeline(db, inc, consolidated=consolidated)
    tx_events = [ev for ev in tl.events if ev.evidenceId in {ev1.id, ev2.id}]
    assert len(tx_events) == 2
    assert len(tl.conflicts) == 1  # ev2 date 2026-12-07 conflicts with occurredAt 2026-12-06
    assert tl.conflicts[0].evidenceId == ev2.id


def test_category_alone_never_invents_events_and_privacy_redaction(db):
    inc = _create_db_incident(db)
    empty_consolidated = _make_consolidated(inc.id, facts={}, category="phishing")
    tl_empty = build_timeline(db, inc, consolidated=empty_consolidated)
    assert tl_empty.events == []
    assert tl_empty.undatedEvents == []

    # Privacy redaction without corrupting valid dates or amounts
    priv_consolidated = _make_consolidated(
        inc.id,
        facts={
            "description": IncidentFact(
                value="On 2026-12-08 I lost INR 4200.00 after sharing OTP 654321 and my password 'secretpass' with fraud@example.com / 9876543210.",
                origin="user",
                status="provided",
            ),
        },
    )
    tl_priv = build_timeline(db, inc, consolidated=priv_consolidated)
    assert len(tl_priv.events) == 1
    desc = tl_priv.events[0].description
    assert "654321" not in desc
    assert "secretpass" not in desc
    assert "fraud@example.com" not in desc
    assert "9876543210" not in desc
    assert "2026-12-08" in desc
    assert tl_priv.events[0].occurredDate == "2026-12-08"


def test_compose_report_draft_populates_timeline_programmatically(db):
    ingest(db, json.loads(CATALOG.read_text()))
    db.commit()
    consolidated = _make_consolidated(
        facts={
            "description": IncidentFact(
                value="On 2026-12-08 at 14:30, INR 4200.00 was debited via PhonePe.",
                origin="user",
                status="provided",
            ),
            "occurredAt": IncidentFact(value="2026-12-08", origin="user", status="provided", precision="date"),
            "platform": IncidentFact(value="PhonePe", origin="user", status="provided"),
            "financialLoss": IncidentFact(value=Money(amount="4200.00", currency="INR"), origin="user", status="provided"),
        }
    )
    draft = compose_report_draft(db, consolidated, language="en", provider=None)
    assert draft.timeline is not None
    assert draft.timeline.incidentId == consolidated.incidentId
    assert len(draft.timeline.events) == 1
    assert draft.timeline.events[0].occurredDate == "2026-12-08"
    assert draft.timeline.events[0].occurredTime == "14:30"


def test_user_correction_supersedes_earlier_message_and_filler_ignored(db):
    inc = _create_db_incident(db)
    db.add_all([
        Message(
            incident_id=inc.id,
            role=MessageRole.user,
            kind=MessageKind.text,
            content="On 2026-11-27 INR 4000 was debited.",
        ),
        Message(
            incident_id=inc.id,
            role=MessageRole.user,
            kind=MessageKind.text,
            content="ok thanks",
        ),
        Message(
            incident_id=inc.id,
            role=MessageRole.user,
            kind=MessageKind.text,
            content="follow up note 1",
        ),
    ])
    db.flush()

    consolidated = _make_consolidated(
        inc.id,
        facts={
            "occurredAt": IncidentFact(value="2026-11-28", origin="user_corrected", status="provided", precision="date"),
            "financialLoss": IncidentFact(value=Money(amount="4500.00", currency="INR"), origin="user_corrected", status="provided"),
            "description": IncidentFact(value="INR 4500.00 was debited.", origin="user", status="provided"),
        },
    )
    tl = build_timeline(db, inc, consolidated=consolidated)
    assert all(ev.occurredDate == "2026-11-28" for ev in tl.events)
    assert all(ev.amount == Money(amount="4500.00", currency="INR") for ev in tl.events if ev.amount)
    assert tl.undatedEvents == []


def test_action_event_keeps_own_date_and_rs_abbreviation_not_split(db):
    inc = _create_db_incident(db)
    db.add_all([
        Message(
            incident_id=inc.id,
            role=MessageRole.user,
            kind=MessageKind.text,
            content="I contacted my bank on 2026-12-09 at 9:00 AM.",
        ),
        Message(
            incident_id=inc.id,
            role=MessageRole.user,
            kind=MessageKind.text,
            content="The unauthorized UPI payment of Rs. 4,200 happened on 2026-12-08 at 10:00 PM on PhonePe.",
        ),
        Message(
            incident_id=inc.id,
            role=MessageRole.user,
            kind=MessageKind.text,
            content="I received a suspicious message on 2026-12-08 at 8:00 PM.",
        ),
    ])
    db.flush()

    consolidated = _make_consolidated(
        inc.id,
        facts={
            "occurredAt": IncidentFact(value="2026-12-08", origin="user_corrected", status="provided", precision="date"),
            "actionsTaken": IncidentFact(value=["I contacted my bank on 2026-12-09 at 9:00 AM."], origin="user", status="provided"),
            "description": IncidentFact(value="The unauthorized UPI payment of Rs. 4,200 happened on 2026-12-08 at 10:00 PM on PhonePe.", origin="user", status="provided"),
        },
    )
    tl = build_timeline(db, inc, consolidated=consolidated)
    assert [(ev.eventType, ev.occurredDate, ev.occurredTime) for ev in tl.events] == [
        ("suspicious_message_received", "2026-12-08", "20:00"),
        ("transaction_detected", "2026-12-08", "22:00"),
        ("bank_contacted", "2026-12-09", "09:00"),
    ]
    assert tl.events[1].amount == Money(amount="4200.00", currency="INR")
