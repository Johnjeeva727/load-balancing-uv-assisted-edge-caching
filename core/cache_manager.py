"""
Edge Cache Manager — LRU/LFU/Zipf-aware proactive caching at UV nodes.

Content popularity: Zipf distribution (skewness α).
Proactive caching: pre-populate UAV cache before deployment (IEEE JSAC style).
"""

from __future__ import annotations

import logging
from collections import OrderedDict
from typing import Dict, List, Optional, Set

import numpy as np

from algorithms.cache_policies import CachePolicy, create_cache_policy
from core.network import UVNode

logger = logging.getLogger(__name__)


class EdgeCacheManager:
    """
    Manages edge caches on UV nodes with configurable replacement policy.
    Tracks hit ratio across simulation.
    """

    def __init__(
        self,
        cache_size: int = 50,
        policy_name: str = "lru",
        zipf_alpha: float = 1.2,
        num_content_items: int = 1000,
        proactive: bool = True,
    ):
        self.cache_size = cache_size
        self.policy_name = policy_name
        self.zipf_alpha = zipf_alpha
        self.num_content_items = num_content_items
        self.proactive = proactive
        self._caches: Dict[str, CachePolicy] = {}
        self._popularity: np.ndarray = self._build_zipf_popularity()
        self.total_requests = 0
        self.total_hits = 0
        self.enabled = True

    def _build_zipf_popularity(self) -> np.ndarray:
        ranks = np.arange(1, self.num_content_items + 1)
        weights = 1.0 / np.power(ranks, self.zipf_alpha)
        return weights / weights.sum()

    def register_uv_node(self, uv: UVNode) -> None:
        self._caches[uv.node_id] = create_cache_policy(
            self.policy_name, min(self.cache_size, uv.cache_size)
        )

    def proactive_prefetch(self, uv_node_id: str, top_k: Optional[int] = None) -> List[int]:
        """Pre-populate cache with top Zipf-popular content before UAV deployment."""
        k = top_k or self.cache_size
        top_items = np.argsort(-self._popularity)[:k].tolist()
        cache = self._caches.get(uv_node_id)
        if cache:
            for item_id in top_items:
                cache.put(item_id)
        return top_items

    def sample_content_id(self, rng: Optional[np.random.Generator] = None) -> int:
        rng = rng or np.random.default_rng()
        return int(rng.choice(self.num_content_items, p=self._popularity))

    def request(
        self, uv_node_id: str, content_id: int, ue_id: Optional[str] = None,
    ) -> bool:
        """
        Process content request at UV edge cache.
        Returns True if cache hit.
        """
        if not self.enabled:
            self.total_requests += 1
            return False

        self.total_requests += 1
        cache = self._caches.get(uv_node_id)
        if cache is None:
            return False

        hit = cache.get(content_id) is not None
        if hit:
            self.total_hits += 1
        else:
            cache.put(content_id)
        return hit

    @property
    def hit_ratio(self) -> float:
        if self.total_requests == 0:
            return 0.0
        return self.total_hits / self.total_requests

    def cache_state(self, uv_node_id: str) -> Set[int]:
        cache = self._caches.get(uv_node_id)
        return cache.contents() if cache else set()
