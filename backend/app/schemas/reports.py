from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field
from app.schemas.common import APIModel

EditableField = Literal[
    "category", "description", "occurredAt", "timeApprox", "timeline",
    "financialLoss", "platform", "actionsTaken", "evidenceReferences",
]


class GenerateReportRequest(APIModel):
    acknowledgeDisclaimer: bool


class ReportRow(APIModel):
    label: str = Field(max_length=150)
    value: str = Field(max_length=8_000)
    provenance: Literal["user", "system", "ai_suggested", "ai_confirmed"]
    field: EditableField | None = None
    suggestedField: EditableField | None = None


class ReportSection(APIModel):
    id: str = Field(max_length=64, pattern=r"^[a-z0-9_-]+$")
    title: str = Field(max_length=150)
    rows: list[ReportRow] = Field(max_length=20)


class ReviewReportRequest(APIModel):
    revision: UUID
    changes: dict[EditableField, Annotated[str, Field(max_length=4000)]] = Field(max_length=9)


class ConfirmReportRequest(APIModel):
    revision: UUID
    confirmed: Literal[True]


class RefreshReportRequest(APIModel):
    revision: UUID
    sourceVersion: int = Field(strict=True, ge=1)
    choices: dict[EditableField, Literal["keep", "latest"]] = Field(max_length=9)
