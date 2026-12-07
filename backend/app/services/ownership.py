import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from fastapi import HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.domain import AnonymousSession

COOKIE = 'aran_session'

def owner(db: Session, request: Request, response: Response) -> AnonymousSession:
    origin = request.headers.get('origin')
    if request.method not in {'GET', 'HEAD'}:
        if origin and origin not in request.app.state.settings.cors_allowed_origins:
            raise HTTPException(403)
        if request.headers.get('sec-fetch-site') == 'cross-site':
            raise HTTPException(403)
    token = request.cookies.get(COOKIE, '')
    now = datetime.now(UTC)
    record = None
    if len(token) == 64:
        record = db.scalar(select(AnonymousSession).where(
            AnonymousSession.secret_hash == hashlib.sha256(token.encode()).hexdigest(),
            AnonymousSession.expires_at > now))
    if record is None:
        token = secrets.token_hex(32)
        record = AnonymousSession(secret_hash=hashlib.sha256(token.encode()).hexdigest(),
                                  expires_at=now + timedelta(days=7))
        db.add(record)
        db.flush()
        response.set_cookie(COOKIE, token, max_age=7*86400, httponly=True,
                            secure=request.url.scheme == 'https' or request.app.state.settings.app_env == 'production',
                            samesite='strict', path='/')
    return record
