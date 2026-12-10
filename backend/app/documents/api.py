import hashlib
from uuid import UUID, uuid4
from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Request,
    Response,
    UploadFile,
)
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.v1.conversations import access
from app.db.session import get_session
from app.models.domain import Evidence
from app.documents.contracts import Attachment, Decision, UploadResult
from app.documents.fields import normalized
from app.documents.process import analyze
from app.agent.contracts import Fact, AnswerStatus
from app.agent.engine import restore
from app.services.conversations import persist_context

router = APIRouter(prefix="/incidents/{incident_id}/evidence", tags=["evidence"])


def describe(row):
    a = row.analysis or {}
    return Attachment(
        id=row.id,
        referenceCode=row.reference_code,
        fileName=row.file_name,
        mimeType=row.mime_type,
        sizeBytes=row.size_bytes,
        uploadedAt=row.created_at,
        scanStatus=row.scan_status.value,
        fields=a.get("fields", []),
        methods=a.get("methods", []),
        redacted=a.get("redacted", False),
        readable=a.get("readable", False),
        revision=a.get("revision", 0),
        sha256=a.get("sha256"),
    )


def owned(db, request, res, incident_id, evidence_id):
    incident = access(db, request, res, incident_id)
    record = db.scalar(
        select(Evidence).where(
            Evidence.id == evidence_id, Evidence.incident_id == incident.id
        )
    )
    if record is None:
        raise HTTPException(404)
    return incident, record


@router.post("", response_model=UploadResult, status_code=201)
def upload(
    incident_id: UUID,
    request: Request,
    res: Response,
    file: UploadFile = File(),
    db: Session = Depends(get_session),
):
    incident = access(db, request, res, incident_id)
    request.app.state.upload_limit.check(str(incident.owner_session_id))
    if len(incident.evidence) >= 10:
        raise HTTPException(429)
    data = file.file.read(request.app.state.settings.upload_bytes + 1)
    if len(data) > request.app.state.settings.upload_bytes:
        raise HTTPException(413)
    name, mime = file.filename or "", file.content_type or ""
    result = analyze(name, mime, data)
    uid = uuid4()
    seq = incident.next_evidence_seq or 1
    ref_code = f"EVID-{seq:03d}"
    incident.next_evidence_seq = seq + 1
    proposals = result.pop("fields")
    # Persist only position and provenance until the user approves individual values.
    fields = [{k: v for k, v in field.items() if k != "value"} for field in proposals]
    record = Evidence(
        id=uid,
        incident_id=incident.id,
        reference_code=ref_code,
        file_name="Evidence." + name.rsplit(".", 1)[1].lower(),
        storage_key=uid.hex,
        mime_type=mime,
        size_bytes=len(data),
        analysis={
            **result,
            "fields": fields,
            "revision": 0,
            "sha256": hashlib.sha256(data).hexdigest(),
        },
    )
    db.add(record)
    incident.version += 1
    db.flush()
    public = Attachment.model_validate(
        {**describe(record).model_dump(), "fields": proposals}
    )
    db.commit()
    return {"evidence": public.model_dump()}


@router.get("/{evidence_id}", response_model=Attachment)
def status(
    incident_id: UUID,
    evidence_id: UUID,
    request: Request,
    res: Response,
    db: Session = Depends(get_session),
):
    return describe(owned(db, request, res, incident_id, evidence_id)[1])


@router.patch("/{evidence_id}", response_model=Attachment)
def review(
    incident_id: UUID,
    evidence_id: UUID,
    body: Decision,
    request: Request,
    res: Response,
    db: Session = Depends(get_session),
):
    item, row = owned(db, request, res, incident_id, evidence_id)
    info = dict(row.analysis or {})
    if body.revision != info.get("revision"):
        raise HTTPException(409)
    fields = list(info["fields"])
    if body.index >= len(fields):
        raise HTTPException(422)
    field = fields[body.index].copy()
    try:
        value = None if body.value is None else normalized(field["key"], body.value)
    except ValueError:
        raise HTTPException(422) from None
    field.update(value=value, confirmed=value is not None)
    fields[body.index] = field
    # Receipt amounts are distinct from incident financial loss. Preserve conflicting evidence.
    ctx = restore(item.conversation_context or {})
    key = "evidence_" + row.id.hex
    approved = [f for f in fields if f["confirmed"]]
    if approved:
        ctx.facts[key] = Fact(approved, AnswerStatus.PROVIDED, str(row.id))
    else:
        ctx.facts.pop(key, None)
    row.analysis = {**info, "fields": fields, "revision": body.revision + 1}
    persist_context(db, item, ctx)
    result = describe(row)
    db.commit()
    return result


@router.delete("/{evidence_id}", status_code=204)
def remove(
    incident_id: UUID,
    evidence_id: UUID,
    request: Request,
    res: Response,
    db: Session = Depends(get_session),
):
    item, row = owned(db, request, res, incident_id, evidence_id)
    ctx = restore(item.conversation_context or {})
    ctx.facts.pop("evidence_" + row.id.hex, None)
    persist_context(db, item, ctx)
    db.delete(row)
    db.commit()
