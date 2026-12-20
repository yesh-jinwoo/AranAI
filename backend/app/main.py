from threading import BoundedSemaphore
from collections.abc import Awaitable, Callable
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.api.v1.router import make_health, router as v1_router
from app.core.config import Settings, get_settings
from app.core.errors import error_response, http_exception_handler, unhandled_exception_handler, validation_exception_handler
from app.db.session import configure_database
from app.schemas.common import HealthResponse
from app.agent.engine import Engine
from app.ml.classifier import load_detector
from app.services.ownership import SessionCreationLimit
from sqlalchemy.exc import SQLAlchemyError

def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings(); configure_database(settings.database_url)
    app = FastAPI(title="ARAN AI API", version="0.1.0", docs_url="/docs" if settings.debug else None, redoc_url=None,
                  openapi_url=None if settings.app_env == "production" else "/openapi.json")
    app.state.agent = Engine(detector=load_detector())
    from app.llm.provider import Ollama
    app.state.generator = Ollama(settings) if settings.llm_enabled else None
    app.state.settings = settings
    app.state.session_creation_limit = SessionCreationLimit()
    app.state.upload_limit = SessionCreationLimit()
    app.state.lookup_limit = SessionCreationLimit()
    upload_connections = BoundedSemaphore(4)
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_allowed_origins), allow_credentials=True, allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Accept", "Authorization", "Content-Type", "X-CSRF-Token"])
    @app.middleware("http")
    async def body_limit(request: Request, call_next: Callable[[Request], Awaitable[JSONResponse]]):
        upload = request.method == 'POST' and request.url.path.rstrip('/').endswith('/evidence')
        limit = settings.upload_bytes + 8192 if upload else settings.max_request_bytes
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > limit: return error_response(413, "payload_too_large", "The request body is too large.")
        if upload and len(request.cookies.get('aran_session','')) != 64:
            return error_response(404,'not_found','The requested resource was not found.')
        if upload and not upload_connections.acquire(blocking=False):
            return error_response(429,'busy','Document processing is busy. Try again shortly.')
        try:
            chunks = []
            size = 0
            async for chunk in request.stream():
                size += len(chunk)
                if size > limit:
                    return error_response(413, 'payload_too_large', 'The request body is too large.')
                chunks.append(chunk)
            request._body = b''.join(chunks)
            return await call_next(request)
        finally:
            if upload:
                upload_connections.release()
    @app.middleware("http")
    async def response_headers(request: Request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        resp.headers.setdefault("Cache-Control", "no-store")
        return resp

    async def database_error(request, exc):
        return error_response(503, 'database_unavailable', 'The service database is currently unavailable.')
    app.add_exception_handler(SQLAlchemyError, database_error)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
    @app.get("/health", response_model=HealthResponse, include_in_schema=False)
    def health() -> HealthResponse | JSONResponse: return make_health()
    app.include_router(v1_router, prefix=settings.api_v1_prefix)
    return app

app = create_app()
