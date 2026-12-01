from datetime import UTC, datetime, timedelta

from app.db.session import check_database_connection
from app.models.domain import AnonymousSession, Incident, IncidentField, IncidentStatus, Provenance


def test_database_connectivity(db):
    assert check_database_connection() is True


def test_database_model_operations(db):
    owner = AnonymousSession(secret_hash="test-hash", expires_at=datetime.now(UTC) + timedelta(days=1))
    db.add(owner); db.flush()
    incident = Incident(owner_session_id=owner.id, reference="CCR-2026-0001", status=IncidentStatus.draft)
    db.add(incident); db.flush()
    db.add(IncidentField(incident_id=incident.id, field_key="description", value="A safe description", provenance=Provenance.user))
    db.commit()
    stored = db.get(Incident, incident.id)
    assert stored is not None
    assert stored.reference == "CCR-2026-0001"
    assert stored.fields[0].value == "A safe description"
