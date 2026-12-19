"""Database helpers, including a single retry for Neon serverless cold starts."""

import time
from collections.abc import Callable

from django.db import InterfaceError, OperationalError, close_old_connections, connection


def run_with_db_retry[T](
    operation: Callable[[], T],
    *,
    retries: int = 1,
    delay_seconds: float = 0.5,
) -> T:
    """Run a DB operation, retrying transient connection failures (e.g. Neon wake-up)."""
    attempt = 0
    while True:
        try:
            return operation()
        except (OperationalError, InterfaceError):
            if attempt >= retries:
                raise
            attempt += 1
            connection.close_if_unusable_or_obsolete()
            close_old_connections()
            if delay_seconds > 0:
                time.sleep(delay_seconds)
