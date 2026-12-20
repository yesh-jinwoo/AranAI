"""Entrypoint for the isolated release stack. Never print connection data."""
import os
import re
import subprocess
import sys
from pathlib import Path

import psycopg
from psycopg import sql


def secret(name):
    value = Path("/run/secrets", name).read_text().strip()
    if not re.fullmatch("[a-f0-9]{64}", value):
        raise ValueError("Expected 32 random bytes as lowercase hex")
    return value


def prepare():
    # Runs in the migration container only. This stack owns a dedicated database.
    admin = secret("db_owner")
    password = secret("db_runtime")
    if admin == password:
        raise ValueError("Separate database credentials required")
    os.environ["DATABASE_URL"] = f"postgresql+psycopg://aran_owner:{admin}@postgres/aran"
    with psycopg.connect(host="postgres", dbname="aran", user="aran_owner", password=admin) as db:
        db.execute("REVOKE ALL ON DATABASE aran FROM PUBLIC")
        db.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        if not db.execute("SELECT 1 FROM pg_roles WHERE rolname='aran_runtime'").fetchone():
            db.execute("CREATE ROLE aran_runtime LOGIN")
        db.execute(sql.SQL("ALTER ROLE aran_runtime PASSWORD {}").format(sql.Literal(password)))
        db.execute("GRANT CONNECT ON DATABASE aran TO aran_runtime")
    subprocess.run(["alembic", "upgrade", "head"], check=True)
    subprocess.run([sys.executable, "-m", "app.knowledge.ingest", "sync"], check=True)
    with psycopg.connect(host="postgres", dbname="aran", user="aran_owner", password=admin) as db:
        db.execute("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM aran_runtime")
        db.execute("GRANT USAGE ON SCHEMA public TO aran_runtime")
        db.execute("GRANT SELECT ON alembic_version, knowledge_sources, knowledge_chunks TO aran_runtime")
        db.execute("""GRANT SELECT, INSERT, UPDATE, DELETE ON anonymous_sessions, incidents,
                      incident_fields, messages, classification_assessments, evidence,
                      report_generations TO aran_runtime""")
    print("Migration and permissions PASS")


def runtime(mode):
    password = secret("db_runtime")
    os.environ["DATABASE_URL"] = f"postgresql+psycopg://aran_runtime:{password}@postgres/aran"
    with psycopg.connect(host="postgres", dbname="aran", user="aran_runtime", password=password) as db:
        ok = db.execute("""
            SELECT NOT (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls)
              AND NOT has_schema_privilege('public','CREATE')
              AND NOT has_database_privilege('aran','CREATE,TEMP')
              AND NOT EXISTS (SELECT FROM pg_auth_members WHERE member=pg_roles.oid)
              AND NOT EXISTS (
                SELECT FROM pg_class c WHERE c.relnamespace='public'::regnamespace AND c.relkind IN ('r','p') AND (
                  c.relowner=pg_roles.oid OR has_table_privilege(c.oid, 'TRUNCATE')
                  OR (relname IN ('alembic_version','knowledge_sources','knowledge_chunks')
                    AND has_table_privilege(c.oid,'INSERT,UPDATE,DELETE'))))
            FROM pg_roles WHERE rolname=current_user
        """).fetchone()
        if ok != (True,):
            raise RuntimeError("Unexpected runtime permissions")
    if mode == "check":
        print("runtime_permissions PASS", flush=True)
        os.execlp(sys.executable, sys.executable, "-m", "app.readiness")
    if mode != "serve":
        raise ValueError("Unsupported entrypoint")
    os.execlp("uvicorn", "uvicorn", "app.main:app", "--no-access-log", "--host", "0.0.0.0",
              "--port", "8000", "--forwarded-allow-ips", "*")


if __name__ == "__main__":
    try:
        if sys.argv[1] == "prepare":
            prepare()
        else:
            runtime(sys.argv[1])
    except Exception:
        sys.exit("Release database or startup check failed")
