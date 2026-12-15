"""Post-score state audit. Requires a migrated synthetic PostgreSQL test database."""

import os
from collections import Counter
from hashlib import sha256
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from checks.intent721 import FINAL, SHA


def audit(*, final=FINAL, digest=SHA, targets=None):
    url = os.environ["TEST_DATABASE_URL"]
    if (
        not (make_url(url).database or "").endswith("_test")
        or sha256(final.read_bytes()).hexdigest() != digest
    ):
        raise ValueError("Use an isolated *_test database and frozen fixture")
    os.environ.update(DATABASE_URL=url, LLM_ENABLED="false")
    from uuid import UUID

    from app.db.session import get_engine
    from app.main import app
    from app.models.domain import Incident

    counts = Counter()
    targets = targets or {27: 4826, 28: 1250, 29: 4912.50, 30: 4210, 31: 2700, 32: 4318}
    seeds = {
        "account": "Someone has taken over my Instagram account.",
        "two": "My transaction was ₹8000 but my actual loss was ₹3000.",
        "loss": "My GPay account had an unauthorized debit of 5000.",
    }
    with TestClient(app) as client:
        for n, line in enumerate(final.read_text().splitlines(), 1):
            key, labels, *qs = line.split("|")
            goal = labels.rstrip("!").split(",")[0]
            if goal not in {
                "completed",
                "correct",
                "hypothetical",
                "negated",
                "uncertain",
                "guidance",
            }:
                continue
            if n % 16 == 0:
                client.cookies.clear()
            for lang, q in zip(("en", "ta", "ta-Latn"), qs):
                res = client.post("/api/v1/incidents", json={"source": "web"})
                res.raise_for_status()
                incident = res.json()["id"]
                for turn in ([seeds[key]] if key in seeds else []) + [q]:
                    res = client.post(
                        f"/api/v1/incidents/{incident}/messages",
                        json={
                            "content": turn,
                            "clientMessageId": uuid4().hex,
                            "pendingField": None,
                        },
                    )
                    res.raise_for_status()
                with Session(get_engine()) as db:
                    facts = db.get(Incident, UUID(incident)).conversation_context[
                        "facts"
                    ]
                actions = facts.get("actionsTaken", {}).get("value") or []
                loss = (facts.get("financialLoss", {}).get("value") or {}).get("amount")
                expected = targets.get(n, {"loss": 5000, "two": 3000}.get(key))
                ok = loss == expected and bool(actions) == (goal == "completed")
                counts[goal, ok] += 1
                if not ok:
                    print(n, lang, goal, "loss", loss, "actions", len(actions))
    print(counts)
    return counts


if __name__ == "__main__":
    audit()
