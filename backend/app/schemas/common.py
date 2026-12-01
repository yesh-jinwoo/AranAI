from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class APIModel(BaseModel): model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
class FieldErrorDetail(APIModel): field: str = Field(max_length=200); message: str = Field(max_length=500)
class APIError(APIModel): code: str; message: str; details: list[FieldErrorDetail] | None = None
class ErrorResponse(APIModel): error: APIError
class HealthResponse(APIModel): status: Literal["ok", "degraded"]; database: Literal["available", "unavailable"]; version: str
