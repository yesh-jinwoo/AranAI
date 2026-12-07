"""Explicit maintenance entry point; removes expired sessions and their records.

Run only after choosing the seven-day anonymous-session retention policy:
python -m app.services.retention
"""
from datetime import UTC, datetime
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.config import Settings
from app.db.session import configure_database, get_engine
from app.models.domain import AnonymousSession

def purge_expired(db: Session) -> int:
    expired = db.scalars(select(AnonymousSession).where(AnonymousSession.expires_at <= datetime.now(UTC)).with_for_update()).all()
    for session in expired:
        db.delete(session)
    db.flush()
    return len(expired)

if __name__ == '__main__':
    configure_database(Settings().database_url)
    with Session(get_engine()) as db, db.begin():
        count = purge_expired(db)
    print(f'Removed {count} expired anonymous sessions and associated records.')
