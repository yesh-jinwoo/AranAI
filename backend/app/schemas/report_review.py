"""Typed Pydantic v2 schemas for Phase 6.5 Report Review, Editing, Validation, Regeneration, and Approval."""

from datetime import date, datetime
import re
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.agent.privacy import sanitize
from app.schemas.evidence_summary import SupportedLanguage
from app.schemas.incidents import CategoryRef, FinancialLoss, SafeText
from app.schemas.report_draft import ReportDraft

ReportLifecycleState = Literal[
    "not_generated",
    "draft",
    "review_required",
    "editing",
    "validation_failed",
    "stale",
    "approved",
    "superseded",
]

RegenerableSection = Literal["summary", "narrative", "timeline", "evidence", "all"]

XSS_OR_UNSAFE = re.compile(r"<\s*script|</\s*script|javascript\s*:|on(?:load|error|click)\s*=", re.I)

EDITABLE_REPORT_FIELDS = [
    "title",
    "executiveSummary",
    "detailedNarrative",
    "uncertaintyNotes",
    "language",
    "description",
    "occurredAt",
    "timeApprox",
    "platform",
    "financialLoss",
    "transactionAuthorized",
    "accountAccessible",
    "actionsTaken",
    "category",
]

PROTECTED_REPORT_FIELDS = [
    "owner_id",
    "session_id",
    "incident_id",
    "approved",
    "approval_timestamp",
    "internal_evidence_id",
    "sha256",
    "source_revision",
    "classification_confidence",
    "referenceCode",
]


class ReviewRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EditableNarrativePatch(ReviewRecord):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    executiveSummary: str | None = Field(default=None, min_length=10, max_length=2000)
    detailedNarrative: str | None = Field(default=None, min_length=10, max_length=6000)
    uncertaintyNotes: str | None = Field(default=None, max_length=2000)
    language: SupportedLanguage | None = None

    @field_validator("title", "executiveSummary", "detailedNarrative", "uncertaintyNotes")
    @classmethod
    def check_safe_narrative(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if XSS_OR_UNSAFE.search(value):
            raise ValueError("Unsafe HTML or script content is not allowed.")
        if sanitize(value)[1]:
            raise ValueError("Sensitive credentials or private tokens are not allowed in report prose.")
        return value.strip()


class StructuredFactPatch(ReviewRecord):
    description: SafeText | None = None
    occurredAt: date | None = None
    timeApprox: str | None = Field(default=None, max_length=100)
    platform: SafeText | None = None
    financialLoss: FinancialLoss | None = None
    transactionAuthorized: bool | None = None
    accountAccessible: bool | None = None
    actionsTaken: list[SafeText] | None = Field(default=None, max_length=20)
    category: CategoryRef | None = None


class ReportReviewUpdateRequest(ReviewRecord):
    expectedReportRevision: int = Field(ge=1)
    expectedIncidentRevision: int = Field(ge=1)
    narrative: EditableNarrativePatch | None = None
    facts: StructuredFactPatch | None = None
    acknowledgeConflicts: bool | None = None


class ReportRegenerateRequest(ReviewRecord):
    expectedReportRevision: int = Field(ge=1)
    sections: list[RegenerableSection] = Field(default_factory=lambda: ["all"], min_length=1, max_length=5)
    overwriteManualEdits: bool = False
    language: SupportedLanguage | None = None


class ReportApproveRequest(ReviewRecord):
    expectedReportRevision: int = Field(ge=1)
    expectedIncidentRevision: int = Field(ge=1)
    acknowledgeReview: bool
    acknowledgeConflicts: bool = False


class ReportValidationResult(ReviewRecord):
    valid: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    inconsistencies: list[str] = Field(default_factory=list)
    conflictsRemaining: bool = False
    approvalEligible: bool = False


class ApprovedReportSnapshot(ReviewRecord):
    approvedReportId: UUID
    incidentId: UUID
    reportRevision: int = Field(ge=1)
    sourceIncidentRevision: int = Field(ge=1)
    evidenceRevisions: dict[str, int] = Field(default_factory=dict)
    language: SupportedLanguage
    content: ReportDraft
    approvedAt: datetime
    status: Literal["approved"] = "approved"
    contentFingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    fingerprintNote: str = (
        "Local SHA-256 integrity fingerprint of canonical JSON; not a legal or digital signature."
    )
    validation: ReportValidationResult


class ReportReviewResponse(ReviewRecord):
    reportId: UUID
    reportReference: str | None = None
    incidentId: UUID
    schemaVersion: Literal["1"] = "1"
    reportRevision: int = Field(ge=1)
    sourceIncidentRevision: int = Field(ge=1)
    evidenceRevisions: dict[str, int] = Field(default_factory=dict)
    language: SupportedLanguage
    lifecycleState: ReportLifecycleState
    stale: bool = False
    exportEligible: bool = False
    stalenessReasons: list[str] = Field(default_factory=list)
    manualEdits: list[str] = Field(default_factory=list)
    validation: ReportValidationResult
    content: ReportDraft
    approvedSnapshot: ApprovedReportSnapshot | None = None
    editableFields: list[str] = Field(default_factory=lambda: list(EDITABLE_REPORT_FIELDS))
    protectedFields: list[str] = Field(default_factory=lambda: list(PROTECTED_REPORT_FIELDS))
    createdAt: datetime | None = None
    updatedAt: datetime
    approvedAt: datetime | None = None


class ReportListItem(ReviewRecord):
    reportId: UUID
    reportReference: str
    reportRevision: int = Field(ge=1)
    sourceIncidentRevision: int = Field(ge=1)
    category: str | None = None
    language: SupportedLanguage
    lifecycleState: ReportLifecycleState
    stale: bool = False
    exportEligible: bool = False
    createdAt: datetime
    updatedAt: datetime
    approvedAt: datetime | None = None


class ReportListResponse(ReviewRecord):
    items: list[ReportListItem] = Field(default_factory=list)
    total: int = Field(ge=0)
