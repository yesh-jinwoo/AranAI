from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from app.core.errors import error_response
from app.db.session import check_database_connection
from app.schemas.common import HealthResponse

router = APIRouter(tags=["system"])
from app.api.v1.conversations import router as conversations_router
router.include_router(conversations_router)
from app.api.v1.reports import router as reports_router
router.include_router(reports_router)
from app.documents.api import router as evidence_router
router.include_router(evidence_router)
from app.knowledge.api import router as guidance_router
router.include_router(guidance_router)

def make_health() -> HealthResponse | JSONResponse:
    if not check_database_connection(): return error_response(503, "database_unavailable", "The service database is currently unavailable.")
    return HealthResponse(status="ok", database="available", version="0.1.0")

@router.get("/health", response_model=HealthResponse, responses={503: {"description": "Database unavailable"}})
def versioned_health(_: Request) -> HealthResponse | JSONResponse: return make_health()
