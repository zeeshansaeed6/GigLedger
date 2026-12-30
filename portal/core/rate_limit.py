"""Lightweight per-IP rate limiting backed by Django's cache."""

from django.conf import settings
from django.core.cache import cache
from django.http import HttpRequest


def get_client_ip(request: HttpRequest) -> str:
    """Extract client IP, trusting X-Forwarded-For only from configured proxies.

    When TRUSTED_PROXY_COUNT is 0 (default), REMOTE_ADDR is used directly so clients
    cannot spoof X-Forwarded-For. When behind N trusted proxies, counts N entries from
    the right to pick the address appended by the outermost trusted proxy.
    """
    trusted_proxies = getattr(settings, "TRUSTED_PROXY_COUNT", 0)
    if trusted_proxies > 0:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        parts = [entry.strip() for entry in forwarded.split(",") if entry.strip()]
        if len(parts) >= trusted_proxies:
            return parts[-trusted_proxies]
    return request.META.get("REMOTE_ADDR", "unknown")


def is_rate_limited(
    request: HttpRequest,
    *,
    scope: str,
    limit: int = 30,
    window_seconds: int = 60,
) -> bool:
    """Return True if this client IP has exceeded `limit` requests in `window_seconds`."""
    ip = get_client_ip(request)
    key = f"rl:{scope}:{ip}"
    if cache.add(key, 1, timeout=window_seconds):
        return False
    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=window_seconds)
        return False
    return count > limit
