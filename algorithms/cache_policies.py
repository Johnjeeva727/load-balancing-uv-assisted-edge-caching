"""
Cache replacement policies: LRU, LFU, Zipf-aware proactive.

Zipf-aware: prioritizes retaining high-popularity items (proactive caching,
IEEE JSAC "Proactive Caching in 5G Small Cell Networks" style).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import OrderedDict
from typing import Dict, Optional, Set


class CachePolicy(ABC):
    def __init__(self, capacity: int):
        self.capacity = capacity

    @abstractmethod
    def get(self, content_id: int) -> Optional[int]:
        pass

    @abstractmethod
    def put(self, content_id: int) -> None:
        pass

    @abstractmethod
    def contents(self) -> Set[int]:
        pass


class LRUCache(CachePolicy):
    """Least Recently Used replacement."""

    def __init__(self, capacity: int):
        super().__init__(capacity)
        self._store: OrderedDict[int, bool] = OrderedDict()

    def get(self, content_id: int) -> Optional[int]:
        if content_id not in self._store:
            return None
        self._store.move_to_end(content_id)
        return content_id

    def put(self, content_id: int) -> None:
        if content_id in self._store:
            self._store.move_to_end(content_id)
        else:
            if len(self._store) >= self.capacity:
                self._store.popitem(last=False)
            self._store[content_id] = True

    def contents(self) -> Set[int]:
        return set(self._store.keys())


class LFUCache(CachePolicy):
    """Least Frequently Used replacement."""

    def __init__(self, capacity: int):
        super().__init__(capacity)
        self._freq: Dict[int, int] = {}
        self._items: Dict[int, int] = {}  # content_id -> freq at insert

    def get(self, content_id: int) -> Optional[int]:
        if content_id not in self._freq:
            return None
        self._freq[content_id] += 1
        return content_id

    def put(self, content_id: int) -> None:
        if content_id in self._freq:
            self._freq[content_id] += 1
            return
        if len(self._freq) >= self.capacity:
            evict = min(self._freq, key=self._freq.get)
            del self._freq[evict]
        self._freq[content_id] = 1

    def contents(self) -> Set[int]:
        return set(self._freq.keys())


class ZipfAwareCache(CachePolicy):
    """
    Retains items with highest implicit rank priority.
    On eviction, drops lowest-priority (highest rank number) item.
    """

    def __init__(self, capacity: int, zipf_alpha: float = 1.2):
        super().__init__(capacity)
        self.zipf_alpha = zipf_alpha
        self._items: Dict[int, float] = {}  # content_id -> priority score

    def _priority(self, content_id: int) -> float:
        return 1.0 / ((content_id + 1) ** self.zipf_alpha)

    def get(self, content_id: int) -> Optional[int]:
        if content_id not in self._items:
            return None
        self._items[content_id] = self._priority(content_id) * 1.1
        return content_id

    def put(self, content_id: int) -> None:
        if content_id in self._items:
            self._items[content_id] = self._priority(content_id) * 1.1
            return
        if len(self._items) >= self.capacity:
            evict = min(self._items, key=self._items.get)
            del self._items[evict]
        self._items[content_id] = self._priority(content_id)

    def contents(self) -> Set[int]:
        return set(self._items.keys())


def create_cache_policy(name: str, capacity: int, **kwargs) -> CachePolicy:
    policies = {
        "lru": LRUCache,
        "lfu": LFUCache,
        "zipf": lambda c: ZipfAwareCache(c, kwargs.get("zipf_alpha", 1.2)),
    }
    factory = policies.get(name.lower(), LRUCache)
    if name.lower() == "zipf":
        return factory(capacity)
    return factory(capacity)
