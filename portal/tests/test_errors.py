from rest_framework import exceptions, status

from core.errors import ApiError, drf_exception_handler, error_payload, error_response


def test_error_payload_shape():
    assert error_payload("OTP_EXPIRED", "Expired") == {
        "error": {"code": "OTP_EXPIRED", "message": "Expired", "details": {}}
    }


def test_error_response_status_and_body():
    resp = error_response("INVALID_RANGE", "Range too long", status.HTTP_422_UNPROCESSABLE_ENTITY)
    assert resp.status_code == 422
    assert resp.data == {
        "error": {"code": "INVALID_RANGE", "message": "Range too long", "details": {}}
    }


def test_handler_api_error():
    exc = ApiError("NO_EARNINGS", "No confirmed earnings", 422, {"from": "2026-12-01"})
    resp = drf_exception_handler(exc, {})
    assert resp is not None
    assert resp.status_code == 422
    assert resp.data == {
        "error": {
            "code": "NO_EARNINGS",
            "message": "No confirmed earnings",
            "details": {"from": "2026-12-01"},
        }
    }


def test_handler_drf_validation_error():
    resp = drf_exception_handler(exceptions.ValidationError({"from": ["Required"]}), {})
    assert resp is not None
    assert resp.status_code == 400
    assert resp.data["error"]["code"] == "VALIDATION_ERROR"
    assert resp.data["error"]["details"] == {"errors": {"from": ["Required"]}}


def test_handler_drf_standard_exceptions():
    cases = [
        (exceptions.NotAuthenticated(), 401, "UNAUTHORIZED"),
        (exceptions.PermissionDenied("Nope"), 403, "FORBIDDEN"),
        (exceptions.NotFound("Missing"), 404, "NOT_FOUND"),
        (exceptions.Throttled(wait=30), 429, "RATE_LIMIT_EXCEEDED"),
    ]
    for exc, expected_status, expected_code in cases:
        resp = drf_exception_handler(exc, {})
        assert resp is not None
        assert resp.status_code == expected_status
        assert resp.data["error"]["code"] == expected_code
        assert set(resp.data["error"].keys()) == {"code", "message", "details"}


def test_handler_unhandled_exception_returns_none():
    assert drf_exception_handler(RuntimeError("boom"), {}) is None
