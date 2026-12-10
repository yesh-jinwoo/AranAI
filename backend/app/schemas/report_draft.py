"""Typed Pydantic v2 schemas for Phase 6.2 report draft composition."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.consolidated import Discrepancy, Money, ReviewedValue
from app.schemas.evidence_summary import EvidenceSummaryResponse
from app.schemas.incidents import CategoryCode
from app.schemas.timeline import IncidentTimeline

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


class DraftRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ReportMetadata(DraftRecord):
    draftId: UUID
    incidentId: UUID
    schemaVersion: Literal["1"] = "1"
    sourceRevision: int = Field(ge=1)
    generatedAt: datetime
    language: SupportedLanguage
    generationMethod: GenerationMethod
    fallbackReason: str | None = None
    status: Literal["draft"] = "draft"


class ReportClassification(DraftRecord):
    categoryCode: CategoryCode | None = None
    categoryLabel: str | None = None
    suggestedCode: CategoryCode | None = None
    suggestedLabel: str | None = None
    confirmationStatus: Literal["confirmed", "suggested", "unclassified"]
    method: Literal[
        "prototype_ml",
        "ml_family_rule_subtype",
        "deterministic_rules",
        "user",
    ] | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    uncertaintyWording: str = Field(min_length=1, max_length=400)


class StructuredIncidentDetails(DraftRecord):
    description: str | None = None
    occurredAt: str | None = None
    occurredAtPrecision: Literal["date", "approximate", "unspecified"] | None = None
    timeApprox: str | None = None
    platform: str | None = None
    timeline: str | None = None
    transactionAuthorized: bool | None = None
    accountAccessible: bool | None = None
    complaintSubmitted: bool | None = None
    factProvenance: dict[str, str] = Field(default_factory=dict)


class TransactionAmountEntry(DraftRecord):
    evidenceId: UUID
    amount: Money
    page: int | None = Field(default=None, ge=1)
    method: Literal["ocr", "text", "pdf-text"] | None = None
    origin: Literal["confirmed_evidence"] = "confirmed_evidence"


class FinancialInformation(DraftRecord):
    reportedLoss: Money | None = None
    reportedLossOrigin: Literal[
        "user",
        "user_corrected",
        "user_confirmed",
        "inference",
        "unknown",
    ] | None = None
    confirmedTransactionAmounts: list[TransactionAmountEntry] = Field(default_factory=list)
    hasAmountConflict: bool = False
    conflictNote: str | None = None


class EvidenceReference(DraftRecord):
    attachmentId: UUID
    mimeType: str
    sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    confirmationStatus: Literal["confirmed", "partial", "unconfirmed", "none"]
    confirmedFields: list[ReviewedValue] = Field(default_factory=list)
    pendingCount: int = Field(ge=0)
    duplicateOf: UUID | None = None


class RecommendedAction(DraftRecord):
    action: str = Field(min_length=1, max_length=600)
    sourceId: str | None = None
    priority: Literal["urgent", "standard"] = "standard"
    basis: Literal["verified_guidance", "completeness_gap"] = "verified_guidance"


class MissingAndConflicts(DraftRecord):
    essentialMissing: list[str] = Field(default_factory=list)
    optionalMissing: list[str] = Field(default_factory=list)
    unknown: list[str] = Field(default_factory=list)
    skipped: list[str] = Field(default_factory=list)
    unconfirmed: list[str] = Field(default_factory=list)
    conflicts: list[Discrepancy] = Field(default_factory=list)
    uncertaintyNotes: list[str] = Field(default_factory=list)
    followUpQuestions: list[str] = Field(default_factory=list)


class OfficialReference(DraftRecord):
    sourceId: str
    sectionId: str
    title: str
    publisher: str
    url: str
    verified: str


class ReportDraft(DraftRecord):
    metadata: ReportMetadata
    title: str = Field(min_length=1, max_length=200)
    classification: ReportClassification
    executiveSummary: str = Field(min_length=1, max_length=2000)
    detailedNarrative: str = Field(min_length=1, max_length=6000)
    structuredDetails: StructuredIncidentDetails
    financialInformation: FinancialInformation
    preliminaryEvidenceReferences: list[EvidenceReference] = Field(default_factory=list)
    actionsTaken: list[str] = Field(default_factory=list)
    recommendedNextActions: list[RecommendedAction] = Field(default_factory=list)
    missingAndConflicts: MissingAndConflicts
    officialReferences: list[OfficialReference] = Field(default_factory=list)
    disclaimer: str = Field(min_length=1, max_length=600)
    reviewRequired: bool = True
    stale: bool = False
    timeline: IncidentTimeline | None = None
    evidenceSummary: EvidenceSummaryResponse | None = None


class ReportProse(DraftRecord):
    """Restricted LLM output schema. Authoritative facts, IDs, amounts, dates, and URLs stay in Python."""

    title: str = Field(min_length=3, max_length=200)
    executiveSummary: str = Field(min_length=10, max_length=1500)
    detailedNarrative: str = Field(min_length=10, max_length=4000)
    uncertaintyNotes: list[str] = Field(default_factory=list, max_length=10)
    recommendationWording: list[str] = Field(default_factory=list, max_length=10)
