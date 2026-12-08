import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from threading import Lock
from time import monotonic
from fastapi import HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.domain import AnonymousSession

COOKIE = 'aran_session'


class SessionCreationLimit:
    """Per-worker fixed window. Use an upstream limit across workers."""

    def __init__(self):
        self.lock = Lock()
        self.window = -1
        self.counts: dict[str, int] = {}
        self.total = 0

    def check(self, address: str) -> None:
        window = int(monotonic() // 60)
        with self.lock:
            if window != self.window:
                self.window = window
                self.counts.clear()
                self.total = 0
            count = self.counts.get(address, 0)
            if count >= 20 or self.total >= 300:
                raise HTTPException(429)
            self.counts[address] = count + 1
            self.total += 1


def owner(db: Session, request: Request, response: Response, *, create: bool = False) -> AnonymousSession | None:
    response.headers['Cache-Control'] = 'no-store'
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
        if not create:
            return None
        request.app.state.session_creation_limit.check(request.client.host if request.client else 'unknown')
        token = secrets.token_hex(32)
        record = AnonymousSession(secret_hash=hashlib.sha256(token.encode()).hexdigest(),
                                  expires_at=now + timedelta(days=7))
        db.add(record)
        db.flush()
        response.set_cookie(COOKIE, token, max_age=7*86400, httponly=True,
                            secure=request.url.scheme == 'https' or request.app.state.settings.app_env == 'production',
                            samesite='strict', path='/')
    return record
