"""Versioned read model for incident review. Monetary values are decimal strings."""
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.agent.contracts import State
from app.schemas.incidents import CategoryCode


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Money(Record):
    amount: str = Field(pattern=r"^(?:0|[1-9]\d{0,8})\.\d{2}$")
    currency: Literal["INR"]


class IncidentFact(Record):
    value: Money | str | bool | list[str] | None
    origin: Literal["user", "user_corrected", "user_confirmed", "inference", "unknown"]
    status: Literal["provided", "inferred", "unknown", "skipped"]
    sourceMessageId: UUID | None = None
    precision: Literal["date", "approximate", "unspecified"] | None = None


class Assessment(Record):
    suggestedFamily: CategoryCode | None = None
    suggested: CategoryCode | None = None
    confirmed: CategoryCode | None = None
    confirmationStatus: Literal["confirmed", "suggested", "unclassified"] = "unclassified"
    method: Literal["prototype_ml", "ml_family_rule_subtype", "deterministic_rules", "user"] | None = None
    modelVersion: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)


class ReviewedValue(Record):
    key: str
    value: str | Money
    page: int | None = Field(default=None, ge=1)
    method: Literal["ocr", "text", "pdf-text"] | None = None
    origin: Literal["confirmed_evidence"] = "confirmed_evidence"


class AttachmentFacts(Record):
    id: UUID
    mimeType: str
    sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    confirmed: list[ReviewedValue]
    pendingCount: int
    confirmationStatus: Literal["confirmed", "partial", "unconfirmed", "none"] = "none"
    duplicateOf: UUID | None = None


class Discrepancy(Record):
    field: str
    evidenceId: UUID
    evidenceField: str
    reason: str


class Completeness(Record):
    available: list[str]
    essentialMissing: list[str]
    optionalMissing: list[str]
    unknown: list[str]
    skipped: list[str]
    unconfirmed: list[str]
    notApplicable: list[str]
    followUpQuestions: list[str]
    draftReady: bool
    reasons: list[str]


class ConsolidatedIncident(Record):
    schemaVersion: Literal["1"] = "1"
    incidentId: UUID
    revision: int
    createdAt: datetime
    updatedAt: datetime
    status: str
    consolidatedAt: datetime
    state: State
    preferredLanguage: Literal["en", "ta", "ta-Latn"] | None = None
    classification: Assessment
    facts: dict[str, IncidentFact]
    evidence: list[AttachmentFacts]
    conflicts: list[Discrepancy]
    verifiedGuidanceSections: list[str]
    guidanceGiven: list[str]
    completeness: Completeness
