"""Typed Pydantic v2 schemas for Phase 6.6 PDF Report Export."""

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class PdfRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PdfDocumentResult(PdfRecord):
    content: bytes
    filename: str = Field(min_length=5, max_length=120)
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    page_count: int = Field(ge=1)
    size_bytes: int = Field(ge=1)
    generated_at: datetime


class PdfMetadataSummary(PdfRecord):
    filename: str = Field(min_length=5, max_length=120)
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    pageCount: int = Field(ge=1)
    sizeBytes: int = Field(ge=1)
    generatedAt: datetime
