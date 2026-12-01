from datetime import date, datetime
from typing import Annotated, Literal
from pydantic import AfterValidator, Field, model_validator
from app.core.privacy import reject_sensitive_text
from app.schemas.common import APIModel

SafeText = Annotated[str, Field(min_length=1, max_length=4_000), AfterValidator(reject_sensitive_text)]
CategoryCode = Literal["phishing", "financial_fraud", "upi_fraud", "social_media_hacking", "email_hacking", "identity_theft", "cyberstalking", "online_harassment", "fake_website", "other"]
IncidentFieldKey = Literal["category", "description", "occurredAt", "timeApprox", "platform", "suspects", "financialLoss", "actionsTaken"]

class CreateIncidentRequest(APIModel): source: Literal["web"] = "web"
class CategoryRef(APIModel): code: CategoryCode; label: str = Field(min_length=2, max_length=100)
class SuspectIdentifier(APIModel): type: Literal["url", "email", "phone", "account", "other"]; value: SafeText
class FinancialLoss(APIModel): amount: float = Field(ge=0, le=100_000_000); currency: Literal["INR"] = "INR"; method: str | None = Field(default=None, max_length=100)

class IncidentEditRequest(APIModel):
    description: SafeText | None = None
    occurredAt: date | None = None
    timeApprox: str | None = Field(default=None, max_length=100)
    platform: SafeText | None = None
    suspects: list[SuspectIdentifier] | None = Field(default=None, max_length=20)
    financialLoss: FinancialLoss | None = None
    actionsTaken: list[SafeText] | None = Field(default=None, max_length=20)
    category: CategoryRef | None = None
    @model_validator(mode="after")
    def has_update(self) -> "IncidentEditRequest":
        if not self.model_fields_set: raise ValueError("At least one editable incident field is required.")
        return self

class IncidentField(APIModel): value: object | None = None; provenance: Literal["user", "ai_suggested", "ai_confirmed", "system"]; confidence: float | None = Field(default=None, ge=0, le=1); updatedAt: datetime
class EvidenceItem(APIModel): id: str; fileName: str; mimeType: str; sizeBytes: int = Field(ge=0); uploadedAt: datetime; scanStatus: Literal["pending", "clean", "rejected"]; previewUrl: str | None = None
