"""Lightweight per-IP rate limiting backed by Django's cache."""

from django.core.cache import cache
from django.http import HttpRequest


def get_client_ip(request: HttpRequest) -> str:
    """Extract client IP, preferring the first X-Forwarded-For entry behind a proxy."""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        first_ip = forwarded.split(",")[0].strip()
        if first_ip:
            return first_ip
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
