"""Release prerequisites and failure modes with synthetic data."""

import json
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import readiness
from app.core.config import Settings
from app.knowledge.ingest import CATALOG, ingest
from app.knowledge.models import Source
from app.main import create_app


def production(**changes):
    options = {
        "app_env": "PRODUCTION",
        "database_url": "postgresql+psycopg://synthetic:qa-only@localhost/qa",
        "cors_allowed_origins": ("https://localhost:8443",),
        "debug": False,
    }
    return Settings(_env_file=None, **(options | changes))


@pytest.mark.parametrize(
    "changes",
    [
        {"debug": True},
        {"app_env": "produciton"},
        {"database_url": "sqlite:///local.db"},
        {"database_url": "postgresql+psycopg://test:change-me@localhost/qa"},
        {"database_url": "invalid"},
        *[
            {"cors_allowed_origins": (origin,)}
            for origin in (
                "http://localhost",
                "https://*.invalid",
                "https://user@example.invalid",
                "https://example.invalid/path",
                "https://example.invalid:0",
                "https://example.invalid?x=1",
            )
        ],
    ],
)
def test_production_rejects_unsafe_settings(changes):
    with pytest.raises(ValidationError) as exc:
        production(**changes)
    assert "qa-only" not in str(exc.value)


def test_production_routes():
    settings = production(llm_enabled=False)
    assert settings.app_env == "production" and "qa-only" not in repr(settings)
    with TestClient(create_app(settings)) as client:
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert client.get(path).status_code == 404
        response = client.post(
            "/api/v1/incidents", content=b"x" * (settings.max_request_bytes + 1)
        )
        assert response.status_code == 413
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["x-frame-options"] == "DENY"


@pytest.mark.parametrize("failure", ["disabled", "expired", "future", "changed"])
def test_catalog_gate(db, failure):
    records = json.loads(CATALOG.read_text())
    for record in records:
        record["verified"] = date.today().isoformat()
    ingest(db, records)
    db.flush()
    assert readiness.catalog_ready(db)
    source = db.get(Source, records[0]["id"])
    if failure == "disabled":
        source.active = False
    elif failure == "changed":
        source.title = "Unreviewed replacement"
    else:
        source.verified = date.today() + timedelta(
            days=1 if failure == "future" else -181
        )
    db.flush()
    assert not readiness.catalog_ready(db)


def test_gate_does_not_print_connection_details(monkeypatch, capsys):
    def unavailable(_):
        raise RuntimeError("synthetic-private-detail")

    monkeypatch.setattr(readiness, "Settings", production)
    monkeypatch.setattr(readiness, "database_ready", unavailable)
    monkeypatch.setattr(readiness, "model_available", lambda _: False)
    monkeypatch.setattr(readiness, "classifier_ready", lambda: True)
    assert readiness.main() == 1
    output = capsys.readouterr().out
    assert "synthetic-private-detail" not in output
    assert "postgres_migrations_catalog FAIL" in output
    assert "qwen3_installed FAIL" in output
