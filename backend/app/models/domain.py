import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, Float, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class IncidentStatus(str, enum.Enum): draft = "draft"; collecting = "collecting"; ready_for_review = "ready_for_review"; report_generated = "report_generated"
class Provenance(str, enum.Enum): user = "user"; ai_suggested = "ai_suggested"; ai_confirmed = "ai_confirmed"; system = "system"
class MessageRole(str, enum.Enum): user = "user"; assistant = "assistant"; system = "system"
class MessageKind(str, enum.Enum): text = "text"; safety = "safety"; notice = "notice"
class EvidenceScanStatus(str, enum.Enum): pending = "pending"; clean = "clean"; rejected = "rejected"


class AnonymousSession(Base):
    __tablename__ = "anonymous_sessions"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    secret_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    incidents: Mapped[list["Incident"]] = relationship(back_populates="owner_session", cascade="all, delete-orphan")


class Incident(Base):
    __tablename__ = "incidents"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("anonymous_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    reference: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    status: Mapped[IncidentStatus] = mapped_column(Enum(IncidentStatus, native_enum=False), default=IncidentStatus.draft, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    next_evidence_seq: Mapped[int] = mapped_column(Integer, default=1, server_default="1", nullable=False)
    conversation_context: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    owner_session: Mapped[AnonymousSession] = relationship(back_populates="incidents")
    fields: Mapped[list["IncidentField"]] = relationship(back_populates="incident", cascade="all, delete-orphan")
    messages: Mapped[list["Message"]] = relationship(back_populates="incident", cascade="all, delete-orphan")
    classifications: Mapped[list["ClassificationAssessment"]] = relationship(back_populates="incident", cascade="all, delete-orphan")
    evidence: Mapped[list["Evidence"]] = relationship(back_populates="incident", cascade="all, delete-orphan")
    reports: Mapped[list["ReportGeneration"]] = relationship(back_populates="incident", cascade="all, delete-orphan")


class IncidentField(Base):
    __tablename__ = "incident_fields"; __table_args__ = (UniqueConstraint("incident_id", "field_key", name="uq_incident_field_key"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    incident_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False)
    field_key: Mapped[str] = mapped_column(String(64), nullable=False)
    value: Mapped[object | None] = mapped_column(JSON, nullable=True)
    provenance: Mapped[Provenance] = mapped_column(Enum(Provenance, native_enum=False), nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    incident: Mapped[Incident] = relationship(back_populates="fields")


class Message(Base):
    __tablename__ = "messages"; __table_args__ = (UniqueConstraint("incident_id", "client_message_id", name="uq_incident_client_message"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    incident_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    client_message_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    role: Mapped[MessageRole] = mapped_column(Enum(MessageRole, native_enum=False), nullable=False)
    kind: Mapped[MessageKind] = mapped_column(Enum(MessageKind, native_enum=False), default=MessageKind.text, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    turn_result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    incident: Mapped[Incident] = relationship(back_populates="messages")


class ClassificationAssessment(Base):
    __tablename__ = "classification_assessments"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    incident_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    category_code: Mapped[str] = mapped_column(String(64), nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    alternatives: Mapped[list | None] = mapped_column(JSON, nullable=True)
    model_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    confirmed_by_user: Mapped[bool] = mapped_column(default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    incident: Mapped[Incident] = relationship(back_populates="classifications")


class Evidence(Base):
    __tablename__ = "evidence"
    __table_args__ = (UniqueConstraint("incident_id", "reference_code", name="uq_evidence_incident_reference"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    incident_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    reference_code: Mapped[str | None] = mapped_column(String(16), nullable=True)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    analysis: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    storage_key: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(127), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    scan_status: Mapped[EvidenceScanStatus] = mapped_column(Enum(EvidenceScanStatus, native_enum=False), default=EvidenceScanStatus.pending, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    incident: Mapped[Incident] = relationship(back_populates="evidence")


class ReportGeneration(Base):
    __tablename__ = "report_generations"
    __table_args__ = (
        Index("ix_report_generations_incident_version", "incident_id", "generator_version"),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    incident_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    report_reference: Mapped[str | None] = mapped_column(String(32), unique=True, nullable=True)
    report_revision: Mapped[int] = mapped_column(Integer, default=1, server_default="1", nullable=False)
    lifecycle_status: Mapped[str] = mapped_column(String(32), default="draft", server_default="draft", nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    report_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)
    generator_version: Mapped[str] = mapped_column(String(64), nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    incident: Mapped[Incident] = relationship(back_populates="reports")
