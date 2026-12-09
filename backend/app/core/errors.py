from collections.abc import Sequence
from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


def error_response(status_code: int, code: str, message: str, details: Sequence[dict[str, str]] | None = None) -> JSONResponse:
    body: dict[str, Any] = {"error": {"code": code, "message": message}}
    if details:
        body["error"]["details"] = list(details)
    return JSONResponse(status_code=status_code, content=body)


def _details(errors: Sequence[dict[str, Any]]) -> list[dict[str, str]]:
    return [{"field": "request", "message": "Invalid or missing value."} for item in errors[:20]]


async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    return error_response(422, "request_validation", "Request validation failed.", _details(exc.errors()))


async def http_exception_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    if '/evidence' in _.url.path:
        explanations = {408:'Document analysis timed out. Try a smaller redacted copy.',
            415:'Unsupported, damaged, oversized in dimensions, or unreadable document. Use PNG, JPEG, PDF or UTF-8 TXT.',
            422:'Check the field format or provide an unlocked copy of the document.',
            503:'Local document processing is unavailable.',
            409:'The evidence changed. Reload the current fields before reviewing.',
            429:'The attachment or processing limit was reached. Try again later.'}
        if exc.status_code in explanations:
            return error_response(exc.status_code,'evidence_error',explanations[exc.status_code])
    if exc.status_code == 404:
        return error_response(404, "not_found", "The requested resource was not found.")
    if exc.status_code == 405:
        return error_response(405, "method_not_allowed", "The request method is not allowed.")
    return error_response(exc.status_code, "request_failed", "The request could not be completed.")


async def unhandled_exception_handler(_: Request, __: Exception) -> JSONResponse:
    return error_response(500, "internal_error", "An unexpected error occurred.")
