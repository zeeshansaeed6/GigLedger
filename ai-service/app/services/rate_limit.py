"""In-memory per-minute rate limit and daily call cap for AI endpoints."""

import threading
import time
from collections import deque
from datetime import UTC, datetime

from app.config import settings
from app.errors import ApiError


class RateLimiter:
    """Sliding-window per-minute limiter paired with a UTC daily call cap."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._recent: deque[float] = deque()
        self._day: str = ""
        self._daily_count: int = 0

    def check_and_consume(self) -> None:
        now = time.monotonic()
        today = datetime.now(UTC).strftime("%Y-%m-%d")

        with self._lock:
            if self._day != today:
                self._day = today
                self._daily_count = 0

            cutoff = now - 60.0
            while self._recent and self._recent[0] < cutoff:
                self._recent.popleft()

            if len(self._recent) >= settings.rate_limit_per_min:
                raise ApiError(
                    code="RATE_LIMIT_EXCEEDED",
                    message="Per-minute rate limit exceeded",
                    status_code=429,
                )

            if self._daily_count >= settings.daily_call_cap:
                raise ApiError(
                    code="DAILY_QUOTA_EXCEEDED",
                    message="Daily call cap exceeded",
                    status_code=429,
                )

            self._recent.append(now)
            self._daily_count += 1

    def reset(self) -> None:
        """Reset counters (intended for unit tests)."""
        with self._lock:
            self._recent.clear()
            self._day = ""
            self._daily_count = 0


rate_limiter = RateLimiter()


def enforce_rate_limit() -> None:
    """FastAPI dependency enforcing per-minute and daily call quotas."""
    rate_limiter.check_and_consume()
