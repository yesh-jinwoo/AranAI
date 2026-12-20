"""Read-only check for the isolated QA database. Pipe synthetic JSONL via stdin."""

import json
import sys
from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.knowledge.models import Section, Source
from app.llm.composition import reviewed
from app.models.domain import Message

KEYS = (
    "primary",
    "classification",
    "retrieval",
    "sections",
    "ollama",
    "exact_supports",
    "drafted_sections",
    "attached_sections",
    "draft_output_tokens",
    "generation_ms",
    "validation_ms",
    "fallback",
    "generation",
    "incident_revision",
)


def verify(db, rows):
    db.execute(text("SET TRANSACTION READ ONLY"))
    hits = db.execute(
        select(Section, Source)
        .join(Source)
        .where(
            Source.active.is_(True),
            Source.verified.between(date.today() - timedelta(days=180), date.today()),
        )
    ).all()
    catalog = {c.id: s.url for c, s in reviewed(hits)}
    print(len(catalog), "reviewed sections", file=sys.stderr)
    incidents = {}
    seen = set()
    for row in rows:
        if "error" in row:
            raise ValueError("Incomplete browser run")
        meta = []
        for msg in row["messages"]:
            key = UUID(msg["id"])
            assert key not in seen
            seen.add(key)
            item = db.get(Message, key)
            assert item.role.value == "assistant" and msg["content"] == item.content
            assert (
                incidents.setdefault(row["case"], item.incident_id) == item.incident_id
            )
            data = item.turn_result
            assert data["incident_revision"] == row["revision"]
            assert data.get("generation") == msg.get("generation")
            for sid in data.get("sections", []):
                assert catalog[sid] in item.content, (row["case"], sid)
            meta.append({k: data[k] for k in KEYS if k in data})
        print(json.dumps(meta))
    assert len(set(incidents.values())) == len(incidents)
    print(len(incidents), "incidents", len(seen), "matched replies", file=sys.stderr)


if __name__ == "__main__":
    with Session(create_engine(Settings().database_url)) as session:
        verify(session, map(json.loads, sys.stdin))
