from datetime import datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field

FieldName = Literal[
    "amount",
    "date",
    "time",
    "method",
    "status",
    "reference",
    "platform",
    "indicator",
    "domain",
]
Method = Literal["text", "pdf-text", "ocr"]


class Reading(BaseModel):
    key: FieldName
    page: int = Field(ge=1, le=6)
    method: Method
    confidence: float | None = None
    value: str | None = None
    confirmed: bool = False


class Attachment(BaseModel):
    id: UUID
    referenceCode: str | None = None
    fileName: str
    mimeType: str
    sizeBytes: int
    uploadedAt: datetime
    scanStatus: Literal["pending", "clean", "rejected"]
    fields: list[Reading]
    methods: list[Method]
    redacted: bool
    readable: bool
    revision: int
    confirmationRequired: bool = True
    scanPerformed: bool = False
    sha256: str | None


class UploadResult(BaseModel):
    evidence: Attachment


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    index: int = Field(ge=0, lt=40)
    value: str | None = Field(max_length=64)
    revision: int = Field(ge=0)
