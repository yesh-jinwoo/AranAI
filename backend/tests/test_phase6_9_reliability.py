"""Phase 6.9 Concurrency, Ollama Failure Recovery, and Security Revalidation Tests."""

from __future__ import annotations

import asyncio
import os
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.privacy import reject_sensitive_text
from app.main import create_app

DB_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://postgres@127.0.0.1:56561/aran_test",
)


def test_ollama_unavailable_recovery():
    settings = Settings(
        database_url=DB_URL,
        llm_enabled=True,
        ollama_url="http://127.0.0.1:19999",  # closed port
        ollama_model="qwen3:4b-instruct",
        llm_timeout=2,
    )
    client = TestClient(create_app(settings), base_url="http://localhost:8000")
    inc = client.post("/api/v1/incidents", json={})
    assert inc.status_code == 201
    inc_id = inc.json()["id"]

    msg = client.post(
        f"/api/v1/incidents/{inc_id}/messages",
        json={"clientMessageId": "f1", "content": "Someone stole Rs. 4,200 from my UPI account on PhonePe on 2026-12-08."},
    )
    assert msg.status_code == 200

    rev = client.post(f"/api/v1/incidents/{inc_id}/reports/review", json={})
    assert rev.status_code == 200
    rev_json = rev.json()
    assert rev_json["content"]["metadata"]["generationMethod"] in {"deterministic", "fallback_unavailable", "fallback_provider_unavailable", "fallback_timeout", "fallback_invalid_output"}

    app_res = client.post(
        f"/api/v1/incidents/{inc_id}/reports/{rev_json['reportId']}/approve",
        json={
            "expectedReportRevision": rev_json["reportRevision"],
            "expectedIncidentRevision": rev_json["sourceIncidentRevision"],
            "acknowledgeReview": True,
        },
    )
    assert app_res.status_code == 200
    pdf = client.get(f"/api/v1/incidents/{inc_id}/reports/{rev_json['reportId']}/pdf")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF-")


def test_bounded_concurrency_five_users():
    settings = Settings(database_url=DB_URL, llm_enabled=False)
    app = create_app(settings)

    async def user_flow(i: int) -> tuple[int, int, int]:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://localhost:8000",
        ) as c:
            inc = await c.post("/api/v1/incidents", json={})
            assert inc.status_code == 201
            inc_id = inc.json()["id"]
            m = await c.post(
                f"/api/v1/incidents/{inc_id}/messages",
                json={"clientMessageId": f"c{i}", "content": f"Someone stole Rs. {4000 + i} via UPI on 2026-12-08."},
            )
            assert m.status_code == 200
            rev = (await c.post(f"/api/v1/incidents/{inc_id}/reports/review", json={})).json()
            ap = await c.post(
                f"/api/v1/incidents/{inc_id}/reports/{rev['reportId']}/approve",
                json={
                    "expectedReportRevision": rev["reportRevision"],
                    "expectedIncidentRevision": rev["sourceIncidentRevision"],
                    "acknowledgeReview": True,
                },
            )
            assert ap.status_code == 200
            pdf = await c.get(f"/api/v1/incidents/{inc_id}/reports/{rev['reportId']}/pdf")
            return m.status_code, ap.status_code, pdf.status_code

    async def run_all():
        return await asyncio.gather(*(user_flow(i) for i in range(5)))

    results = asyncio.run(run_all())
    assert all(r == (200, 200, 200) for r in results)


def test_phase6_8_security_revalidation_fresh_variants():
    fresh_secrets = [
        "O\u2060TP is 918273",
        "\ufeffMy password is FreshSecret!23",
        "என்\u200c ஓடிபி 918273",
        "en\u200b pin 4321",
    ]
    for s in fresh_secrets:
        with pytest.raises(ValueError):
            reject_sensitive_text(s, None)  # type: ignore[arg-type]

    # Legitimate Tamil & Tanglish must remain usable
    for ok in [
        "என் கடவுச்சொல் திருடப்பட்டது",
        "En password hack aagiduchu",
        "Someone stole Rs. 5,000 from my UPI account.",
    ]:
        assert reject_sensitive_text(ok, None) == ok  # type: ignore[arg-type]
