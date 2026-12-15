"""Owner-scoped guidance preview; queries are transient."""

from datetime import date
from uuid import UUID
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.agent.engine import restore
from app.agent.privacy import sanitize
from app.api.v1.conversations import access
from app.db.session import get_session
from app.knowledge.retrieval import retrieve, UNKNOWN
from app.llm.composition import reviewed
from app.schemas.common import APIModel

router = APIRouter(prefix="/incidents/{incident_id}/guidance", tags=["guidance"])


class Lookup(APIModel):
    query: str = Field(min_length=1, max_length=2000)
    topK: int = Field(default=6, ge=1, le=8)


class Citation(BaseModel):
    sourceId: str
    title: str
    organization: str
    section: str
    url: str
    verified: date
    jurisdiction: str
    language: str


class Step(BaseModel):
    text: str
    citation: Citation


class Guidance(BaseModel):
    steps: list[Step]
    clarification: str | None


@router.post("", response_model=Guidance)
def lookup(
    incident_id: UUID,
    body: Lookup,
    request: Request,
    res: Response,
    db: Session = Depends(get_session),
):
    incident = access(db, request, res, incident_id)
    request.app.state.lookup_limit.check(str(incident.owner_session_id))
    ctx = restore(incident.conversation_context or {})
    platform = ctx.facts.get("platform")
    hits = retrieve(
        db,
        sanitize(body.query)[0],
        ctx.category,
        platform.value if platform else None,
        body.topK,
    )
    hits = reviewed(hits)
    steps = [
        Step(
            text=c.body,
            citation=Citation(
                sourceId=s.id,
                title=s.title,
                organization=s.publisher,
                section=c.heading,
                url=s.url,
                verified=s.verified,
                jurisdiction=s.metadata_json["jurisdiction"],
                language=s.metadata_json["language"],
            ),
        )
        for c, s in hits
    ]
    return Guidance(steps=steps, clarification=None if hits else UNKNOWN)
