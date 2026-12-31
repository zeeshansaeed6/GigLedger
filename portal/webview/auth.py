"""Short-lived RS256 JWT exchange and session enforcement for app WebView routes."""

import uuid
from collections.abc import Callable
from functools import wraps

import jwt
from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views.csrf import csrf_failure as default_csrf_failure

ALLOWED_NEXT = frozenset({"/m/statements", "/m/insights"})
SESSION_UID_KEY = "uid"
SESSION_TTL_SECONDS = 3600
WEBVIEW_CSP = (
    "default-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "script-src 'self' https://unpkg.com; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)


class WebViewTokenError(Exception):
    """Raised when a WebView entry token is missing, invalid, expired, or mis-scoped."""


def apply_webview_headers(response: HttpResponse) -> HttpResponse:
    """Attach safe WebView security headers (keeps same-origin for Django CSRF POSTs)."""
    response["X-Frame-Options"] = "DENY"
    response["Content-Security-Policy"] = WEBVIEW_CSP
    response["Referrer-Policy"] = "same-origin"
    response["Cache-Control"] = "no-store"
    return response


def render_forbidden(
    request: HttpRequest,
    message: str = "Link expired. Open it again from the app.",
) -> HttpResponse:
    """Render expired-link notice (HTTP 200 partial for HTMX 2 so it swaps cleanly)."""
    if request.headers.get("HX-Request") == "true":
        response = render(request, "m/_forbidden_partial.html", {"message": message}, status=200)
        return apply_webview_headers(response)
    response = render(request, "m/forbidden.html", {"message": message}, status=403)
    return apply_webview_headers(response)


def csrf_failure(request: HttpRequest, reason: str = "") -> HttpResponse:
    """Show the friendly expired-link message when a WebView session/CSRF cookie expires."""
    if request.path.startswith("/m/"):
        return render_forbidden(request)
    return default_csrf_failure(request, reason=reason)


def verify_webview_token(token: str) -> uuid.UUID:
    """Verify an RS256 portal WebView token issued by core-api and return its UUID subject."""
    if not token:
        raise WebViewTokenError("Missing token.")
    public_key = settings.JWT_PUBLIC_KEY
    if not public_key or not public_key.strip():
        raise WebViewTokenError("WebView public key is not configured.")
    try:
        claims = jwt.decode(
            token,
            public_key,
            algorithms=["RS256"],
            audience="portal",
            options={"require": ["exp", "sub", "aud"]},
        )
    except jwt.PyJWTError as exc:
        raise WebViewTokenError("Link expired. Open it again from the app.") from exc

    sub = claims.get("sub")
    if not isinstance(sub, str):
        raise WebViewTokenError("Invalid token subject.")
    try:
        return uuid.UUID(sub)
    except ValueError as exc:
        raise WebViewTokenError("Invalid token subject.") from exc


def establish_session(request: HttpRequest, user_id: uuid.UUID) -> None:
    """Create a fresh session bound strictly to the authenticated worker ID."""
    request.session.cycle_key()
    request.session[SESSION_UID_KEY] = str(user_id)
    request.session.set_expiry(SESSION_TTL_SECONDS)


def get_session_user_id(request: HttpRequest) -> uuid.UUID | None:
    """Read worker ID exclusively from the session (never from URL parameters)."""
    raw = request.session.get(SESSION_UID_KEY)
    if not isinstance(raw, str):
        return None
    try:
        return uuid.UUID(raw)
    except ValueError:
        return None


def safe_next_path(candidate: str | None) -> str:
    """Allow-list internal WebView redirect targets to prevent open redirects."""
    if candidate in ALLOWED_NEXT:
        return candidate
    return "/m/statements"


def enter(request: HttpRequest) -> HttpResponse:
    """GET /m/enter?t=<jwt>&next=/m/insights — exchange token for a session cookie."""
    token = request.GET.get("t", "")
    try:
        user_id = verify_webview_token(token)
    except WebViewTokenError:
        return render_forbidden(request)

    establish_session(request, user_id)
    response = redirect(safe_next_path(request.GET.get("next")))
    return apply_webview_headers(response)


def require_webview_session(
    view_func: Callable[..., HttpResponse],
) -> Callable[..., HttpResponse]:
    """Require a valid WebView session, also supporting direct /m/<page>?t=<jwt> links."""

    @wraps(view_func)
    def _wrapped(request: HttpRequest, *args, **kwargs) -> HttpResponse:
        if request.method == "GET" and "t" in request.GET:
            try:
                user_id = verify_webview_token(request.GET.get("t", ""))
            except WebViewTokenError:
                return render_forbidden(request)
            establish_session(request, user_id)
            # Strip the short-lived JWT from the browser URL bar after exchange.
            response = redirect(safe_next_path(request.path))
            return apply_webview_headers(response)

        user_id = get_session_user_id(request)
        if user_id is None:
            return render_forbidden(request)

        request.webview_uid = user_id  # type: ignore[attr-defined]
        response = view_func(request, *args, **kwargs)
        return apply_webview_headers(response)

    return _wrapped
