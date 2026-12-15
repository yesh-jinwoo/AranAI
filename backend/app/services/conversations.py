from datetime import UTC, datetime
from app.models.domain import IncidentField, IncidentStatus, Provenance
from app.agent.engine import restore, snapshot
from app.agent.questions import missing, required
from app.agent.detector import CATEGORIES
from app.agent.privacy import sanitize, sanitize_tree

FIELDS = ['category', 'description', 'occurredAt', 'timeApprox', 'platform', 'suspects', 'financialLoss', 'actionsTaken']

def utc_iso(value):
    # SQLite drops the timezone on read; all stored timestamps are UTC.
    return value.replace(tzinfo=UTC).isoformat() if value.tzinfo is None else value.astimezone(UTC).isoformat()

def represent(incident):
    ctx = restore(incident.conversation_context or {})
    now = utc_iso(incident.updated_at)
    data = {key: {'value': None, 'provenance': 'system', 'updatedAt': now} for key in FIELDS}
    for key, fact in ctx.facts.items():
        if key in FIELDS:
            data[key] = {'value': sanitize_tree(fact.value), 'provenance': 'user', 'updatedAt': now}
    if ctx.category:
        data['category'] = {'value': {'code': ctx.category, 'label': CATEGORIES[ctx.category]},
            'provenance': 'ai_confirmed' if ctx.category_confirmed else 'ai_suggested', 'updatedAt': now}
    gaps = missing(ctx)
    req = required(ctx.category)
    progress = {'required': [k for k in req if k in FIELDS], 'completed': [k for k in req if k not in gaps and k in FIELDS], 'percent': round(100*(len(req)-len(gaps))/len(req))}
    state = 'ready_for_review' if not gaps else 'awaiting_confirmation' if ctx.category and not ctx.category_confirmed else 'collecting'
    reasons = {
        "prototype_ml": "Trained on synthetic examples. Please review the category.",
        "ml_family_rule_subtype": "The model suggested the category family. A keyword identified the subtype.",
        "user": "Category selected by the user.",
        "deterministic_rules": "Provisional keyword-based category.",
    }
    proposal = None if not ctx.category else {'category': data['category']['value'], 'confidence': ctx.category_confidence,
        'status': 'confirmed' if ctx.category_confirmed else 'proposed', 'rationale': [reasons.get(ctx.category_method, 'Please review the category.')], 'alternatives': []}
    from app.documents.api import describe
    from app.services.report_review import REVIEW_GENERATOR_VERSION, generate_report_reference, invalidate_if_stale
    review_rows = sorted(
        (r for r in incident.reports if r.generator_version == REVIEW_GENERATOR_VERSION),
        key=lambda r: (r.generated_at, str(r.id)),
        reverse=True,
    )
    latest_report = None
    if review_rows:
        top = review_rows[0]
        snap = top.report_snapshot or {}
        stale, _, r_state = invalidate_if_stale(incident, snap)
        created_dt = top.generated_at if top.generated_at.tzinfo else top.generated_at.replace(tzinfo=UTC)
        ref = top.report_reference or snap.get("reportReference") or generate_report_reference(created_dt, top.id)
        latest_report = {
            "reportId": str(top.id),
            "reportReference": ref,
            "reportRevision": int(snap.get("reportRevision", top.report_revision)),
            "lifecycleState": r_state,
            "stale": stale,
            "exportEligible": r_state == "approved" and not stale and bool(snap.get("approvedSnapshot")),
            "updatedAt": snap.get("updatedAt", utc_iso(top.generated_at)),
            "approvedAt": snap.get("approvedAt"),
        }
    data.update(id=str(incident.id), reference=incident.reference, version=incident.version,
        status='ready_for_review' if not gaps else 'collecting', createdAt=utc_iso(incident.created_at), updatedAt=now,
        evidence=[describe(e).model_dump(mode='json') for e in incident.evidence], completeness=progress, conversationState=state, nextField=ctx.pending_question,
        classification=proposal, progress={**progress, 'stage': 'review' if not gaps else 'collect'},
        reportReady=not gaps, capabilities={'pdf': True, 'uploads': True}, latestReport=latest_report)
    return data

def persist_context(db, incident, ctx):
    previous_facts = (incident.conversation_context or {}).get('facts', {})
    # Store field names only. Current user-provided values already live in facts.
    for key,fact in ctx.facts.items():
        old=previous_facts.get(key)
        if key in FIELDS and old and old.get("value") != fact.value:
            ctx.corrected_fields = ([k for k in ctx.corrected_fields if k!=key]+[key])[-8:]
    incident.conversation_context = snapshot(ctx)
    incident.version += 1
    incident.updated_at = datetime.now(UTC)
    incident.status = IncidentStatus.collecting if missing(ctx) else IncidentStatus.ready_for_review
    existing = {f.field_key: f for f in incident.fields}
    for key in previous_facts.keys() - ctx.facts.keys():
        if key != 'category' and key in existing:
            db.delete(existing[key])
    for key, fact in ctx.facts.items():
        if key == 'category':
            continue
        field = existing.get(key)
        if field is None:
            field = IncidentField(incident_id=incident.id, field_key=key, provenance=Provenance.user)
            db.add(field)
        field.value = fact.value
    category = existing.get('category')
    if ctx.category:
        if category is None:
            category = IncidentField(incident_id=incident.id, field_key='category')
            db.add(category)
        category.value = {'code': ctx.category, 'label': CATEGORIES[ctx.category]}
        category.provenance = Provenance.ai_confirmed if ctx.category_confirmed else Provenance.ai_suggested
    elif category is not None:
        db.delete(category)
    db.flush()

def response(incident, replies):
    data = represent(incident)
    return {'messages': replies, 'incidentPatch': data, 'classification': data['classification'],
        'extracted': [], 'suggestions': [], 'progress': data['progress'],
        'conversationState': data['conversationState'], 'nextField': data['nextField']}

def message_json(message):
    return {**({'generation': message.turn_result['generation']} if (message.turn_result or {}).get('generation') else {}), **({'guidance': True} if (message.turn_result or {}).get('guidance') else {}), 'id': message.client_message_id or str(message.id), 'role': message.role.value,
            'kind': message.kind.value, 'content': sanitize(message.content)[0], 'createdAt': utc_iso(message.created_at)}
