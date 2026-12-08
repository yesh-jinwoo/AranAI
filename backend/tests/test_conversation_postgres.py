"""Run only against the explicitly supplied isolated database."""
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.main import create_app
from app.core.config import Settings
from app.db.session import get_engine
from app.models.domain import Incident, Message
from test_conversations import start, send

URL = os.getenv('TEST_DATABASE_URL')
pytestmark = pytest.mark.skipif(not URL, reason='Isolated PostgreSQL URL required')

def test_postgres_concurrency_restart_and_rollback():
    settings = Settings(database_url=URL)
    app = create_app(settings)
    with TestClient(app) as client:
        incident = start(client)
        cookies = dict(client.cookies)
        def submit(_):
            with TestClient(app) as worker:
                worker.cookies.update(cookies)
                return send(worker, incident, 'UPI fraud yesterday: lost 5000 rupees', 'same-request')
        with ThreadPoolExecutor(max_workers=4) as pool:
            replies = list(pool.map(submit, range(4)))
        assert all(r.status_code == 200 for r in replies)
        assert all(r.json() == replies[0].json() for r in replies)
        with Session(get_engine()) as db:
            records = db.scalars(select(Message).where(Message.incident_id == uuid.UUID(incident), Message.client_message_id == 'same-request')).all()
            assert len(records) == 1
            item = db.get(Incident, uuid.UUID(incident))
            old = item.reference
            item.reference = 'rollback-check'
            db.flush()
            db.rollback()
            assert db.get(Incident, uuid.UUID(incident)).reference == old
    restarted = create_app(settings)
    with TestClient(restarted) as client:
        client.cookies.update(cookies)
        data = client.get(f'/api/v1/incidents/{incident}').json()
        assert data['financialLoss']['value']['amount'] == 5000
        assert data['classification']['confidence'] is None
        assert client.delete(f'/api/v1/incidents/{incident}').status_code == 204
        with Session(get_engine()) as db:
            assert not db.scalars(select(Message).where(Message.incident_id == uuid.UUID(incident))).all()


def test_distinct_concurrent_turns_preserve_both_facts():
    app = create_app(Settings(database_url=URL))
    with TestClient(app) as client:
        incident = start(client)
        cookies = dict(client.cookies)
        def submit(payload):
            key, content = payload
            with TestClient(app) as worker:
                worker.cookies.update(cookies)
                return send(worker, incident, content, key)
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(submit, [
                ('parallel-loss', 'UPI fraud: lost 5000 rupees'),
                ('parallel-date', 'UPI fraud: yesterday on Google Pay'),
            ]))
        assert all(reply.status_code == 200 for reply in replies)
        saved = client.get(f'/api/v1/incidents/{incident}').json()
        assert saved['version'] == 3
        assert saved['financialLoss']['value']['amount'] == 5000
        assert saved['platform']['value'] == 'Google Pay'
        assert saved['occurredAt']['value']
