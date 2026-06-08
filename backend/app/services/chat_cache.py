"""Small dependency-free TTL cache for chat responses."""

from __future__ import annotations

import hashlib
import json
import time
from collections import OrderedDict
from threading import Lock
from typing import Any

from app.config import settings


class TTLResponseCache:
    def __init__(self, max_items: int, ttl_seconds: int):
        self.max_items = max(1, max_items)
        self.ttl_seconds = max(1, ttl_seconds)
        self._items: OrderedDict[str, tuple[float, Any]] = OrderedDict()
        self._lock = Lock()

    def get(self, key: str) -> Any | None:
        now = time.time()
        with self._lock:
            item = self._items.get(key)
            if not item:
                return None
            expires_at, value = item
            if expires_at <= now:
                self._items.pop(key, None)
                return None
            self._items.move_to_end(key)
            return value

    def set(self, key: str, value: Any) -> None:
        expires_at = time.time() + self.ttl_seconds
        with self._lock:
            self._items[key] = (expires_at, value)
            self._items.move_to_end(key)
            while len(self._items) > self.max_items:
                self._items.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._items.clear()


def build_cache_key(*, provider: str, model: str, subject: str | None, messages: list[dict[str, str]]) -> str:
    recent = messages[-8:]
    payload = {
        "provider": provider,
        "model": model,
        "subject": subject or "",
        "messages": recent,
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


chat_response_cache = TTLResponseCache(
    max_items=settings.AI_CACHE_MAX_ITEMS,
    ttl_seconds=settings.AI_CACHE_TTL_SECONDS,
)
