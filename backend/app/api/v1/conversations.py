from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import Field
from sqlalchemy import select, func, delete
from sqlalchemy.orm import Session
from app.db.session import get_session
from app.models.domain import Incident, Message, MessageRole, MessageKind
from app.schemas.common import APIModel
from app.schemas.incidents import CreateIncidentRequest, CategoryCode
from app.services.ownership import owner
from app.services.conversations import represent, persist_context, response, message_json
from app.agent.engine import restore, Engine
from app.agent.privacy import sanitize, sanitize_tree
from app.agent.contracts import Fact, AnswerStatus

router = APIRouter(prefix='/incidents', tags=['conversations'])

class Turn(APIModel):
    clientMessageId: str = Field(min_length=1, max_length=128, pattern=r'^[A-Za-z0-9_-]+$')
    content: str = Field(min_length=1, max_length=4000)
    pendingField: str | None = Field(default=None, max_length=64)

class Confirmation(APIModel):
    category: CategoryCode
    confirmedByUser: bool

def access(db, request, res, incident_id=None):
    session = owner(db, request, res)
    if incident_id is None: return session
    item = db.scalar(select(Incident).where(Incident.id == incident_id, Incident.owner_session_id == session.id).with_for_update())
    if item is None: raise HTTPException(404)
    return item

@router.post('', status_code=201)
def create(body: CreateIncidentRequest, request: Request, res: Response, db: Session = Depends(get_session)):
    session = access(db, request, res)
    if db.scalar(select(func.count()).select_from(Incident).where(Incident.owner_session_id == session.id)) >= 100:
        raise HTTPException(429)
    item = Incident(owner_session_id=session.id, reference='ARAN-'+uuid4().hex[:16], conversation_context={})
    db.add(item)
    db.flush()
    result = represent(item)
    db.commit()
    return result

@router.get('')
def history(request: Request, res: Response, db: Session = Depends(get_session)):
    session = access(db, request, res)
    items = db.scalars(select(Incident).where(Incident.owner_session_id == session.id).order_by(Incident.updated_at.desc())).all()
    return {'items': [represent(x) for x in items], 'page': 1, 'pageSize': 100, 'total': len(items)}

@router.get('/{incident_id}')
@router.get('/{incident_id}/progress')
def detail(incident_id: UUID, request: Request, res: Response, db: Session = Depends(get_session)):
    return represent(access(db, request, res, incident_id))

@router.get('/{incident_id}/messages')
def messages(incident_id: UUID, request: Request, res: Response, db: Session = Depends(get_session)):
    access(db, request, res, incident_id)
    items = db.scalars(select(Message).where(Message.incident_id == incident_id).order_by(Message.created_at, Message.id)).all()
    return {'items': [message_json(m) for m in items]}

def process(db, item, text, key=None, confirm=None):
    received_at = datetime.now(UTC)
    clean, redacted = sanitize(text)
    if key:
        previous = db.scalar(select(Message).where(Message.incident_id == item.id, Message.client_message_id == key))
        if previous:
            if previous.content != clean: raise HTTPException(409)
            return previous.turn_result
    count = db.scalar(select(func.count()).select_from(Message).where(Message.incident_id == item.id, Message.created_at > datetime.now(UTC)-timedelta(minutes=1)))
    if count >= 60: raise HTTPException(429)
    ctx = restore(item.conversation_context or {})
    notices = Engine().turn(ctx, clean, key or str(uuid4()), confirm)
    if redacted: notices.insert(0, 'Sensitive values were removed. Please do not share credentials, tokens, or recovery codes.')
    persist_context(db, item, ctx)
    replies = []
    for content in notices:
        msg = Message(incident_id=item.id, role=MessageRole.assistant, kind=MessageKind.text, content=content, created_at=datetime.now(UTC))
        db.add(msg)
        db.flush()
        replies.append(message_json(msg))
    result = response(item, replies)
    if key:
        user = Message(incident_id=item.id, role=MessageRole.user, kind=MessageKind.text, content=clean, client_message_id=key, turn_result=result, created_at=received_at)
        db.add(user)
        result['userMessage'] = {'id': key, 'content': clean}
    db.commit()
    return result

@router.post('/{incident_id}/messages')
def send(incident_id: UUID, body: Turn, request: Request, res: Response, db: Session = Depends(get_session)):
    return process(db, access(db, request, res, incident_id), body.content, body.clientMessageId)

@router.post('/{incident_id}/classification/confirm')
def confirm(incident_id: UUID, body: Confirmation, request: Request, res: Response, db: Session = Depends(get_session)):
    if not body.confirmedByUser: raise HTTPException(422)
    return process(db, access(db, request, res, incident_id), '', confirm=body.category)

@router.patch('/{incident_id}')
def edit(incident_id: UUID, request: Request, res: Response, body: dict, db: Session = Depends(get_session)):
    from app.schemas.incidents import IncidentEditRequest
    from pydantic import ValidationError
    from fastapi.exceptions import RequestValidationError
    expected_version = body.pop('expectedVersion', None)
    try:
        edit = IncidentEditRequest.model_validate(sanitize_tree(body))
    except ValidationError as error:
        raise RequestValidationError(error.errors()) from None
    item = access(db, request, res, incident_id)
    if expected_version is not None and (type(expected_version) is not int or expected_version != item.version):
        raise HTTPException(409)
    expected = request.headers.get('if-match')
    if expected is not None and expected != str(item.version): raise HTTPException(409)
    ctx = restore(item.conversation_context or {})
    for key, value in edit.model_dump(mode='json', exclude_unset=True).items():
        if key == 'category' and value:
            ctx.category, ctx.category_confirmed = value['code'], True
        ctx.facts[key] = Fact(value, AnswerStatus.PROVIDED, 'user-edit')
    Engine().turn(ctx, '', 'user-edit')
    persist_context(db, item, ctx)
    result = represent(item)
    db.commit()
    return result

@router.delete('/{incident_id}', status_code=204)
def remove(incident_id: UUID, request: Request, res: Response, db: Session = Depends(get_session)):
    db.delete(access(db, request, res, incident_id))
    db.commit()

@router.delete('/{incident_id}/messages')
def clear(incident_id: UUID, request: Request, res: Response, db: Session = Depends(get_session)):
    item = access(db, request, res, incident_id)
    db.execute(delete(Message).where(Message.incident_id == item.id))
    result = represent(item)
    db.commit()
    return result
