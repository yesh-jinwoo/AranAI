"""Typed Pydantic v2 schemas for Phase 6.3 Intelligent Incident Timeline Generation."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.consolidated import Money

EventType = Literal[
    "suspicious_message_received",
    "suspicious_link_interaction",
    "information_disclosed",
    "unauthorized_login_detected",
    "account_access_lost",
    "unauthorized_account_change",
    "transaction_initiated",
    "transaction_detected",
    "financial_loss_discovered",
    "identity_misuse_detected",
    "harassment_received",
    "suspicious_purchase",
    "delivery_issue_discovered",
    "device_compromise_detected",
    "evidence_collected",
    "bank_contacted",
    "payment_provider_contacted",
    "password_changed",
    "account_recovery_attempted",
    "platform_support_contacted",
    "complaint_submitted",
    "complaint_acknowledgement_received",
    "other_user_reported_event",
]

TemporalPrecision = Literal[
    "exact_datetime",
    "exact_date",
    "approximate_datetime",
    "approximate_date",
    "date_range",
    "relative_sequence",
    "unknown",
]

EventRelation = Literal[
    "before",
    "after",
    "approximately_after",
    "same_period",
    "unknown_order",
]


class TimelineRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TimelineRelationship(TimelineRecord):
    targetEventId: UUID
    relation: EventRelation
    expression: str | None = None


class TimelineEvent(TimelineRecord):
    eventId: UUID
    incidentId: UUID
    eventType: EventType
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=2000)
    occurredDate: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    occurredTime: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}(?::\d{2})?$")
    timezone: str | None = None
    earliestAt: datetime | None = None
    latestAt: datetime | None = None
    originalExpression: str | None = None
    timeDescription: str | None = None
    precision: TemporalPrecision
    relationships: list[TimelineRelationship] = Field(default_factory=list)
    amount: Money | None = None
    platform: str | None = None
    sourceType: Literal[
        "consolidated_fact",
        "user_message",
        "confirmed_evidence",
        "llm_extracted",
    ]
    sourceId: UUID | None = None
    evidenceId: UUID | None = None
    evidenceReferences: list[str] = Field(default_factory=list)
    confirmationStatus: Literal[
        "confirmed",
        "user_reported",
        "unconfirmed",
        "conflicting",
    ]
    uncertain: bool = False
    conflictReason: str | None = None
    reviewRequired: bool = False


class TimelineConflict(TimelineRecord):
    eventId: UUID | None = None
    field: str
    evidenceId: UUID | None = None
    reason: str
    values: list[str] = Field(default_factory=list)


class MetadataTimestamps(TimelineRecord):
    incidentCreatedAt: datetime | None = None
    incidentUpdatedAt: datetime | None = None
    evidenceUploadedAt: list[datetime] = Field(default_factory=list)
    reportGeneratedAt: datetime | None = None


class IncidentTimeline(TimelineRecord):
    schemaVersion: Literal["1"] = "1"
    incidentId: UUID
    sourceRevision: int = Field(ge=1)
    generatedAt: datetime
    events: list[TimelineEvent] = Field(default_factory=list)
    undatedEvents: list[TimelineEvent] = Field(default_factory=list)
    uncertainOrderEvents: list[TimelineEvent] = Field(default_factory=list)
    conflicts: list[TimelineConflict] = Field(default_factory=list)
    missingTemporalInfo: list[str] = Field(default_factory=list)
    extractionMethod: Literal["deterministic", "ollama_assisted"] = "deterministic"
    metadataTimestamps: MetadataTimestamps
