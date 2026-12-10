"""Phase 6.3 Intelligent Incident Timeline Generation Engine."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
import re
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.privacy import sanitize
from app.models.domain import Evidence, Incident, Message, MessageRole
from app.schemas.consolidated import ConsolidatedIncident, Money
from app.schemas.timeline import (
    EventType,
    IncidentTimeline,
    MetadataTimestamps,
    TemporalPrecision,
    TimelineConflict,
    TimelineEvent,
    TimelineRelationship,
)
from app.services.consolidation import PRIVATE, consolidate
from app.services.reports import filing_value

MONTHS = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

ISO_DATE_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
DMY_NAMED_RE = re.compile(
    r"\b(\d{1,2})\s+(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+(\d{4})\b",
    re.I,
)
MDY_NAMED_RE = re.compile(
    r"\b(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+(\d{1,2}),?\s+(\d{4})\b",
    re.I,
)
SLASH_DATE_RE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")

TIME_12H_RE = re.compile(r"\b(?:(around|about|approx(?:imately)?|சுமார்|sumaar)\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm|mani)\b", re.I)
TIME_24H_RE = re.compile(r"\b(?:(around|about|approx(?:imately)?|சுமார்|sumaar)\s+)?([01]?\d|2[0-3]):([0-5]\d)\b", re.I)
INVALID_TIME_RE = re.compile(r"\b(\d{2}):(\d{2})\b")

WORD_NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "இரண்டு": 2, "மூன்று": 3, "rendu": 2, "moonu": 3}

RELATIVE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:yesterday|nethu)\s+(?:night|evening)\b|நேற்று\s+இரவு", re.I), "yesterday"),
    (re.compile(r"\blast\s+night\b", re.I), "yesterday"),
    (re.compile(r"\b(?:yesterday|nethu)\b|நேற்று", re.I), "yesterday"),
    (re.compile(r"\b(?:this\s+morning|earlier\s+today|today|innaiku(?:\s+morning)?)\b|இன்று(?:\s+காலை)?", re.I), "today"),
    (re.compile(r"\b(?:two|\d+|rendu)\s+(?:days?\s+ago|naal\s+munnadi)\b|(?:இரண்டு|\d+)\s+நாட்களுக்கு\s+முன்பு", re.I), "days_ago"),
    (re.compile(r"\blast\s+week\b|கடந்த\s+வாரம்", re.I), "last_week"),
    (re.compile(r"\baround\s+midnight\b", re.I), "midnight"),
    (re.compile(r"\ba\s+few\s+hours\s+ago\b", re.I), "few_hours_ago"),
)

ABBREV_DOT_RE = re.compile(r"\b(Rs|No|Dr|Mr|Mrs|Ms|St|vs|approx|e\.g|i\.e)\.\s+", re.I)
CLAUSE_SPLIT_RE = re.compile(
    r"(?<=[.;])\s+|\s*(?:,?\s*\b(?:and\s+then|then|after\s+that|thereafter|the\s+next\s+morning)\b\s*|,\s*\blater\b\s*|\s*(?:பிறகு|அப்புறம்|apram)\s*)",
    re.I,
)

ACTION_EVENT_TYPES = frozenset({
    "evidence_collected",
    "bank_contacted",
    "payment_provider_contacted",
    "password_changed",
    "account_recovery_attempted",
    "platform_support_contacted",
    "complaint_submitted",
    "complaint_acknowledgement_received",
})


def _split_clauses(text: str) -> list[str]:
    protected = ABBREV_DOT_RE.sub(lambda m: f"{m.group(1)}\u0000 ", text)
    return [c.replace("\u0000", ".").strip() for c in CLAUSE_SPLIT_RE.split(protected) if c and c.strip()]
REL_OFFSET_RE = re.compile(r"\b(\d+)\s+(minutes?|hours?|days?)\s+later\b", re.I)
BEFORE_RE = re.compile(r"\bbefore\b|முன்பு|munnaadi", re.I)
AFTER_RE = re.compile(r"\b(?:after|then|later|next\s+morning)\b|பிறகு|அப்புறம்|apram", re.I)

AMOUNT_RE = re.compile(r"(?:INR|Rs\.?|₹)\s*(\d+(?:,\d{3})*(?:\.\d{1,2})?)", re.I)

EVENT_PATTERNS: tuple[tuple[re.Pattern[str], EventType, str], ...] = (
    (re.compile(r"\b(?:acknowledg(?:e)?ment|reference\s+number)\b", re.I), "complaint_acknowledgement_received", "Complaint acknowledgement received"),
    (re.compile(r"\b(?:submitted|filed|lodged)\s+(?:a\s+|the\s+|my\s+)?(?:complaint|report|ncrp)\b", re.I), "complaint_submitted", "Complaint submitted"),
    (re.compile(r"\b(?:contacted|called|informed|notified)\s+(?:the\s+|my\s+)?bank\b|\bcalled\s+1930\b", re.I), "bank_contacted", "Bank / helpline contacted"),
    (re.compile(r"\b(?:contacted|reported\s+to)\s+(?:phonepe|gpay|google\s*pay|paytm|upi)\b", re.I), "payment_provider_contacted", "Payment provider contacted"),
    (re.compile(r"\b(?:changed|reset)\s+(?:my\s+|the\s+)?password\b", re.I), "password_changed", "Password changed"),
    (re.compile(r"\b(?:recovery|recover\s+my\s+account)\b", re.I), "account_recovery_attempted", "Account recovery attempted"),
    (re.compile(r"\b(?:platform\s+support|instagram\s+support|meta\s+support|google\s+support)\b", re.I), "platform_support_contacted", "Platform support contacted"),
    (re.compile(r"\b(?:screenshots?|saved\s+evidence|collected\s+evidence)\b", re.I), "evidence_collected", "Evidence collected"),
    (re.compile(r"\b(?:anydesk|teamviewer|malware|apk|remote\s+access|virus)\b", re.I), "device_compromise_detected", "Device compromise detected"),
    (re.compile(r"\b(?:clicked|opened|tapped)\s+(?:the\s+|a\s+)?(?:link|url)\b", re.I), "suspicious_link_interaction", "Suspicious link interaction"),
    (re.compile(r"\b(?:entered|shared|gave|disclosed)\s+(?:my\s+|the\s+)?(?:otp|pin|password|kyc|cvv|details)\b", re.I), "information_disclosed", "Sensitive information disclosed"),
    (re.compile(r"\b(?:received|got)\s+(?:an?\s+)?(?:(?:suspicious|fake|fraudulent|scam|phishing)\s+)?(?:sms|email|message|whatsapp|call|phishing)\b", re.I), "suspicious_message_received", "Suspicious message or call received"),
    (re.compile(r"\b(?:unauthorized\s+login|unknown\s+device|logged\s+in\s+from)\b", re.I), "unauthorized_login_detected", "Unauthorized login detected"),
    (re.compile(r"\b(?:locked\s+out|lost\s+access|cannot\s+access|hacked)\b", re.I), "account_access_lost", "Account access lost"),
    (re.compile(r"\b(?:changed\s+my\s+email|changed\s+recovery|unauthorized\s+change)\b", re.I), "unauthorized_account_change", "Unauthorized account change"),
    (re.compile(r"\b(?:debited|deducted|unauthorized\s+debit|unauthorized\s+transfer|unauthorized\s+upi\s+(?:payment|transaction|debit)|upi\s+debit|transaction\s+alert)\b", re.I), "transaction_detected", "Unauthorized transaction detected"),
    (re.compile(r"\b(?:transferred|paid|sent\s+money|initiated\s+(?:a\s+)?(?:payment|transfer))\b", re.I), "transaction_initiated", "Transaction initiated"),
    (re.compile(r"\b(?:discovered\s+loss|noticed\s+missing|lost\s+(?:rs|inr|₹|\d))\b", re.I), "financial_loss_discovered", "Financial loss discovered"),
    (re.compile(r"\b(?:impersonat|fake\s+profile|identity\s+theft|misusing\s+my\s+identity)\b", re.I), "identity_misuse_detected", "Identity misuse detected"),
    (re.compile(r"\b(?:harass|threaten|blackmail|stalking|abusive)\b", re.I), "harassment_received", "Harassment or threat received"),
    (re.compile(r"\b(?:ordered|purchased|bought)\b", re.I), "suspicious_purchase", "Suspicious purchase made"),
    (re.compile(r"\b(?:never\s+arrived|not\s+delivered|delivery\s+issue)\b", re.I), "delivery_issue_discovered", "Delivery issue discovered"),
)


@dataclass
class _ParsedTemporal:
    occurred_date: str | None = None
    occurred_time: str | None = None
    timezone: str | None = None
    earliest_at: datetime | None = None
    latest_at: datetime | None = None
    original_expression: str | None = None
    time_description: str | None = None
    precision: TemporalPrecision = "unknown"
    uncertain: bool = False
    ambiguous_date: bool = False
    has_relative_order: bool = False
    relative_offset_minutes: int | None = None


def _sanitize_text(text: str | None) -> str:
    if not isinstance(text, str):
        return ""
    clean = sanitize(text)[0]
    clean = PRIVATE.sub("[identifier removed]", clean)
    clean = filing_value("text", clean)
    return clean.strip()


def _resolve_tz(timezone_name: str | None) -> tuple[ZoneInfo | None, str | None]:
    if not timezone_name:
        return None, None
    try:
        return ZoneInfo(timezone_name), timezone_name
    except (ZoneInfoNotFoundError, ValueError):
        return None, None


def _classify_event(text: str) -> tuple[EventType, str]:
    for pattern, ev_type, title in EVENT_PATTERNS:
        if pattern.search(text):
            return ev_type, title
    return "other_user_reported_event", "User-reported incident event"


def _extract_amount(text: str) -> Money | None:
    match = AMOUNT_RE.search(text)
    if not match:
        return None
    raw = match.group(1).replace(",", "")
    if "." not in raw:
        raw = f"{raw}.00"
    elif len(raw.split(".")[1]) == 1:
        raw = f"{raw}0"
    try:
        return Money(amount=raw, currency="INR")
    except Exception:
        return None


def _parse_time_only(text: str) -> tuple[str | None, bool, str | None]:
    m12 = TIME_12H_RE.search(text)
    if m12:
        approx = bool(m12.group(1))
        hour = int(m12.group(2))
        minute = int(m12.group(3) or 0)
        meridiem = m12.group(4).lower()
        if not (1 <= hour <= 12 and 0 <= minute <= 59):
            return None, True, f"Invalid time expression: {m12.group(0)}"
        if meridiem == "mani":
            if re.search(r"\b(?:evening|night|pm)\b", text, re.I) and hour < 12:
                hour += 12
        elif meridiem == "pm" and hour != 12:
            hour += 12
        elif meridiem == "am" and hour == 12:
            hour = 0
        return f"{hour:02d}:{minute:02d}", approx, m12.group(0)

    m24 = TIME_24H_RE.search(text)
    if m24:
        approx = bool(m24.group(1))
        hour = int(m24.group(2))
        minute = int(m24.group(3))
        return f"{hour:02d}:{minute:02d}", approx, m24.group(0)

    return None, False, None


def _parse_temporal(
    text: str,
    *,
    tz: ZoneInfo | None,
    tz_name: str | None,
    anchor_dt: datetime | None,
) -> _ParsedTemporal:
    parsed = _ParsedTemporal(timezone=tz_name)
    parsed_time, time_approx, time_expr = _parse_time_only(text)

    # Check for invalid HH:MM like 25:99 so we flag rather than silently drop
    for inv in INVALID_TIME_RE.finditer(text):
        h, m = int(inv.group(1)), int(inv.group(2))
        if h > 23 or m > 59:
            parsed.uncertain = True
            parsed.time_description = f"Unrecognized or invalid time '{inv.group(0)}'"
            parsed.original_expression = inv.group(0)
            return parsed

    # 1. Exact ISO date YYYY-MM-DD
    iso_m = ISO_DATE_RE.search(text)
    if iso_m:
        y, mo, d = int(iso_m.group(1)), int(iso_m.group(2)), int(iso_m.group(3))
        try:
            valid_d = date(y, mo, d)
            parsed.occurred_date = valid_d.isoformat()
            parsed.occurred_time = parsed_time
            parsed.original_expression = iso_m.group(0)
            if parsed_time:
                parsed.precision = "approximate_datetime" if time_approx else "exact_datetime"
                parsed.uncertain = time_approx
            else:
                parsed.precision = "exact_date"
            return parsed
        except ValueError:
            parsed.uncertain = True
            parsed.time_description = f"Invalid calendar date '{iso_m.group(0)}'"
            parsed.original_expression = iso_m.group(0)
            return parsed

    # 2. Named month date (e.g. 08 December 2026 or December 8, 2026)
    dmy_m = DMY_NAMED_RE.search(text)
    mdy_m = MDY_NAMED_RE.search(text)
    if dmy_m or mdy_m:
        try:
            if dmy_m:
                d, mo_s, y = int(dmy_m.group(1)), dmy_m.group(2).lower(), int(dmy_m.group(3))
                expr = dmy_m.group(0)
            else:
                mo_s, d, y = mdy_m.group(1).lower(), int(mdy_m.group(2)), int(mdy_m.group(3))
                expr = mdy_m.group(0)
            valid_d = date(y, MONTHS[mo_s], d)
            parsed.occurred_date = valid_d.isoformat()
            parsed.occurred_time = parsed_time
            parsed.original_expression = expr
            parsed.precision = (
                "approximate_datetime" if parsed_time and time_approx
                else "exact_datetime" if parsed_time
                else "exact_date"
            )
            parsed.uncertain = bool(parsed_time and time_approx)
            return parsed
        except ValueError:
            parsed.uncertain = True
            parsed.time_description = "Invalid named calendar date"
            return parsed

    # 3. Numeric slash date DD/MM/YYYY vs MM/DD/YYYY
    slash_m = SLASH_DATE_RE.search(text)
    if slash_m:
        a, b, y = int(slash_m.group(1)), int(slash_m.group(2)), int(slash_m.group(3))
        expr = slash_m.group(0)
        if a <= 12 and b <= 12 and a != b:
            parsed.ambiguous_date = True
            parsed.uncertain = True
            parsed.precision = "approximate_date"
            parsed.original_expression = expr
            parsed.time_description = f"Ambiguous date '{expr}' (DD/MM/YYYY vs MM/DD/YYYY); clarification needed."
            parsed.occurred_time = parsed_time
            return parsed
        day_val, mon_val = (a, b) if a > 12 else (b, a)
        try:
            valid_d = date(y, mon_val, day_val)
            parsed.occurred_date = valid_d.isoformat()
            parsed.occurred_time = parsed_time
            parsed.original_expression = expr
            parsed.precision = "exact_datetime" if parsed_time and not time_approx else "approximate_datetime" if parsed_time else "exact_date"
            return parsed
        except ValueError:
            parsed.uncertain = True
            parsed.time_description = f"Invalid calendar date '{expr}'"
            parsed.original_expression = expr
            return parsed

    # 4. Relative expressions (English, Tamil, Tanglish)
    for rel_re, kind in RELATIVE_PATTERNS:
        rel_m = rel_re.search(text)
        if rel_m:
            expr = rel_m.group(0)
            parsed.original_expression = f"{expr} {time_expr}".strip() if time_expr else expr
            parsed.occurred_time = parsed_time
            parsed.uncertain = True
            if tz is not None and anchor_dt is not None:
                local_anchor = anchor_dt.astimezone(tz)
                if kind == "yesterday":
                    parsed.occurred_date = (local_anchor.date() - timedelta(days=1)).isoformat()
                    parsed.precision = "approximate_datetime" if parsed_time else "approximate_date"
                elif kind == "today":
                    parsed.occurred_date = local_anchor.date().isoformat()
                    parsed.precision = "approximate_datetime" if parsed_time else "approximate_date"
                elif kind == "days_ago":
                    num_m = re.search(r"(\d+|two|rendu|இரண்டு|மூன்று|moonu)", expr, re.I)
                    n_days = int(num_m.group(1)) if num_m and num_m.group(1).isdigit() else WORD_NUMBERS.get(num_m.group(1).lower(), 2) if num_m else 2
                    parsed.occurred_date = (local_anchor.date() - timedelta(days=n_days)).isoformat()
                    parsed.precision = "approximate_datetime" if parsed_time else "approximate_date"
                elif kind == "last_week":
                    end_d = local_anchor.date() - timedelta(days=1)
                    start_d = end_d - timedelta(days=6)
                    parsed.earliest_at = datetime.combine(start_d, time.min, tzinfo=tz)
                    parsed.latest_at = datetime.combine(end_d, time.max, tzinfo=tz)
                    parsed.precision = "date_range"
                else:
                    parsed.precision = "approximate_datetime" if parsed_time else "relative_sequence"
                    parsed.has_relative_order = True
            else:
                parsed.precision = "relative_sequence"
                parsed.has_relative_order = True
                parsed.time_description = f"Relative expression '{parsed.original_expression}' preserved without fabricating exact date."
            return parsed

    # 5. Relative offset like "10 minutes later"
    off_m = REL_OFFSET_RE.search(text)
    if off_m:
        qty = int(off_m.group(1))
        unit = off_m.group(2).lower()
        mins = qty * (60 if unit.startswith("hour") else 1440 if unit.startswith("day") else 1)
        parsed.relative_offset_minutes = mins
        parsed.original_expression = off_m.group(0)
        parsed.precision = "relative_sequence"
        parsed.uncertain = True
        parsed.has_relative_order = True
        return parsed

    # 6. Time-only without date
    if parsed_time:
        parsed.occurred_time = parsed_time
        parsed.original_expression = time_expr
        parsed.precision = "approximate_datetime" if time_approx else "relative_sequence"
        parsed.uncertain = True
        return parsed

    # 7. Sequential marker without clock/date
    if AFTER_RE.search(text) or BEFORE_RE.search(text):
        parsed.precision = "relative_sequence"
        parsed.uncertain = True
        parsed.has_relative_order = True
        return parsed

    return parsed


def _apply_relative_anchor(event: TimelineEvent, prev: TimelineEvent, offset_mins: int | None, is_before: bool) -> TimelineEvent:
    rels = list(event.relationships)
    rels.append(
        TimelineRelationship(
            targetEventId=prev.eventId,
            relation="before" if is_before else ("approximately_after" if offset_mins else "after"),
            expression=event.originalExpression,
        )
    )
    updates: dict = {"relationships": rels}
    if not event.occurredDate and prev.occurredDate and not is_before:
        if offset_mins is not None and prev.occurredTime:
            base_dt = datetime.fromisoformat(f"{prev.occurredDate}T{prev.occurredTime[:5]}")
            new_dt = base_dt + timedelta(minutes=offset_mins)
            updates["occurredDate"] = new_dt.date().isoformat()
            updates["occurredTime"] = new_dt.strftime("%H:%M")
            updates["precision"] = "approximate_datetime"
        elif offset_mins is None and event.originalExpression and "next morning" in event.originalExpression.lower():
            next_d = date.fromisoformat(prev.occurredDate) + timedelta(days=1)
            updates["occurredDate"] = next_d.isoformat()
            updates["precision"] = "approximate_date"
        else:
            updates["occurredDate"] = prev.occurredDate
    return event.model_copy(update=updates)


def _is_duplicate_event(existing: TimelineEvent, candidate: TimelineEvent) -> bool:
    if existing.evidenceId and candidate.evidenceId:
        return existing.evidenceId == candidate.evidenceId
    if existing.eventType != candidate.eventType:
        return False
    # Distinct transactions with identical amounts remain separate unless description/source matches
    if existing.eventType in {"transaction_initiated", "transaction_detected"}:
        norm_a = re.sub(r"\W+", " ", existing.description.lower()).strip()
        norm_b = re.sub(r"\W+", " ", candidate.description.lower()).strip()
        if existing.sourceType != candidate.sourceType and existing.occurredDate == candidate.occurredDate and existing.amount == candidate.amount:
            return True
        return norm_a == norm_b and existing.occurredTime == candidate.occurredTime
    norm_a = re.sub(r"\W+", " ", existing.description.lower()).strip()
    norm_b = re.sub(r"\W+", " ", candidate.description.lower()).strip()
    return norm_a == norm_b or (len(norm_a) > 15 and (norm_a in norm_b or norm_b in norm_a))


def build_timeline(
    db: Session,
    incident: Incident | None,
    *,
    timezone_name: str | None = None,
    provider=None,  # reserved for optional LLM-assisted candidate extraction
    at: datetime | None = None,
    consolidated: ConsolidatedIncident | None = None,
) -> IncidentTimeline:
    """Build a chronological, privacy-safe IncidentTimeline from consolidated facts, user messages, and confirmed evidence."""
    now = at or datetime.now(UTC)
    if incident is None and consolidated is not None:
        incident = db.get(Incident, consolidated.incidentId)
    if consolidated is None:
        if incident is None:
            raise ValueError("Either incident or consolidated must be provided.")
        consolidated = consolidate(db, incident, at=now)

    facts = consolidated.facts
    tz, valid_tz_name = _resolve_tz(timezone_name)
    incident_id = consolidated.incidentId
    all_candidates: list[tuple[int, TimelineEvent]] = []
    seq_counter = 0

    occ_fact = facts.get("occurredAt")
    occ_date_fact = occ_fact.value if occ_fact and occ_fact.status in {"provided", "inferred"} and isinstance(occ_fact.value, str) and ISO_DATE_RE.fullmatch(occ_fact.value) else None
    occ_corrected = bool(occ_fact and occ_fact.origin == "user_corrected")
    platform_fact = facts.get("platform")
    default_platform = _sanitize_text(platform_fact.value) if platform_fact and platform_fact.status in {"provided", "inferred"} and isinstance(platform_fact.value, str) else None
    loss_fact = facts.get("financialLoss")
    default_amount = loss_fact.value if loss_fact and loss_fact.status in {"provided", "inferred"} and isinstance(loss_fact.value, Money) else None
    loss_corrected = bool(loss_fact and loss_fact.origin == "user_corrected")

    def _add_clauses(
        raw_text: str,
        *,
        source_type: str,
        source_id: UUID | None,
        anchor_dt: datetime | None,
        default_date: str | None = None,
        default_time: str | None = None,
        default_platform: str | None = None,
        default_amount: Money | None = None,
        conf_status: str = "user_reported",
    ) -> None:
        nonlocal seq_counter
        clean = _sanitize_text(raw_text)
        if not clean:
            return
        clauses = _split_clauses(clean)
        prev_ev: TimelineEvent | None = None
        for clause in clauses:
            ev_type, title = _classify_event(clause)
            parsed = _parse_temporal(clause, tz=tz, tz_name=valid_tz_name, anchor_dt=anchor_dt)
            if (
                source_type == "user_message"
                and ev_type == "other_user_reported_event"
                and parsed.occurred_date is None
                and parsed.occurred_time is None
                and parsed.earliest_at is None
                and parsed.original_expression is None
                and not parsed.has_relative_order
            ):
                continue
            is_action = ev_type in ACTION_EVENT_TYPES
            occ_date = parsed.occurred_date or (
                default_date if not is_action and not parsed.ambiguous_date and not parsed.has_relative_order else None
            )
            effective_conf = conf_status
            effective_uncertain = parsed.uncertain or parsed.ambiguous_date
            if (
                occ_corrected
                and occ_date_fact
                and not is_action
                and not parsed.ambiguous_date
                and occ_date is not None
                and occ_date != occ_date_fact
            ):
                occ_date = occ_date_fact
                effective_conf = "confirmed"
                effective_uncertain = False
            occ_time = parsed.occurred_time or default_time
            precision = parsed.precision
            if precision == "unknown" and occ_date:
                precision = "exact_datetime" if occ_time else "exact_date"
            ev_amount = _extract_amount(clause) or (default_amount if ev_type in {"transaction_initiated", "transaction_detected", "financial_loss_discovered"} else None)
            if loss_corrected and default_amount is not None and ev_type in {"transaction_initiated", "transaction_detected", "financial_loss_discovered"}:
                ev_amount = default_amount
            ev = TimelineEvent(
                eventId=uuid4(),
                incidentId=incident_id,
                eventType=ev_type,
                title=title,
                description=clause[:2000],
                occurredDate=occ_date,
                occurredTime=occ_time,
                timezone=parsed.timezone,
                earliestAt=parsed.earliest_at,
                latestAt=parsed.latest_at,
                originalExpression=parsed.original_expression,
                timeDescription=parsed.time_description,
                precision=precision,
                relationships=[],
                amount=ev_amount,
                platform=default_platform,
                sourceType=source_type,  # type: ignore[arg-type]
                sourceId=source_id,
                evidenceId=None,
                confirmationStatus=effective_conf,  # type: ignore[arg-type]
                uncertain=effective_uncertain,
                conflictReason=parsed.time_description if parsed.ambiguous_date else None,
                reviewRequired=parsed.ambiguous_date,
            )
            if prev_ev is not None and (parsed.has_relative_order or AFTER_RE.search(clause) or BEFORE_RE.search(clause)):
                ev = _apply_relative_anchor(ev, prev_ev, parsed.relative_offset_minutes, bool(BEFORE_RE.search(clause)))
            prev_ev = ev
            all_candidates.append((seq_counter, ev))
            seq_counter += 1

    # 1. Consolidated facts

    for fact_key in ("timeline", "description"):
        f = facts.get(fact_key)
        if f and f.status in {"provided", "inferred"} and isinstance(f.value, str):
            _add_clauses(
                f.value,
                source_type="consolidated_fact",
                source_id=f.sourceMessageId,
                anchor_dt=consolidated.createdAt,
                default_date=occ_date_fact,
                default_platform=default_platform,
                default_amount=default_amount,
                conf_status="confirmed" if occ_corrected else "user_reported",
            )

    actions_fact = facts.get("actionsTaken")
    if actions_fact and actions_fact.status in {"provided", "inferred"} and isinstance(actions_fact.value, list):
        for act in actions_fact.value:
            if isinstance(act, str):
                _add_clauses(
                    act,
                    source_type="consolidated_fact",
                    source_id=actions_fact.sourceMessageId,
                    anchor_dt=consolidated.createdAt,
                    default_platform=default_platform,
                )

    # 2. Sanitized user messages (never assistant/system messages)
    if incident is not None:
        user_msgs = db.scalars(
            select(Message)
            .where(Message.incident_id == incident.id, Message.role == MessageRole.user)
            .order_by(Message.created_at.asc(), Message.id.asc())
        ).all()
        for msg in user_msgs:
            _add_clauses(
                msg.content,
                source_type="user_message",
                source_id=msg.id,
                anchor_dt=msg.created_at,
                default_platform=default_platform,
                default_amount=default_amount if loss_corrected else None,
            )

    # 3. Confirmed evidence fields (NEVER unconfirmed OCR!)
    ev_rows = db.scalars(
        select(Evidence)
        .where(Evidence.incident_id == incident_id)
        .order_by(Evidence.created_at.asc(), Evidence.id.asc())
    ).all()
    ev_ref_map: dict[UUID, str] = {}
    used_ev_nums: set[int] = set()
    for r in ev_rows:
        if r.reference_code and r.reference_code.startswith("EVID-"):
            ev_ref_map[r.id] = r.reference_code
            try:
                used_ev_nums.add(int(r.reference_code.split("-")[1]))
            except (ValueError, IndexError):
                pass
    next_ev_seq = max(used_ev_nums, default=0) + 1
    for r in ev_rows:
        if r.id not in ev_ref_map:
            ev_ref_map[r.id] = f"EVID-{next_ev_seq:03d}"
            next_ev_seq += 1
    for item in sorted(consolidated.evidence, key=lambda x: str(x.id)):
        if item.id not in ev_ref_map:
            ev_ref_map[item.id] = f"EVID-{next_ev_seq:03d}"
            next_ev_seq += 1

    conflicts: list[TimelineConflict] = []
    for item in consolidated.evidence:
        if item.duplicateOf is not None or not item.confirmed:
            continue
        ev_date: str | None = None
        ev_time: str | None = None
        ev_amount: Money | None = None
        ev_platform: str | None = default_platform
        for rv in item.confirmed:
            if rv.key == "date" and isinstance(rv.value, str) and ISO_DATE_RE.fullmatch(rv.value):
                ev_date = rv.value
            elif rv.key == "time" and isinstance(rv.value, str):
                t_val, _, _ = _parse_time_only(rv.value)
                ev_time = t_val
            elif rv.key == "amount" and isinstance(rv.value, Money):
                ev_amount = rv.value
            elif rv.key == "platform" and isinstance(rv.value, str):
                ev_platform = _sanitize_text(rv.value)

        has_date_conflict = bool(ev_date and occ_date_fact and ev_date != occ_date_fact)
        ev_obj = TimelineEvent(
            eventId=uuid4(),
            incidentId=incident_id,
            eventType="transaction_detected" if ev_amount else "evidence_collected",
            title="Confirmed transaction evidence" if ev_amount else "Confirmed evidence record",
            description=f"Confirmed evidence ({item.mimeType})" + (f" for INR {ev_amount.amount}" if ev_amount else ""),
            occurredDate=ev_date,
            occurredTime=ev_time,
            timezone=valid_tz_name,
            precision="exact_datetime" if ev_date and ev_time else "exact_date" if ev_date else "unknown",
            amount=ev_amount,
            platform=ev_platform,
            sourceType="confirmed_evidence",
            evidenceId=item.id,
            evidenceReferences=[ev_ref_map[item.id]] if item.id in ev_ref_map else [],
            confirmationStatus="conflicting" if has_date_conflict else "confirmed",
            uncertain=has_date_conflict,
            conflictReason="Confirmed evidence date differs from reported occurredAt." if has_date_conflict else None,
            reviewRequired=has_date_conflict,
        )
        if has_date_conflict and ev_date and occ_date_fact:
            conflicts.append(
                TimelineConflict(
                    eventId=ev_obj.eventId,
                    field="occurredAt",
                    evidenceId=item.id,
                    reason="Confirmed evidence date differs from reported incident date.",
                    values=[occ_date_fact, ev_date],
                )
            )
        all_candidates.append((seq_counter, ev_obj))
        seq_counter += 1

    # 4. Deduplicate & apply user date corrections
    deduped: list[tuple[int, TimelineEvent]] = []
    for order_idx, cand in all_candidates:
        merged = False
        for i, (prev_idx, existing) in enumerate(deduped):
            if _is_duplicate_event(existing, cand):
                # Prefer confirmed or user-corrected date/time
                if cand.confirmationStatus == "confirmed" or (occ_corrected and cand.occurredDate):
                    deduped[i] = (prev_idx, cand)
                merged = True
                break
        if not merged:
            deduped.append((order_idx, cand))

    # 5. Partition into chronological events, uncertainOrderEvents, and undatedEvents
    dated_events: list[tuple[int, TimelineEvent]] = []
    uncertain_order: list[TimelineEvent] = []
    undated: list[TimelineEvent] = []
    missing_temporal: list[str] = []

    for order_idx, ev in deduped:
        if ev.conflictReason and "Ambiguous date" in ev.conflictReason:
            uncertain_order.append(ev)
            missing_temporal.append(ev.conflictReason)
        elif ev.occurredDate or ev.earliestAt or ev.relationships:
            dated_events.append((order_idx, ev))
        elif ev.precision == "relative_sequence" and ev.originalExpression:
            uncertain_order.append(ev)
            missing_temporal.append(f"Relative time '{ev.originalExpression}' needs timezone/date confirmation.")
        else:
            undated.append(ev)

    # Sort chronologically by occurredDate, occurredTime, earliestAt, then extraction order
    dated_events.sort(
        key=lambda pair: (
            pair[1].occurredDate or "9999-12-31",
            pair[1].occurredTime or "99:99",
            pair[1].earliestAt.isoformat() if pair[1].earliestAt else "9999-12-31T23:59:59",
            pair[0],
        )
    )

    evidence_uploaded_at = (
        sorted(e.created_at for e in incident.evidence)
        if incident is not None
        else []
    )

    return IncidentTimeline(
        schemaVersion="1",
        incidentId=incident_id,
        sourceRevision=consolidated.revision,
        generatedAt=now,
        events=[ev for _, ev in dated_events],
        undatedEvents=undated,
        uncertainOrderEvents=uncertain_order,
        conflicts=conflicts,
        missingTemporalInfo=list(dict.fromkeys(missing_temporal)),
        extractionMethod="deterministic",
        metadataTimestamps=MetadataTimestamps(
            incidentCreatedAt=consolidated.createdAt,
            incidentUpdatedAt=consolidated.updatedAt,
            evidenceUploadedAt=evidence_uploaded_at,
            reportGeneratedAt=now,
        ),
    )
