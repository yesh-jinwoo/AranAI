import asyncio
from uuid import UUID, uuid4
from weakref import WeakKeyDictionary
from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.agent.engine import restore
from app.api.v1.conversations import access
from app.db.session import get_session
from app.models.domain import Incident, ReportGeneration
from app.schemas.report_draft import SupportedLanguage
from app.schemas.report_review import (
    ReportApproveRequest,
    ReportListResponse,
    ReportRegenerateRequest,
    ReportReviewResponse,
    ReportReviewUpdateRequest,
    ReportValidationResult,
)
from app.schemas.reports import ConfirmReportRequest, GenerateReportRequest, RefreshReportRequest, ReviewReportRequest
from app.services.consolidation import consolidate
from app.services.ownership import owner
from app.services.pdf_export import (
    PdfEligibilityError,
    PdfValidationError,
    render_approved_report_pdf,
)
from app.services.report_composition import compose_report_draft, mark_stale_if_needed
from app.services.report_review import (
    REVIEW_GENERATOR_VERSION,
    ReviewConflictError,
    ReviewNotFoundError,
    ReviewValidationError,
    approve_review,
    create_or_get_review,
    delete_review,
    get_review,
    list_reviews,
    regenerate_review,
    update_review,
    validate_review,
)
from app.services.reports import VERSION, differences, document, draft, filing_value

router = APIRouter(prefix="/incidents/{incident_id}", tags=["reports"])
_PDF_SEMAPHORES: WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore] = WeakKeyDictionary()


def _pdf_semaphore() -> asyncio.Semaphore:
    loop = asyncio.get_running_loop()
    sem = _PDF_SEMAPHORES.get(loop)
    if sem is None:
        sem = asyncio.Semaphore(2)
        _PDF_SEMAPHORES[loop] = sem
    return sem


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
    if changes.get("sourceVersion", record.report_snapshot["sourceVersion"]) != record.incident.version:
        raise HTTPException(409)
    if str(revision) != record.report_snapshot["revision"]:
        raise HTTPException(409)
    record.report_snapshot = {**record.report_snapshot, **changes, "revision": str(uuid4())}
    result = document(record.incident, record)
    db.commit()
    return result


@router.patch("/report")
def edit(body: ReviewReportRequest | RefreshReportRequest, record=Depends(required_record), db: Session = Depends(get_session)):
    if isinstance(body, RefreshReportRequest):
        saved = record.report_snapshot
        if body.sourceVersion != record.incident.version or body.sourceVersion == saved["sourceVersion"]:
            raise HTTPException(409)
        latest = draft(record.incident)
        if set(body.choices) != {row["field"] for row in differences(saved, latest)}:
            raise HTTPException(409)
        # Rebuild from the locked incident. The browser sends decisions only.
        for key, choice in body.choices.items():
            if choice == "keep":
                for group in ("fields", "suggestions"):
                    latest[group].pop(key, None)
                    if key in saved[group]:
                        latest[group][key] = saved[group][key]
                if key == "category":
                    latest["assessment"] = saved["assessment"]
        latest.pop("revision")
        return update(db, record, body.revision, **latest)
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
    db.execute(delete(ReportGeneration).where(
        ReportGeneration.incident_id == incident.id,
        ReportGeneration.generator_version == VERSION,
    ))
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


@router.get("/reports", response_model=ReportListResponse)
def list_reviews_endpoint(
    incident_id: UUID,
    request: Request,
    res: Response,
    limit: int = 20,
    db: Session = Depends(get_session),
):
    incident = access(db, request, res, incident_id)
    res.headers["Cache-Control"] = "private, no-store"
    result = list_reviews(db, incident, limit=limit)
    db.rollback()
    return result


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
    res.headers["Cache-Control"] = "private, no-store"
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


@router.get("/reports/{report_id}/pdf")
async def export_report_pdf(
    incident_id: UUID,
    report_id: UUID,
    request: Request,
    res: Response,
    db: Session = Depends(get_session),
):
    incident = access(db, request, res, incident_id)
    request.app.state.lookup_limit.check(f"report_pdf:{incident.owner_session_id}")
    try:
        review = get_review(db, incident, report_id)
    except (ReviewNotFoundError, ReviewConflictError, ReviewValidationError) as exc:
        raise _map_review_error(exc) from None

    if review.lifecycleState != "approved" or review.approvedSnapshot is None:
        raise HTTPException(409, detail="Only an approved report can be exported to PDF.")
    if review.stale:
        raise HTTPException(409, detail="Cannot export a stale report; regenerate and re-approve first.")

    incident_ref = incident.reference
    expected_rev = review.reportRevision
    # Release DB transaction/locks before CPU-bound WeasyPrint rendering in threadpool.
    db.rollback()

    try:
        async with _pdf_semaphore():
            pdf_result = await run_in_threadpool(
                render_approved_report_pdf,
                review,
                incident_reference=incident_ref,
            )
    except PdfEligibilityError as exc:
        raise HTTPException(409, detail=str(exc)) from None
    except PdfValidationError as exc:
        raise HTTPException(422, detail=str(exc)) from None

    db.expire_all()
    latest_incident = access(db, request, res, incident_id)

    try:
        latest_review = get_review(db, latest_incident, report_id)
    except ReviewNotFoundError:
        raise HTTPException(404) from None
    finally:
        db.rollback()

    if (
        latest_review.lifecycleState != "approved"
        or latest_review.stale
        or latest_review.reportRevision != expected_rev
    ):
        raise HTTPException(409, detail="Report was modified or invalidated during PDF export.")

    return Response(
        content=pdf_result.content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{pdf_result.filename}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete("/reports/{report_id}", status_code=204)
def delete_review_endpoint(
    incident_id: UUID,
    report_id: UUID,
    request: Request,
    res: Response,
    db: Session = Depends(get_session),
):
    incident = access(db, request, res, incident_id)
    request.app.state.lookup_limit.check(f"report_delete:{incident.owner_session_id}")
    try:
        delete_review(db, incident, report_id)
    except (ReviewNotFoundError, ReviewConflictError, ReviewValidationError) as exc:
        raise _map_review_error(exc) from None
