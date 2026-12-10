from uuid import UUID, uuid4
from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.agent.engine import restore
from app.api.v1.conversations import access
from app.db.session import get_session
from app.models.domain import Incident, ReportGeneration
from app.schemas.report_draft import SupportedLanguage
from app.schemas.report_review import (
    ReportApproveRequest,
    ReportRegenerateRequest,
    ReportReviewResponse,
    ReportReviewUpdateRequest,
    ReportValidationResult,
)
from app.schemas.reports import ConfirmReportRequest, GenerateReportRequest, ReviewReportRequest
from app.services.consolidation import consolidate
from app.services.ownership import owner
from app.services.report_composition import compose_report_draft, mark_stale_if_needed
from app.services.report_review import (
    REVIEW_GENERATOR_VERSION,
    ReviewConflictError,
    ReviewNotFoundError,
    ReviewValidationError,
    approve_review,
    create_or_get_review,
    get_review,
    regenerate_review,
    update_review,
    validate_review,
)
from app.services.reports import VERSION, document, draft, filing_value

router = APIRouter(prefix="/incidents/{incident_id}", tags=["reports"])


class GenerateReportDraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    language: SupportedLanguage | None = None
    expectedRevision: int | None = Field(default=None, ge=1)
    idempotencyKey: str | None = Field(default=None, min_length=1, max_length=128)


class CreateReportReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    language: SupportedLanguage | None = None
    forceNew: bool = False


def _review_record(db: Session, incident: Incident, report_id: UUID) -> ReportGeneration:
    record = db.scalar(
        select(ReportGeneration).where(
            ReportGeneration.id == report_id,
            ReportGeneration.incident_id == incident.id,
            ReportGeneration.generator_version == REVIEW_GENERATOR_VERSION,
        )
    )
    if record is None:
        raise HTTPException(404)
    return record


def _map_review_error(exc: Exception) -> HTTPException:
    if isinstance(exc, ReviewNotFoundError):
        return HTTPException(404, detail=str(exc))
    if isinstance(exc, ReviewConflictError):
        return HTTPException(409, detail=str(exc))
    if isinstance(exc, ReviewValidationError):
        return HTTPException(422, detail=str(exc))
    return HTTPException(500)


def owned_incident(incident_id: UUID, request: Request, res: Response, db: Session = Depends(get_session)):
    return access(db, request, res, incident_id)


def current(db, incident):
    return db.scalar(select(ReportGeneration).where(
        ReportGeneration.incident_id == incident.id, ReportGeneration.generator_version == VERSION
    ).order_by(ReportGeneration.generated_at.desc()).limit(1))


def required_record(incident=Depends(owned_incident), db: Session = Depends(get_session)):
    record = current(db, incident)
    if record is None:
        raise HTTPException(404)
    return record


@router.post("/report")
def generate(body: GenerateReportRequest, incident: Incident = Depends(owned_incident), db: Session = Depends(get_session)):
    if not body.acknowledgeDisclaimer:
        raise HTTPException(422)
    record = current(db, incident)
    if record is None:
        record = ReportGeneration(incident_id=incident.id, generator_version=VERSION, report_snapshot=draft(incident))
        db.add(record)
        db.flush()
    result = document(incident, record)
    db.commit()
    return result


@router.get("/report")
def read(record=Depends(required_record)):
    return document(record.incident, record)


def update(db, record, revision, **changes):
    if str(revision) != record.report_snapshot["revision"]:
        raise HTTPException(409)
    record.report_snapshot = {**record.report_snapshot, **changes, "revision": str(uuid4())}
    result = document(record.incident, record)
    db.commit()
    return result


@router.patch("/report")
def edit(body: ReviewReportRequest, record=Depends(required_record), db: Session = Depends(get_session)):
    fields = dict(record.report_snapshot["fields"])
    for key, value in body.changes.items():
        clean = filing_value(key, value)
        if clean:
            fields[key] = clean
        else:
            fields.pop(key, None)
    suggestions = {key: value for key, value in record.report_snapshot["suggestions"].items()
                   if key not in body.changes}
    return update(db, record, body.revision, fields=fields, suggestions=suggestions, confirmed=False)


@router.post("/report/confirm")
def confirm(body: ConfirmReportRequest, record=Depends(required_record), db: Session = Depends(get_session)):
    return update(db, record, body.revision, confirmed=True)


@router.delete("/report", status_code=204)
def remove(incident=Depends(owned_incident), db: Session = Depends(get_session)):
    db.execute(delete(ReportGeneration).where(ReportGeneration.incident_id == incident.id))
    db.commit()


@router.post("/reports/draft")
def generate_draft(
    incident_id: UUID,
    request: Request,
    res: Response,
    body: GenerateReportDraftRequest | None = Body(default=None),
    db: Session = Depends(get_session),
):
    req = body or GenerateReportDraftRequest()
    session = owner(db, request, res, create=False)
    if session is None:
        raise HTTPException(404)
    request.app.state.lookup_limit.check(f"report_draft:{session.id}")

    incident = db.scalar(
        select(Incident).where(
            Incident.id == incident_id,
            Incident.owner_session_id == session.id,
        )
    )
    if incident is None:
        raise HTTPException(404)
    if req.expectedRevision is not None and req.expectedRevision != incident.version:
        raise HTTPException(409)

    ctx = restore(incident.conversation_context or {})
    lang = req.language or ctx.preferred_language or ctx.language or "en"
    if lang not in {"en", "ta", "ta-Latn"}:
        lang = "en"

    consolidated_snapshot = consolidate(db, incident)
    # Release any DB transaction/locks before potentially slow local LLM inference.
    db.rollback()

    draft_doc = compose_report_draft(
        db,
        consolidated_snapshot,
        language=lang,
        provider=request.app.state.generator,
    )

    db.expire_all()
    latest_version = db.scalar(
        select(Incident.version).where(
            Incident.id == incident_id,
            Incident.owner_session_id == session.id,
        )
    )
    if latest_version is None:
        raise HTTPException(404)

    draft_doc = mark_stale_if_needed(draft_doc, latest_version)
    return draft_doc.model_dump(mode="json")


@router.post("/reports/review", response_model=ReportReviewResponse)
def create_or_get_review_endpoint(
    incident_id: UUID,
    request: Request,
    res: Response,
    body: CreateReportReviewRequest | None = Body(default=None),
    db: Session = Depends(get_session),
):
    req = body or CreateReportReviewRequest()
    incident = access(db, request, res, incident_id)
    request.app.state.lookup_limit.check(f"report_review:{incident.owner_session_id}")
    try:
        return create_or_get_review(
            db,
            incident,
            language=req.language,
            provider=request.app.state.generator,
            force_new=req.forceNew,
        )
    except (ReviewNotFoundError, ReviewConflictError, ReviewValidationError) as exc:
        raise _map_review_error(exc) from None


@router.get("/reports/{report_id}", response_model=ReportReviewResponse)
def get_review_endpoint(
    incident_id: UUID,
    report_id: UUID,
    request: Request,
    res: Response,
    db: Session = Depends(get_session),
):
    incident = access(db, request, res, incident_id)
    try:
        result = get_review(db, incident, report_id)
        db.rollback()
        return result
    except (ReviewNotFoundError, ReviewConflictError, ReviewValidationError) as exc:
        raise _map_review_error(exc) from None


@router.patch("/reports/{report_id}", response_model=ReportReviewResponse)
def update_review_endpoint(
    incident_id: UUID,
    report_id: UUID,
    body: ReportReviewUpdateRequest,
    request: Request,
    res: Response,
    db: Session = Depends(get_session),
):
    incident = access(db, request, res, incident_id)
    request.app.state.lookup_limit.check(f"report_review:{incident.owner_session_id}")
    record = _review_record(db, incident, report_id)
    try:
        return update_review(db, incident, record, body, agent=request.app.state.agent)
    except (ReviewNotFoundError, ReviewConflictError, ReviewValidationError) as exc:
        raise _map_review_error(exc) from None


@router.post("/reports/{report_id}/validate", response_model=ReportValidationResult)
def validate_review_endpoint(
    incident_id: UUID,
    report_id: UUID,
    request: Request,
    res: Response,
    db: Session = Depends(get_session),
):
    incident = access(db, request, res, incident_id)
    record = _review_record(db, incident, report_id)
    try:
        result = validate_review(db, incident, record)
        db.rollback()
        return result
    except (ReviewNotFoundError, ReviewConflictError, ReviewValidationError) as exc:
        raise _map_review_error(exc) from None


@router.post("/reports/{report_id}/regenerate", response_model=ReportReviewResponse)
def regenerate_review_endpoint(
    incident_id: UUID,
    report_id: UUID,
    body: ReportRegenerateRequest,
    request: Request,
    res: Response,
    db: Session = Depends(get_session),
):
    incident = access(db, request, res, incident_id)
    request.app.state.lookup_limit.check(f"report_review:{incident.owner_session_id}")
    record = _review_record(db, incident, report_id)
    try:
        return regenerate_review(
            db,
            incident,
            record,
            body,
            provider=request.app.state.generator,
        )
    except (ReviewNotFoundError, ReviewConflictError, ReviewValidationError) as exc:
        raise _map_review_error(exc) from None


@router.post("/reports/{report_id}/approve", response_model=ReportReviewResponse)
def approve_review_endpoint(
    incident_id: UUID,
    report_id: UUID,
    body: ReportApproveRequest,
    request: Request,
    res: Response,
    db: Session = Depends(get_session),
):
    incident = access(db, request, res, incident_id)
    request.app.state.lookup_limit.check(f"report_review:{incident.owner_session_id}")
    record = _review_record(db, incident, report_id)
    try:
        return approve_review(db, incident, record, body)
    except (ReviewNotFoundError, ReviewConflictError, ReviewValidationError) as exc:
        raise _map_review_error(exc) from None
