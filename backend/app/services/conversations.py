from datetime import UTC, datetime
from uuid import uuid4
from sqlalchemy import select
from app.models.domain import IncidentField, Provenance
from app.agent.engine import restore, snapshot, Engine
from app.agent.questions import missing, required
from app.agent.detector import CATEGORIES

FIELDS = ['category', 'description', 'occurredAt', 'timeApprox', 'platform', 'suspects', 'financialLoss', 'actionsTaken']

def represent(incident):
    ctx = restore(incident.conversation_context or {})
    now = incident.updated_at.isoformat()
    data = {key: {'value': None, 'provenance': 'system', 'updatedAt': now} for key in FIELDS}
    for key, fact in ctx.facts.items():
        if key in FIELDS:
            data[key] = {'value': fact.value, 'provenance': 'user', 'updatedAt': now}
    if ctx.category:
        data['category'] = {'value': {'code': ctx.category, 'label': CATEGORIES[ctx.category]},
            'provenance': 'ai_confirmed' if ctx.category_confirmed else 'ai_suggested', 'updatedAt': now}
    gaps = missing(ctx)
    req = required(ctx.category)
    progress = {'required': [k for k in req if k in FIELDS], 'completed': [k for k in req if k not in gaps and k in FIELDS], 'percent': round(100*(len(req)-len(gaps))/len(req))}
    state = 'ready_for_review' if not gaps else 'awaiting_confirmation' if ctx.category and not ctx.category_confirmed else 'collecting'
    proposal = None if not ctx.category else {'category': data['category']['value'], 'confidence': None,
        'status': 'confirmed' if ctx.category_confirmed else 'proposed', 'rationale': ['Deterministic rules; no ML confidence is available.'], 'alternatives': []}
    data.update(id=str(incident.id), reference=incident.reference, version=incident.version,
        status='ready_for_review' if not gaps else 'collecting', createdAt=incident.created_at.isoformat(), updatedAt=now,
        evidence=[], completeness=progress, conversationState=state, nextField=ctx.pending_question,
        classification=proposal, progress={**progress, 'stage': 'review' if not gaps else 'collect'},
        reportReady=not gaps, capabilities={'pdf': False, 'uploads': False})
    return data

def persist_context(db, incident, ctx):
    incident.conversation_context = snapshot(ctx)
    incident.version += 1
    incident.updated_at = datetime.now(UTC)
    existing = {f.field_key: f for f in incident.fields}
    for key, fact in ctx.facts.items():
        field = existing.get(key)
        if field is None:
            field = IncidentField(incident_id=incident.id, field_key=key, provenance=Provenance.user)
            db.add(field)
        field.value = fact.value
    db.flush()

def response(incident, replies):
    data = represent(incident)
    return {'messages': replies, 'incidentPatch': data, 'classification': data['classification'],
        'extracted': [], 'suggestions': [], 'progress': data['progress'],
        'conversationState': data['conversationState'], 'nextField': data['nextField']}

def message_json(message):
    return {'id': message.client_message_id or str(message.id), 'role': message.role.value,
            'kind': message.kind.value, 'content': message.content, 'createdAt': message.created_at.isoformat()}
