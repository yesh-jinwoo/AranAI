"""Build a local filing worksheet without generating narrative or translating testimony."""
import re
from uuid import uuid4

from app.agent.contracts import AnswerStatus, Fact
from app.agent.detector import CATEGORIES
from app.agent.engine import restore
from app.agent.privacy import sanitize
from app.schemas.reports import ReportRow, ReportSection
from app.services.conversations import utc_iso

LAYOUT = (
    ("overview", "Reporter account", (("category", "Suspected category"), ("description", "Incident narrative"))),
    ("timeline", "Timeline", (("occurredAt", "Date of incident"), ("timeApprox", "Approximate time"),
                             ("timeline", "Sequence of events"))),
    ("impact", "Impact", (("financialLoss", "Reported financial loss"), ("platform", "Affected platform"))),
    ("actions", "Actions already taken", (("actionsTaken", "Actions reported"),)),
    ("evidence", "Evidence references", (("evidenceReferences", "Reporter’s redacted references"),)),
)
VERSION = "phase6-v1"


def filing_value(key, value):
    if key == "financialLoss" and isinstance(value, dict):
        if value.get("amount") is None or value.get("currency", "INR") != "INR":
            return ""
        value = f"INR {value['amount']}"
    if isinstance(value, list):
        value = "\n".join(s for s in value if isinstance(s, str))
    if not isinstance(value, str):
        return ""
    clean = sanitize(value)[0]
    clean = re.sub(r"https?://[^\s<>]+", "[link removed]", clean, flags=re.I)
    clean = re.sub(r"[\w.+-]+@[\w.-]+", "[identifier removed]", clean)
    clean = re.sub(r"(?<!\d)(?:\+?91[ -]?)?[6-9]\d{9}(?!\d)", "[phone removed]", clean)
    clean = re.sub(r"(?:கடவுச்சொல்|ஓடிபி|ரகசிய எண்)\s*[:=]?\s*\S+", "[sensitive value removed]", clean)
    clean = clean.strip()
    if len(clean) > 4000:
        suffix = " [Additional text omitted. Review this field.]"
        return clean[:4000 - len(suffix)] + suffix
    return clean


def draft(incident):
    ctx = restore(incident.conversation_context or {})
    # Legacy incidents can have reviewed field rows predating conversation_context.
    if not incident.conversation_context:
        for row in incident.fields:
            if row.provenance not in {"user", "ai_confirmed"}:
                continue
            if row.field_key == "category" and isinstance(row.value, dict):
                ctx.category = row.value.get("code")
                ctx.category_confirmed = True
                ctx.category_method = "user"
            else:
                ctx.facts[row.field_key] = Fact(row.value, AnswerStatus.PROVIDED, "user-edit")
    fields = {}
    suggestions = {}
    if ctx.category_confirmed and ctx.category in CATEGORIES:
        fields["category"] = CATEGORIES[ctx.category]
    for _, _, rows in LAYOUT:
        for key, _ in rows:
            fact = ctx.facts.get(key)
            if fact and fact.status == AnswerStatus.PROVIDED and key != "category":
                value = filing_value(key, fact.value)
                if fact.direct_answer and key == "actionsTaken" and fact.value == []:
                    value = "Nothing yet"
                if value:
                    # Intake also stores parsed amounts, times and platforms as PROVIDED.
                    # Only direct testimony and explicitly reviewed fields enter the account.
                    if key in {"description", "evidenceReferences"} or fact.direct_answer or fact.source_message_id == "user-edit":
                        fields[key] = value
                    else:
                        suggestions[key] = value
    return {
        "fields": fields,
        "suggestions": suggestions,
        "sourceVersion": incident.version,
        "assessment": CATEGORIES.get(ctx.category) if ctx.category_method != "user" else None,
        "attachments": sorted(str(e.id) for e in incident.evidence),
        "confirmed": False,
        "revision": str(uuid4()),
    }


def differences(saved, latest):
    """Compare both the value and whether it is only a suggestion."""
    def entry(snapshot, key):
        if key in snapshot["fields"]:
            return {"value": snapshot["fields"][key], "suggested": False}
        value = snapshot["assessment"] if key == "category" else snapshot["suggestions"].get(key)
        return {"value": value, "suggested": bool(value)}

    changes = []
    for _, _, rows in LAYOUT:
        for key, label in rows:
            old, new = entry(saved, key), entry(latest, key)
            if old != new:
                changes.append({"field": key, "label": label, "saved": old, "latest": new})
    return changes


def document(incident, record):
    snap = record.report_snapshot
    fields = snap["fields"]
    sections = []
    assessment = snap["assessment"]
    suggestions = [ReportRow(
        label="Provisional classification", value=assessment or "Unavailable",
        provenance="ai_suggested" if assessment else "system",
        suggestedField="category" if assessment and not fields.get("category") else None,
    )] if assessment and not fields.get("category") else []
    for section_id, title, layout in LAYOUT:
        rows = []
        for key, label in layout:
            value = fields.get(key)
            rows.append(ReportRow(label=label, field=key, value=value or "Unknown",
                                  provenance="user" if value else "system"))
            if key in snap["suggestions"]:
                suggestions.append(ReportRow(label=label, value=snap["suggestions"][key],
                                             provenance="ai_suggested", suggestedField=key))
        if section_id == "evidence":
            rows.extend(ReportRow(label="Attachment reference", value=ref, provenance="system")
                        for ref in snap["attachments"])
        sections.append(ReportSection(id=section_id, title=title, rows=rows))
    if suggestions:
        sections.append(ReportSection(id="assessment", title="Assistant assessment", rows=suggestions))
    sections.append(ReportSection(id="official", title="Official reporting guidance for India", rows=[
        ReportRow(label="Filing options", provenance="system",
                  value="File at https://cybercrime.gov.in/. For suspected financial fraud, call 1930 promptly "
                        "and notify your bank. For immediate danger, call 112.")
    ]))
    stale = snap["sourceVersion"] != incident.version
    refresh = {}
    if stale:
        latest = draft(incident)
        refresh["refresh"] = {
            "sourceVersion": latest["sourceVersion"],
            "differences": differences(snap, latest),
            "attachmentsChanged": latest["attachments"] != snap["attachments"],
        }
    return {
        **refresh,
        "sourceChanged": stale,
        "incidentId": str(incident.id),
        "reference": incident.reference,
        "generatedAt": utc_iso(record.generated_at),
        "statusLabel": "Review required" if stale else ("Confirmed" if snap["confirmed"] else "Draft"),
        "confirmed": snap["confirmed"] and not stale,
        "revision": snap["revision"],
        "categoryLabel": fields.get("category") or "Incident report",
        "sections": [s.model_dump(exclude_none=True) for s in sections],
        "evidence": [],
        "recommendations": [],
        "disclaimer": "Prepared locally for personal review. ARAN has not sent this report to any authority.",
    }
