"""Phase 6.4 Intelligent Evidence Summary and Reference Management Service."""

from datetime import UTC, datetime
import re
from time import monotonic
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.privacy import sanitize
from app.core.privacy import security_text
from app.documents.fields import normalized
from app.llm.composition import Provider, unsafe_prose
from app.llm.provider import GenerationError
from app.models.domain import Evidence, EvidenceScanStatus, Incident
from app.schemas.consolidated import AttachmentFacts, ConsolidatedIncident, Money
from app.schemas.evidence_summary import (
    EvidenceCategory,
    EvidenceCompleteness,
    EvidenceConflict,
    EvidenceIntegrity,
    EvidenceItemSummary,
    EvidenceLifecycleState,
    EvidenceSummaryResponse,
    FactLink,
    GenerationMethod,
    PotentialDuplicate,
    SupportedLanguage,
    TimelineLink,
)
from app.schemas.timeline import IncidentTimeline
from app.services.consolidation import PRIVATE, consolidate
from app.services.timeline import build_timeline

SUPPORTED_LANGUAGES = ("en", "ta", "ta-Latn")
TAMIL_CHAR = re.compile(r"[\u0b80-\u0bff]")
HTML_TAG_RE = re.compile(r"<[^>]+>")

INTEGRITY_NOTE = (
    "SHA-256 verifies byte-level file identity only; it does not prove authenticity, origin, or legal admissibility."
)

LIMITATIONS_STATEMENTS = {
    "en": (
        "All evidence items are user-provided attachments. Automated OCR/text extraction can contain errors and "
        "unconfirmed fields are excluded from confirmed facts. SHA-256 hashes verify byte identity only and do not "
        "independently authenticate documents or establish legal admissibility."
    ),
    "ta": (
        "அனைத்து ஆதாரங்களும் பயனரால் வழங்கப்பட்ட இணைப்புகள் ஆகும். தானியங்கி OCR பிரித்தெடுத்தலில் பிழைகள் இருக்கலாம்; "
        "உறுதிப்படுத்தப்படாத விவரங்கள் விலக்கப்பட்டுள்ளன. SHA-256 ஹாஷ் கோப்பின் பைட் அடையாளத்தை மட்டுமே உறுதிப்படுத்துகிறது; "
        "ஆவணத்தின் நம்பகத்தன்மையையோ சட்டபூர்வ ஏற்பையோ இது நிரூபிக்காது."
    ),
    "ta-Latn": (
        "Anaithu aatharangalum payanaalar vazhangiya inaippugal aagum. OCR extraction-il pizhaigal irukkalaam; "
        "urudhippaduthaadha vivarangal vilakkappattullana. SHA-256 file byte identity-ai mattume urudhippaduthugiradhu; "
        "aavanathin unmaithanmaiyaiyo satta erpaiyo niroobikkadhu."
    ),
}

POTENTIALLY_USEFUL_BY_CATEGORY = {
    "upi_fraud": ["UPI transaction receipt or bank SMS", "Beneficiary/UPI ID screenshot", "Bank complaint reference"],
    "financial_fraud": ["Bank statement excerpt", "Payment confirmation", "Bank dispute acknowledgement"],
    "phishing": ["Phishing email/SMS screenshot", "Suspicious link or domain screenshot"],
    "social_media_hacking": ["Account security alert notification", "Platform recovery/support ticket"],
    "email_hacking": ["Security alert email/notification", "Unauthorized login alert screenshot"],
    "identity_theft": ["Impersonation profile screenshot", "Identity misuse notice"],
    "online_harassment": ["Chat/harassment message screenshots", "Account/profile URL screenshot"],
    "cyberstalking": ["Threat/harassment message screenshots", "Call/message log screenshot"],
    "fake_website": ["Order confirmation", "Payment receipt", "Fake website screenshot"],
    "other": ["Relevant screenshots or transaction records", "Device security notification"],
}

_DESC_SCHEMA = {
    "type": "object",
    "properties": {"description": {"type": "string"}},
    "required": ["description"],
    "additionalProperties": False,
}


class _DescOut(BaseModel):
    model_config = ConfigDict(extra="forbid")
    description: str = Field(min_length=5, max_length=600)


def _safe_display_name(raw_name: str | None, ref_code: str) -> str:
    if not raw_name or not isinstance(raw_name, str):
        return ref_code
    name = raw_name.replace("\\", "/").split("/")[-1]
    name = HTML_TAG_RE.sub("", name)
    name = re.sub(r"[\x00-\x1f\x7f<>:\"|?*]", "", name).strip()
    name = sanitize(name)[0]
    name = PRIVATE.sub("[redacted]", name).strip()
    return (name[:120] or ref_code)


def _classify_evidence(
    item: AttachmentFacts,
    row: Evidence | None,
    consolidated: ConsolidatedIncident,
) -> EvidenceCategory:
    keys = {rv.key for rv in item.confirmed}
    if "amount" in keys or "method" in keys:
        if item.mimeType == "application/pdf":
            return "bank_statement_excerpt"
        if "reference" in keys:
            return "payment_confirmation"
        return "transaction_receipt"
    if "domain" in keys or "indicator" in keys:
        return "suspicious_website_screenshot" if item.mimeType.startswith("image/") else "suspicious_message"
    cat = consolidated.classification.confirmed or consolidated.classification.suggested
    if cat == "phishing":
        return "email_screenshot" if item.mimeType.startswith("image/") else "suspicious_message"
    if cat in {"online_harassment", "cyberstalking"}:
        return "harassment_message"
    if cat in {"social_media_hacking", "email_hacking"}:
        return "account_security_notification"
    if cat == "fake_website":
        return "order_confirmation"
    if cat == "identity_theft":
        return "identity_misuse_document"
    if row and row.file_name.lower().endswith(".txt"):
        return "chat_screenshot"
    if item.confirmed:
        return "other_supporting_document"
    return "unknown"


def _lifecycle_state(item: AttachmentFacts, row: Evidence | None) -> EvidenceLifecycleState:
    if row is not None:
        if row.scan_status == EvidenceScanStatus.rejected:
            return "rejected"
        analysis = row.analysis or {}
        if analysis.get("readable") is False:
            return "unreadable"
        if row.scan_status == EvidenceScanStatus.pending and not item.confirmed and item.pendingCount == 0:
            return "uploaded"
    if item.confirmationStatus == "confirmed":
        return "confirmed"
    if item.confirmationStatus == "partial":
        return "partially_confirmed"
    if item.pendingCount > 0:
        return "awaiting_confirmation"
    return "processed"


def _deterministic_item_description(
    ref_code: str,
    category: EvidenceCategory,
    item: AttachmentFacts,
    lang: SupportedLanguage,
) -> str:
    cat_label = category.replace("_", " ")
    if item.confirmed:
        parts = []
        for rv in item.confirmed[:5]:
            val = f"{rv.value.currency} {rv.value.amount}" if isinstance(rv.value, Money) else str(rv.value)
            parts.append(f"{rv.key}: {val}")
        joined = "; ".join(parts)
        return {
            "en": f"{ref_code} ({cat_label}, {item.mimeType}): user-confirmed details — {joined}.",
            "ta": f"{ref_code} ({cat_label}, {item.mimeType}): பயனர் உறுதிப்படுத்திய விவரங்கள் — {joined}.",
            "ta-Latn": f"{ref_code} ({cat_label}, {item.mimeType}): payanaalar urudhippaduthiya vivarangal — {joined}.",
        }[lang][:1200]
    if item.pendingCount > 0:
        return {
            "en": f"{ref_code} ({cat_label}, {item.mimeType}): {item.pendingCount} extracted field(s) awaiting user confirmation.",
            "ta": f"{ref_code} ({cat_label}, {item.mimeType}): {item.pendingCount} பிரித்தெடுத்த விவரங்கள் பயனர் சரிபார்ப்பிற்காக நிலுவையில் உள்ளன.",
            "ta-Latn": f"{ref_code} ({cat_label}, {item.mimeType}): {item.pendingCount} extracted fields confirmation-kkaaga kaathirukkindrana.",
        }[lang][:1200]
    return {
        "en": f"{ref_code} ({cat_label}, {item.mimeType}): uploaded attachment with no confirmed extracted fields.",
        "ta": f"{ref_code} ({cat_label}, {item.mimeType}): உறுதிப்படுத்தப்பட்ட விவரங்கள் இல்லாத இணைப்பு.",
        "ta-Latn": f"{ref_code} ({cat_label}, {item.mimeType}): confirmed fields illaadha inaippu.",
    }[lang][:1200]


def _model_fields(item: AttachmentFacts) -> list[dict[str, str]]:
    """Only revalidated typed fields. Never send identifiers or raw OCR prose."""
    fields = []
    for rv in item.confirmed:
        if rv.key not in {"date", "time", "method", "platform", "status", "amount"}:
            continue
        if isinstance(rv.value, Money) != (rv.key == "amount"):
            continue
        raw = rv.value.amount if isinstance(rv.value, Money) else rv.value
        try:
            value = normalized(rv.key, raw)
        except (ArithmeticError, ValueError):
            continue
        fields.append({"key": rv.key, "value": f"INR {value}" if rv.key == "amount" else value})
        if len(fields) == 6:
            break
    return fields


def _grounded_description(desc, ref_code, fields):
    if unsafe_prose(desc):
        return False
    clean = security_text(desc)
    if re.search(
        r"\b(?:authentic|genuine|certified|verified|forged|usd|eur|gbp|dollars?|euros?)\b|[$€£]",
        clean, re.I,
    ):
        return False
    # Check reference identity separately so its digits cannot authorize a sum.
    rest = re.sub(rf"\b{re.escape(ref_code)}\b", "", clean)
    if re.search(r"\bEVID\b", rest, re.I):
        return False
    # Match whole typed values, including dates and times, before checking
    # for residual digits. An amount must retain its original INR unit.
    for row in sorted(fields, key=lambda f: len(f["value"]), reverse=True):
        value = row["value"]
        pattern = re.escape(value)
        if row["key"] == "amount":
            pattern = r"(?:INR\s*|₹\s*)" + re.escape(value.removeprefix("INR "))
        rest = re.sub(rf"(?<!\w){pattern}(?!\w|[.,]\d)", "", rest, flags=re.I)
    return not re.search(r"\d|₹|\bINR\b", rest, re.I)


def _enhance_description_with_ollama(
    provider: Provider,
    ref_code: str,
    category: EvidenceCategory,
    item: AttachmentFacts,
    lang: SupportedLanguage,
    fallback_desc: str,
) -> tuple[str, GenerationMethod]:
    if not getattr(provider.settings, "llm_enabled", True):
        return fallback_desc, "deterministic"
    if not provider.slots.acquire(blocking=False):
        return fallback_desc, "fallback_busy"
    try:
        timeout = min(max(int(getattr(provider.settings, "llm_timeout", 30)), 1), 45)
        deadline = monotonic() + timeout
        confirmed_summary = _model_fields(item)
        if not confirmed_summary:
            return fallback_desc, "deterministic"
        payload = {
            "referenceCode": ref_code,
            "category": category,
            "mimeType": item.mimeType,
            "confirmedFields": confirmed_summary,
            "pendingCount": item.pendingCount,
            "language": lang,
        }
        system = (
            "Summarize this user-provided evidence item in one factual sentence using ONLY confirmedFields. "
            "Do NOT invent hashes, URLs, authenticity claims, or unconfirmed values."
        )
        raw = provider.infer(system, payload, _DESC_SCHEMA, deadline, 128)
        out = _DescOut.model_validate(raw)
        desc = out.description.strip()
        if not _grounded_description(desc, ref_code, confirmed_summary):
            return fallback_desc, "fallback_validation"
        if lang == "ta" and not TAMIL_CHAR.search(desc):
            return fallback_desc, "fallback_language"
        if lang in {"en", "ta-Latn"} and TAMIL_CHAR.search(desc):
            return fallback_desc, "fallback_language"
        return desc, "ollama"
    except GenerationError as exc:
        code = str(exc)
        if code == "timeout":
            return fallback_desc, "fallback_timeout"
        if code == "provider_unavailable":
            return fallback_desc, "fallback_unavailable"
        return fallback_desc, "fallback_validation"
    except ValidationError:
        return fallback_desc, "fallback_validation"
    finally:
        provider.slots.release()


def assign_reference_codes(db: Session, incident_id: UUID, evidence_items: list[AttachmentFacts]) -> dict[UUID, tuple[str, Evidence | None]]:
    """Return mapping of evidenceId -> (EVID-xxx, Evidence ORM row | None) without mutating DB."""
    rows = db.scalars(
        select(Evidence)
        .where(Evidence.incident_id == incident_id)
        .order_by(Evidence.created_at.asc(), Evidence.id.asc())
    ).all()
    row_by_id = {r.id: r for r in rows}
    mapping: dict[UUID, tuple[str, Evidence | None]] = {}
    used_nums: set[int] = set()
    for r in rows:
        if r.reference_code and r.reference_code.startswith("EVID-"):
            try:
                used_nums.add(int(r.reference_code.split("-")[1]))
            except (ValueError, IndexError):
                pass
            mapping[r.id] = (r.reference_code, r)
    next_seq = max(used_nums, default=0) + 1
    for r in rows:
        if r.id not in mapping:
            mapping[r.id] = (f"EVID-{next_seq:03d}", r)
            next_seq += 1
    for item in sorted(evidence_items, key=lambda x: str(x.id)):
        if item.id not in mapping:
            mapping[item.id] = (f"EVID-{next_seq:03d}", row_by_id.get(item.id))
            next_seq += 1
    return mapping


def build_evidence_summary(
    db: Session,
    incident: Incident | None,
    *,
    language: str = "en",
    provider: Provider | None = None,
    consolidated: ConsolidatedIncident | None = None,
    timeline: IncidentTimeline | None = None,
    at: datetime | None = None,
) -> EvidenceSummaryResponse:
    """Build a read-only, privacy-safe EvidenceSummaryResponse with stable EVID-xxx references."""
    now = at or datetime.now(UTC)
    if incident is None and consolidated is not None:
        incident = db.get(Incident, consolidated.incidentId)
    if consolidated is None:
        if incident is None:
            raise ValueError("Either incident or consolidated must be provided.")
        consolidated = consolidate(db, incident, at=now)
    if timeline is None:
        timeline = build_timeline(db, incident, at=now, consolidated=consolidated)

    unsupported_lang = language not in SUPPORTED_LANGUAGES
    effective_lang: SupportedLanguage = language if not unsupported_lang else "en"  # type: ignore[assignment]

    ref_map = assign_reference_codes(db, consolidated.incidentId, consolidated.evidence)

    # Index timeline events by evidenceId
    events_by_ev: dict[UUID, list] = {}
    for ev in timeline.events + timeline.undatedEvents + timeline.uncertainOrderEvents:
        if ev.evidenceId:
            events_by_ev.setdefault(ev.evidenceId, []).append(ev)

    # Index conflicts by evidenceId
    conflicts_by_ev: dict[UUID, list[EvidenceConflict]] = {}
    all_conflicts: list[EvidenceConflict] = []
    for c in consolidated.conflicts:
        ref_code = ref_map.get(c.evidenceId, ("EVID-000", None))[0]
        ec = EvidenceConflict(field=c.field, evidenceId=c.evidenceId, referenceCode=ref_code, reason=c.reason)
        conflicts_by_ev.setdefault(c.evidenceId, []).append(ec)
        all_conflicts.append(ec)

    # Precompute signature for potential duplicates (same amount+currency+(date or platform), different SHA-256)
    signatures: dict[UUID, tuple[str | None, str | None, str | None]] = {}
    for item in consolidated.evidence:
        amt = next((f"{rv.value.currency}:{rv.value.amount}" for rv in item.confirmed if rv.key == "amount" and isinstance(rv.value, Money)), None)
        dt = next((str(rv.value) for rv in item.confirmed if rv.key == "date"), None)
        plat = next((str(rv.value).lower() for rv in item.confirmed if rv.key == "platform"), None)
        if amt and (dt or plat):
            signatures[item.id] = (amt, dt, plat)

    inventory: list[EvidenceItemSummary] = []
    overall_method: GenerationMethod = "fallback_language" if unsupported_lang else "deterministic"

    for item in consolidated.evidence:
        ref_code, row = ref_map[item.id]
        analysis = (row.analysis or {}) if row else {}
        category = _classify_evidence(item, row, consolidated)
        lifecycle = _lifecycle_state(item, row)
        display_name = _safe_display_name(row.file_name if row else None, ref_code)
        size_bytes = row.size_bytes if row else 0
        uploaded_at = row.created_at if row else consolidated.createdAt
        methods = list(analysis.get("methods", [])) or sorted({rv.method for rv in item.confirmed if rv.method})
        revision = int(analysis.get("revision", 0))

        # Fact links
        fact_links: list[FactLink] = []
        item_conflicts = conflicts_by_ev.get(item.id, [])
        conflict_fields = {c.field for c in item_conflicts}
        for c in item_conflicts:
            fact_links.append(FactLink(factKey=c.field, relationship="conflicts_with", note=c.reason))
        for rv in item.confirmed:
            mapped_key = {"amount": "financialLoss", "date": "occurredAt", "platform": "platform"}.get(rv.key)
            if mapped_key and mapped_key not in conflict_fields:
                fact_links.append(FactLink(factKey=mapped_key, relationship="corroborates"))
            elif not mapped_key:
                fact_links.append(FactLink(factKey=rv.key, relationship="provides_context"))
        if item.pendingCount > 0:
            fact_links.append(
                FactLink(
                    factKey="evidence",
                    relationship="requires_clarification",
                    note=f"{item.pendingCount} extracted field(s) await user confirmation.",
                )
            )

        # Timeline links
        tl_links = [
            TimelineLink(
                eventId=ev.eventId,
                relationship=ev.eventType,
                uncertain=ev.uncertain,
            )
            for ev in events_by_ev.get(item.id, [])
        ]

        # Potential duplicates
        pot_dups: list[PotentialDuplicate] = []
        sig = signatures.get(item.id)
        if sig:
            for other in consolidated.evidence:
                if other.id == item.id or other.id == item.duplicateOf or item.duplicateOf == other.id:
                    continue
                if other.sha256 and item.sha256 and other.sha256 == item.sha256:
                    continue
                if signatures.get(other.id) == sig:
                    pot_dups.append(
                        PotentialDuplicate(
                            evidenceId=other.id,
                            referenceCode=ref_map[other.id][0],
                            reason="Matches confirmed amount and date/platform with a different file hash.",
                        )
                    )

        limitations: list[str] = ["User-provided attachment; authenticity is not independently verified."]
        if item.pendingCount > 0:
            limitations.append(f"{item.pendingCount} unconfirmed extracted field(s) excluded until reviewed.")
        if item.duplicateOf is not None:
            limitations.append(f"Exact SHA-256 duplicate of {ref_map.get(item.duplicateOf, ('EVID-000', None))[0]}.")

        det_desc = _deterministic_item_description(ref_code, category, item, effective_lang)
        desc, desc_method = det_desc, "deterministic"
        if unsupported_lang:
            desc_method = "fallback_language"
        elif provider is not None:
            desc, desc_method = _enhance_description_with_ollama(
                provider, ref_code, category, item, effective_lang, det_desc
            )
            if desc_method != "deterministic":
                overall_method = desc_method

        inventory.append(
            EvidenceItemSummary(
                evidenceId=item.id,
                referenceCode=ref_code,
                incidentId=consolidated.incidentId,
                category=category,
                categoryConfidence=None,
                displayName=display_name,
                mimeType=item.mimeType,
                sizeBytes=size_bytes,
                uploadedAt=uploaded_at,
                methods=methods,
                lifecycleState=lifecycle,
                confirmedFields=list(item.confirmed),
                pendingCount=item.pendingCount,
                confirmationStatus=item.confirmationStatus,
                revision=revision,
                integrity=EvidenceIntegrity(
                    sha256=item.sha256,
                    sizeBytes=size_bytes,
                    note=INTEGRITY_NOTE,
                ),
                factLinks=fact_links,
                timelineLinks=tl_links,
                duplicateOf=item.duplicateOf,
                potentialDuplicates=pot_dups,
                conflicts=item_conflicts,
                limitations=limitations,
                reviewRequired=bool(item.pendingCount > 0 or item_conflicts or lifecycle in {"unreadable", "rejected"}),
                description=desc,
                descriptionMethod=desc_method,
            )
        )

    confirmed_count = sum(1 for item in inventory if item.confirmationStatus == "confirmed")
    unresolved_count = sum(1 for item in inventory if item.pendingCount > 0 or item.confirmationStatus in {"unconfirmed", "partial"})
    cat_code = consolidated.classification.confirmed or consolidated.classification.suggested or "other"
    useful = POTENTIALLY_USEFUL_BY_CATEGORY.get(cat_code, POTENTIALLY_USEFUL_BY_CATEGORY["other"])
    missing_note = (
        "No evidence attachments have been uploaded yet."
        if not inventory
        else f"{confirmed_count} of {len(inventory)} item(s) fully confirmed; {unresolved_count} item(s) have pending review."
    )

    return EvidenceSummaryResponse(
        incidentId=consolidated.incidentId,
        sourceRevision=consolidated.revision,
        generatedAt=now,
        language=effective_lang,
        generationMethod=overall_method,
        inventory=inventory,
        conflicts=all_conflicts,
        completeness=EvidenceCompleteness(
            providedCount=len(inventory),
            confirmedCount=confirmed_count,
            unresolvedCount=unresolved_count,
            potentiallyUseful=useful,
            missingNote=missing_note,
        ),
        limitationsStatement=LIMITATIONS_STATEMENTS[effective_lang],
    )
