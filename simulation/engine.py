"""
Main SimPy discrete-event simulation loop.

Orchestrates failure detection, UV deployment, load balancing,
caching, handoffs, and QoS monitoring.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import numpy as np
import simpy

from core.cache_manager import EdgeCacheManager
from core.failure_detection import FailureDetectionModule
from core.handoff_manager import HandoffManager
from core.load_balancer import WeightedRoundRobinBalancer
from core.network import NodeStatus
from core.qos_monitor import QoSMonitor
from core.uav_controller import UVDeploymentController
from simulation.events import BSFailureEvent
from simulation.scenario import ScenarioBuilder

logger = logging.getLogger(__name__)


class SimulationEngine:
    """SimPy-based disaster-resilience network simulator."""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        sim_cfg = config.get("simulation", {})
        self.duration = sim_cfg.get("duration_sec", 300)
        self.tick = sim_cfg.get("tick_sec", 1.0)
        seed = sim_cfg.get("seed", 42)
        self.rng = np.random.default_rng(seed)

        self.builder = ScenarioBuilder(config, seed=seed)
        self.topology = self.builder.build_topology()
        self.failure_schedule = self.builder.failure_events()

        lb_cfg = config.get("load_balancer", {})
        self.load_balancer = WeightedRoundRobinBalancer(
            max_load_ratio=lb_cfg.get("max_load_ratio", 0.85),
            handoff_cooldown_sec=lb_cfg.get("handoff_cooldown_sec", 30),
        )

        cache_cfg = config.get("caching", {})
        self.cache_manager = EdgeCacheManager(
            cache_size=cache_cfg.get("cache_size_per_uv", 50),
            policy_name=cache_cfg.get("policy", "lru"),
            zipf_alpha=cache_cfg.get("zipf_alpha", 1.2),
            num_content_items=cache_cfg.get("num_content_items", 1000),
            proactive=cache_cfg.get("proactive", True),
        )

        uav_cfg = config.get("uav", {})
        self.uv_controller = UVDeploymentController(
            deployment_threshold_load=uav_cfg.get("deployment_threshold_load", 0.75),
            max_speed_horizontal_mps=uav_cfg.get("max_speed_horizontal_mps", 15),
            uav_altitude_m=config.get("network", {}).get("uav_altitude_m", 100),
        )

        fail_cfg = config.get("failures", {})
        self.failure_detector = FailureDetectionModule(
            heartbeat_timeout_sec=fail_cfg.get("heartbeat_timeout_sec", 5),
            detection_interval_sec=fail_cfg.get("detection_interval_sec", 2),
        )

        qos_cfg = config.get("qos", {})
        self.handoff_manager = HandoffManager(
            handoff_cooldown_sec=lb_cfg.get("handoff_cooldown_sec", 30),
            min_sinr_db=qos_cfg.get("sinr_threshold_db", 5.0),
        )
        self.qos_monitor = QoSMonitor(sinr_threshold_db=qos_cfg.get("sinr_threshold_db", 5.0))

        self.env = simpy.Environment()
        self.sim_time = 0.0
        self._failure_event_idx = 0
        self._results: Dict[str, Any] = {}

        self._setup()

    def _setup(self) -> None:
        for bs in self.topology.base_stations.values():
            self.failure_detector.register_base_station(bs)
            self.failure_detector.heartbeat(bs.node_id, 0.0, timestamp=0.0)

        for uv in self.topology.uv_nodes.values():
            if uv.status == NodeStatus.IDLE:
                self.uv_controller.register_idle_uv(uv.node_id)
            self.cache_manager.register_uv_node(uv)

        self.failure_detector.register_callback(self._on_failure)

        # Initial associations
        for ue in self.topology.users.values():
            node = self.load_balancer.select_node(ue, self.topology, 0.0)
            if node:
                node.associate_ue(ue.ue_id)
                ue.associated_node_id = node.node_id
            self.topology.best_sinr_node(ue)

    def _on_failure(self, event) -> None:
        bs = self.topology.base_stations.get(event.node_id)
        if bs is None:
            return
        orphaned = list(bs.associated_ues)
        bs.fail()
        self.qos_monitor.mark_failure(event.detected_at)

        orphaned_ues = [
            self.topology.users[uid] for uid in orphaned if uid in self.topology.users
        ]
        orders = self.uv_controller.on_failure(
            event, orphaned_ues, self.topology.uv_nodes, event.detected_at,
        )
        for order in orders:
            uv = self.topology.uv_nodes.get(order.uv_id)
            if uv and self.cache_manager.proactive:
                self.cache_manager.proactive_prefetch(uv.node_id)

        self.load_balancer.balance_orphaned_ues(orphaned, self.topology, event.detected_at)

    def _process_failures(self, t: float) -> None:
        while (
            self._failure_event_idx < len(self.failure_schedule)
            and self.failure_schedule[self._failure_event_idx].time_sec <= t
        ):
            ev = self.failure_schedule[self._failure_event_idx]
            self.failure_detector.report_explicit_failure(
                ev.node_id, timestamp=ev.time_sec,
            )
            self._failure_event_idx += 1

    def _tick_users(self, t: float, dt: float) -> None:
        users_cfg = self.config.get("users", {})
        max_speed = users_cfg.get("max_speed_mps", 1.0)
        if max_speed > 0:
            for ue in self.topology.users.values():
                ue.move(dt, self.topology.area_size_m)

        # Content requests from associated UEs at UV nodes
        request_rate = 0.05  # per UE per tick
        for ue in self.topology.users.values():
            if self.rng.random() > request_rate:
                continue
            nid = ue.associated_node_id
            if nid and (nid.startswith("uav") or nid.startswith("ugv")):
                cid = self.cache_manager.sample_content_id(self.rng)
                ue.content_requests += 1
                hit = self.cache_manager.request(nid, cid, ue.ue_id)
                if hit:
                    ue.cache_hits += 1

    def _tick_uv_mobility(self, dt: float) -> None:
        for uv in self.topology.uv_nodes.values():
            if uv.status == NodeStatus.DEPLOYING:
                self.uv_controller.update_mobility(uv, dt)

    def _tick_handoffs(self, t: float) -> None:
        for ue in self.topology.users.values():
            self.topology.best_sinr_node(ue)
            target = self.handoff_manager.should_handoff(ue, self.topology, t)
            if target:
                self.handoff_manager.execute_handoff(ue, target, self.topology, t)

    def _tick_heartbeats(self, t: float) -> None:
        for bs in self.topology.base_stations.values():
            if bs.status != NodeStatus.FAILED:
                self.failure_detector.heartbeat(bs.node_id, bs.current_load, timestamp=t)

    def run_process(self):
        """SimPy process — main simulation loop."""
        t = 0.0
        while t < self.duration:
            self.sim_time = t
            self._process_failures(t)
            self._tick_heartbeats(t)
            self._tick_users(t, self.tick)
            self._tick_uv_mobility(self.tick)

            if int(t) % 10 == 0:
                self.load_balancer.rebalance(self.topology, t)

            self._tick_handoffs(t)

            hr = self.handoff_manager.handoff_rate_per_ue_per_min(
                len(self.topology.users), max(t, 1),
            )
            snap = self.qos_monitor.record(
                t, self.topology,
                self.cache_manager.hit_ratio,
                self.load_balancer.load_variance(self.topology),
                hr,
            )

            yield self.env.timeout(self.tick)
            t += self.tick

    def run(self) -> Dict[str, Any]:
        self.env.process(self.run_process())
        self.env.run(until=self.duration)
        summary = self.qos_monitor.summary()
        summary["cache_hit_ratio"] = self.cache_manager.hit_ratio
        summary["total_handoffs"] = self.handoff_manager.total_handoffs
        summary["handoff_rate_per_ue_min"] = self.handoff_manager.handoff_rate_per_ue_per_min(
            len(self.topology.users), self.duration,
        )
        summary["load_variance"] = self.load_balancer.load_variance(self.topology)
        summary["uv_deployed"] = self.uv_controller.deployed_count
        summary["scenario"] = self.config.get("scenario", {}).get("name", "unknown")
        self._results = summary
        return summary
