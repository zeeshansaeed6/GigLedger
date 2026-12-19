"""Shared API error type and DRF exception handler matching GigLedger's contract."""

from typing import Any

from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_default_handler


class ApiError(Exception):
    """Structured error matching {"error": {"code", "message", "details"}}."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


def error_payload(
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details or {}}}


def error_response(
    code: str,
    message: str,
    status_code: int = status.HTTP_400_BAD_REQUEST,
    details: dict[str, Any] | None = None,
) -> Response:
    return Response(error_payload(code, message, details), status=status_code)


def _code_for_exception(exc: Exception, status_code: int) -> str:
    if isinstance(exc, (exceptions.NotAuthenticated, exceptions.AuthenticationFailed)):
        return "UNAUTHORIZED"
    if isinstance(exc, exceptions.PermissionDenied):
        return "FORBIDDEN"
    if isinstance(exc, exceptions.ValidationError):
        return "VALIDATION_ERROR"
    if isinstance(exc, exceptions.NotFound):
        return "NOT_FOUND"
    if isinstance(exc, exceptions.Throttled):
        return "RATE_LIMIT_EXCEEDED"
    return f"HTTP_{status_code}"


def drf_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Format ApiError and DRF exceptions into GigLedger's shared error shape."""
    if isinstance(exc, ApiError):
        return error_response(exc.code, exc.message, exc.status_code, exc.details)

    response = drf_default_handler(exc, context)
    if response is None:
        return None

    code = _code_for_exception(exc, response.status_code)
    data = response.data
    if isinstance(data, dict) and "error" in data:
        return response

    if isinstance(exc, exceptions.ValidationError):
        message = "Request validation failed"
        details: dict[str, Any] = {"errors": data}
    elif isinstance(data, dict) and "detail" in data:
        message = str(data["detail"])
        details = {}
    else:
        message = "Request failed"
        details = {}

    response.data = error_payload(code, message, details)
    return response
