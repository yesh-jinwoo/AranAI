"""Operator-only full-stack prerequisites. Never return row data or exception text."""

import http.client
import json
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.knowledge.models import Section, Source
from app.llm.composition import CATALOG_ROWS, reviewed
from app.ml.classifier import load_detector


def catalog_ready(db):
    hits = db.execute(
        select(Section, Source)
        .join(Source)
        .where(
            Source.active.is_(True),
            Source.verified.between(date.today() - timedelta(days=180), date.today()),
        )
    ).all()
    actual = {(s.id, s.title, s.url, c.topic, c.body) for c, s in reviewed(hits)}
    return bool(actual) and actual == CATALOG_ROWS and len(hits) == len(actual)


def database_ready(settings):
    engine = create_engine(settings.database_url, connect_args={"connect_timeout": 4})
    try:
        with Session(engine) as db:
            db.execute(text("SET TRANSACTION READ ONLY"))
            db.execute(text("SET LOCAL statement_timeout = '5s'"))
            heads = ScriptDirectory(
                str(Path(__file__).resolve().parents[1] / "alembic")
            ).get_heads()
            live = set(db.scalars(text("SELECT version_num FROM alembic_version")))
            return bool(live) and live == set(heads) and catalog_ready(db)
    finally:
        engine.dispose()


def model_available(settings):
    if not settings.llm_enabled or settings.ollama_model != "qwen3:4b-instruct":
        return False
    url = urlsplit(settings.ollama_url)
    connection = http.client.HTTPConnection(url.hostname, url.port or 80, timeout=4)
    try:
        connection.request("GET", "/api/tags")
        response = connection.getresponse()
        if response.status != 200:
            return False
        data = json.loads(response.read(262144))
        return any(item["name"] == settings.ollama_model for item in data["models"])
    finally:
        connection.close()


def classifier_ready():
    detector = load_detector()
    return (
        getattr(detector, "version", None) == "prototype-2"
        and detector.threshold == 0.70
        and detector.scope_threshold == 0.65
        and detector.gate is not None
    )


def main():
    try:
        settings = Settings()
    except ValueError:
        print("configuration FAIL")
        return 1
    checks = {
        "production_configuration": lambda: settings.app_env == "production",
        "postgres_migrations_catalog": lambda: database_ready(settings),
        "prototype_2": classifier_ready,
        "qwen3_installed": lambda: model_available(settings),
    }
    failed = False
    for name, check in checks.items():
        try:
            ok = check()
        except Exception:  # noqa: BLE001 - suppress private connection details at the CLI boundary
            ok = False
        print(name, "PASS" if ok else "FAIL")
        failed |= not ok
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
