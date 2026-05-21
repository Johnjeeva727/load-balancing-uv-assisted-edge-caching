"""Unit tests for cache policies and edge cache manager."""

import pytest

from algorithms.cache_policies import LRUCache, LFUCache, ZipfAwareCache, create_cache_policy
from core.cache_manager import EdgeCacheManager
from core.network import UVNode, Position, NodeType


class TestLRU:
    def test_eviction(self):
        cache = LRUCache(2)
        cache.put(1)
        cache.put(2)
        cache.get(1)
        cache.put(3)
        assert cache.get(2) is None
        assert cache.get(1) == 1


class TestEdgeCacheManager:
    def test_hit_ratio(self):
        mgr = EdgeCacheManager(cache_size=10, policy_name="lru", num_content_items=100)
        uv = UVNode(
            "uav_0", Position(0, 0, 100), capacity=10,
            coverage_radius_m=200, node_type=NodeType.UAV, cache_size=10,
        )
        mgr.register_uv_node(uv)
        mgr.proactive_prefetch("uav_0", top_k=5)
        popular = list(mgr.cache_state("uav_0"))[0]
        assert mgr.request("uav_0", popular)
        assert mgr.hit_ratio > 0

    def test_zipf_sampling(self):
        mgr = EdgeCacheManager(zipf_alpha=1.5, num_content_items=1000)
        ids = [mgr.sample_content_id() for _ in range(1000)]
        assert min(ids) >= 0
        assert max(ids) < 1000
