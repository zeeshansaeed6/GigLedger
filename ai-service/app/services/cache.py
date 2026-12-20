"""Bounded in-memory SHA-256 cache for screenshot extraction results."""

import threading
import time
from collections import OrderedDict

from app.schemas import ExtractedEarning


class ExtractionCache:
    """Thread-safe LRU + TTL cache keyed by SHA-256 digest."""

    def __init__(self, max_entries: int = 256, ttl_seconds: int = 3600) -> None:
        self._max_entries = max_entries
        self._ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self._items: OrderedDict[str, tuple[float, ExtractedEarning]] = OrderedDict()

    def get(self, key: str) -> ExtractedEarning | None:
        now = time.monotonic()
        with self._lock:
            entry = self._items.get(key)
            if entry is None:
                return None
            expires_at, value = entry
            if now >= expires_at:
                del self._items[key]
                return None
            self._items.move_to_end(key)
            return value.model_copy(deep=True)

    def set(self, key: str, value: ExtractedEarning) -> None:
        expires_at = time.monotonic() + self._ttl_seconds
        with self._lock:
            self._items[key] = (expires_at, value.model_copy(deep=True))
            self._items.move_to_end(key)
            while len(self._items) > self._max_entries:
                self._items.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._items.clear()


extraction_cache = ExtractionCache()
