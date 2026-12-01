from pydantic import Field
from app.schemas.common import APIModel
class GenerateReportRequest(APIModel): acknowledgeDisclaimer: bool
class ReportRow(APIModel): label: str = Field(max_length=150); value: str = Field(max_length=8_000); provenance: str
class ReportSection(APIModel): id: str = Field(max_length=64, pattern=r"^[a-z0-9_-]+$"); title: str = Field(max_length=150); rows: list[ReportRow] = Field(max_length=20)
