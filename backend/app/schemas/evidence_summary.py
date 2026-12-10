"""Typed Pydantic v2 schemas for Phase 6.4 Intelligent Evidence Summary and Reference Management."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.consolidated import ReviewedValue

EvidenceCategory = Literal[
    "transaction_receipt",
    "payment_confirmation",
    "bank_statement_excerpt",
    "suspicious_message",
    "email_screenshot",
    "chat_screenshot",
    "account_security_notification",
    "suspicious_website_screenshot",
    "order_confirmation",
    "harassment_message",
    "identity_misuse_document",
    "device_security_notification",
    "complaint_acknowledgement",
    "other_supporting_document",
    "unknown",
]

EvidenceLifecycleState = Literal[
    "uploaded",
    "processing",
    "processed",
    "awaiting_confirmation",
    "partially_confirmed",
    "confirmed",
    "rejected",
    "unreadable",
    "processing_failed",
]

FactRelationship = Literal[
    "supports",
    "corroborates",
    "provides_context",
    "potentially_relates_to",
    "conflicts_with",
    "requires_clarification",
]

SupportedLanguage = Literal["en", "ta", "ta-Latn"]
GenerationMethod = Literal[
    "ollama",
    "deterministic",
    "fallback_timeout",
    "fallback_validation",
    "fallback_unavailable",
    "fallback_busy",
    "fallback_language",
]


class EvidenceRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EvidenceIntegrity(EvidenceRecord):
    algorithm: Literal["SHA-256"] = "SHA-256"
    sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    sizeBytes: int = Field(ge=0)
    note: str = Field(min_length=1, max_length=400)


class FactLink(EvidenceRecord):
    factKey: str
    relationship: FactRelationship
    note: str | None = None


class TimelineLink(EvidenceRecord):
    eventId: UUID
    relationship: str
    uncertain: bool = False


class PotentialDuplicate(EvidenceRecord):
    evidenceId: UUID
    referenceCode: str
    reason: str


class EvidenceConflict(EvidenceRecord):
    field: str
    evidenceId: UUID
    referenceCode: str
    reason: str


class EvidenceItemSummary(EvidenceRecord):
    evidenceId: UUID
    referenceCode: str = Field(pattern=r"^EVID-\d{3,}$")
    incidentId: UUID
    schemaVersion: Literal["1"] = "1"
    category: EvidenceCategory
    categoryConfidence: float | None = Field(default=None, ge=0, le=1)
    displayName: str = Field(min_length=1, max_length=255)
    mimeType: str
    sizeBytes: int = Field(ge=0)
    uploadedAt: datetime
    methods: list[str] = Field(default_factory=list)
    lifecycleState: EvidenceLifecycleState
    confirmedFields: list[ReviewedValue] = Field(default_factory=list)
    pendingCount: int = Field(ge=0)
    confirmationStatus: Literal["confirmed", "partial", "unconfirmed", "none"]
    revision: int = Field(ge=0)
    integrity: EvidenceIntegrity
    factLinks: list[FactLink] = Field(default_factory=list)
    timelineLinks: list[TimelineLink] = Field(default_factory=list)
    duplicateOf: UUID | None = None
    potentialDuplicates: list[PotentialDuplicate] = Field(default_factory=list)
    conflicts: list[EvidenceConflict] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    reviewRequired: bool = False
    description: str = Field(min_length=1, max_length=1200)
    descriptionMethod: GenerationMethod = "deterministic"


class EvidenceCompleteness(EvidenceRecord):
    providedCount: int = Field(ge=0)
    confirmedCount: int = Field(ge=0)
    unresolvedCount: int = Field(ge=0)
    potentiallyUseful: list[str] = Field(default_factory=list)
    missingNote: str


class EvidenceSummaryResponse(EvidenceRecord):
    schemaVersion: Literal["1"] = "1"
    incidentId: UUID
    sourceRevision: int = Field(ge=1)
    generatedAt: datetime
    language: SupportedLanguage
    generationMethod: GenerationMethod
    inventory: list[EvidenceItemSummary] = Field(default_factory=list)
    conflicts: list[EvidenceConflict] = Field(default_factory=list)
    completeness: EvidenceCompleteness
    limitationsStatement: str = Field(min_length=1, max_length=800)
