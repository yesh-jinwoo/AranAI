from datetime import datetime
from typing import Literal
from pydantic import Field
from app.schemas.common import APIModel
from app.schemas.incidents import IncidentFieldKey, SafeText

class SendMessageRequest(APIModel): clientMessageId: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$"); content: SafeText; pendingField: IncidentFieldKey | None = None
class ConfirmCategoryRequest(APIModel): category: str = Field(min_length=2, max_length=64, pattern=r"^[a-z_]+$"); confirmedByUser: Literal[True]
class ChatMessage(APIModel): id: str; role: Literal["user", "assistant", "system"]; kind: Literal["text", "safety", "notice"]; content: str = Field(max_length=4_000); createdAt: datetime
