import os
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import check_database_connection, configure_database, get_engine, get_session
from app.models.domain import (
    AnonymousSession,
    ClassificationAssessment,
    Evidence,
    EvidenceScanStatus,
    Incident,
    IncidentField,
    IncidentStatus,
    Message,
    MessageKind,
    MessageRole,
    Provenance,
    ReportGeneration,
)

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not TEST_DATABASE_URL,
    reason="TEST_DATABASE_URL is not set; skipping live PostgreSQL tests.",
)


@pytest.fixture
def pg_session():
    assert TEST_DATABASE_URL is not None
    configure_database(TEST_DATABASE_URL)
    engine = get_engine()
    with Session(engine) as session:
        yield session
        session.rollback()


def test_postgres_connectivity(pg_session):
    assert check_database_connection() is True
    assert pg_session.execute(text("SELECT 1")).scalar() == 1


def test_postgres_crud_relationships_and_cascade(pg_session):
    ref = f"CCR-PG-{uuid.uuid4().hex[:8]}"
    owner = AnonymousSession(
        secret_hash=f"hash-{uuid.uuid4().hex}",
        expires_at=datetime.now(UTC) + timedelta(days=1),
    )
    pg_session.add(owner)
    pg_session.flush()

    incident = Incident(owner_session_id=owner.id, reference=ref, status=IncidentStatus.draft)
    pg_session.add(incident)
    pg_session.flush()

    pg_session.add(
        IncidentField(
            incident_id=incident.id,
            field_key="description",
            value="Initial description",
            provenance=Provenance.user,
        )
    )
    pg_session.add(
        Message(
            incident_id=incident.id,
            client_message_id="msg_1",
            role=MessageRole.user,
            kind=MessageKind.text,
            content="Hello",
        )
    )
    pg_session.add(
        ClassificationAssessment(
            incident_id=incident.id,
            category_code="upi_fraud",
            confidence=0.88,
            alternatives=[],
            model_version="v1",
            confirmed_by_user=True,
        )
    )
    pg_session.add(
        Evidence(
            incident_id=incident.id,
            file_name="receipt.png",
            storage_key=f"ev/{uuid.uuid4().hex}.png",
            mime_type="image/png",
            size_bytes=1024,
            scan_status=EvidenceScanStatus.clean,
        )
    )
    pg_session.add(
        ReportGeneration(
            incident_id=incident.id,
            report_snapshot={"reference": ref},
            generator_version="0.1.0",
        )
    )
    pg_session.commit()

    # Retrieve & Update
    fetched = pg_session.get(Incident, incident.id)
    assert fetched is not None
    assert fetched.status == IncidentStatus.draft
    assert len(fetched.fields) == 1
    assert len(fetched.messages) == 1
    assert len(fetched.classifications) == 1
    assert len(fetched.evidence) == 1
    assert len(fetched.reports) == 1

    fetched.status = IncidentStatus.collecting
    pg_session.commit()
    pg_session.refresh(fetched)
    assert fetched.status == IncidentStatus.collecting

    # Delete owner -> cascades to incident and all children
    pg_session.delete(owner)
    pg_session.commit()
    assert pg_session.get(Incident, incident.id) is None


def test_postgres_foreign_key_and_unique_constraints(pg_session):
    # Invalid foreign key
    orphan = Incident(
        owner_session_id=uuid.uuid4(),
        reference=f"CCR-ORPHAN-{uuid.uuid4().hex[:6]}",
        status=IncidentStatus.draft,
    )
    pg_session.add(orphan)
    with pytest.raises(IntegrityError):
        pg_session.flush()
    pg_session.rollback()

    # Duplicate unique reference
    owner = AnonymousSession(
        secret_hash=f"hash-{uuid.uuid4().hex}",
        expires_at=datetime.now(UTC) + timedelta(days=1),
    )
    pg_session.add(owner)
    pg_session.flush()

    dup_ref = f"CCR-DUP-{uuid.uuid4().hex[:6]}"
    pg_session.add(Incident(owner_session_id=owner.id, reference=dup_ref, status=IncidentStatus.draft))
    pg_session.flush()
    pg_session.add(Incident(owner_session_id=owner.id, reference=dup_ref, status=IncidentStatus.draft))
    with pytest.raises(IntegrityError):
        pg_session.flush()
    pg_session.rollback()


def test_postgres_get_session_rolls_back_on_exception():
    assert TEST_DATABASE_URL is not None
    configure_database(TEST_DATABASE_URL)
    secret = f"rollback-hash-{uuid.uuid4().hex}"

    gen = get_session()
    session = next(gen)
    session.add(AnonymousSession(secret_hash=secret, expires_at=datetime.now(UTC) + timedelta(days=1)))
    session.flush()
    with pytest.raises(RuntimeError):
        gen.throw(RuntimeError("simulated failure"))

    with Session(get_engine()) as verify_session:
        found = verify_session.query(AnonymousSession).filter_by(secret_hash=secret).first()
        assert found is None
