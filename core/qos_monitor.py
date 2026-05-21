"""
QoS Monitor — tracks latency, throughput, packet loss, coverage in real-time.

Metrics align with project performance targets table.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np

from core.network import NetworkTopology


@dataclass
class QoSSnapshot:
    sim_time: float
    avg_latency_ms: float
    throughput_mbps: float
    cache_hit_ratio: float
    load_variance: float
    handoff_rate: float
    coverage_ratio: float
    avg_sinr_db: float
    recovery_time_sec: Optional[float] = None


class QoSMonitor:
    """Collects and aggregates QoS metrics each simulation tick."""

    def __init__(self, sinr_threshold_db: float = 5.0):
        self.sinr_threshold_db = sinr_threshold_db
        self.history: List[QoSSnapshot] = []
        self._failure_time: Optional[float] = None
        self._recovery_time: Optional[float] = None
        self._baseline_throughput: Optional[float] = None

    def mark_failure(self, sim_time: float) -> None:
        if self._failure_time is None:
            self._failure_time = sim_time

    def mark_recovery(self, sim_time: float, coverage_ratio: float) -> None:
        if self._recovery_time is None and coverage_ratio >= 0.95:
            self._recovery_time = sim_time

    @property
    def recovery_time_sec(self) -> Optional[float]:
        if self._failure_time is None or self._recovery_time is None:
            return None
        return self._recovery_time - self._failure_time

    def record(
        self,
        sim_time: float,
        topology: NetworkTopology,
        cache_hit_ratio: float,
        load_variance: float,
        handoff_rate: float,
        backhaul_degraded: bool = False,
    ) -> QoSSnapshot:
        latencies: List[float] = []
        sinrs: List[float] = []

        for ue in topology.users.values():
            sinrs.append(ue.sinr_db)
            base_latency = 20.0
            if ue.associated_node_id and ue.associated_node_id.startswith("uav"):
                base_latency = 15.0  # edge proximity
            elif ue.associated_node_id and ue.associated_node_id.startswith("bs"):
                base_latency = 25.0
            else:
                base_latency = 200.0  # unassociated penalty
            # Queuing delay scales with serving node load
            q_delay = 0.0
            for n in topology.all_serving_nodes:
                if n.node_id == ue.associated_node_id:
                    q_delay = n.current_load * 80.0
                    break
            if backhaul_degraded:
                base_latency *= 1.5
            ue.latency_ms = base_latency + q_delay
            latencies.append(ue.latency_ms)

        avg_lat = float(np.mean(latencies)) if latencies else 0.0
        coverage = topology.coverage_ratio(self.sinr_threshold_db)
        avg_sinr = float(np.mean(sinrs)) if sinrs else 0.0

        # Simplified throughput: Shannon-like bound per associated UE
        throughput = 0.0
        for ue in topology.users.values():
            if ue.sinr_db > self.sinr_threshold_db:
                snr_linear = 10 ** (ue.sinr_db / 10)
                throughput += 1e6 * np.log2(1 + snr_linear) / 1e6  # Mbps approx

        if self._baseline_throughput is None and sim_time < 30:
            self._baseline_throughput = throughput

        snap = QoSSnapshot(
            sim_time=sim_time,
            avg_latency_ms=avg_lat,
            throughput_mbps=throughput,
            cache_hit_ratio=cache_hit_ratio,
            load_variance=load_variance,
            handoff_rate=handoff_rate,
            coverage_ratio=coverage,
            avg_sinr_db=avg_sinr,
            recovery_time_sec=self.recovery_time_sec,
        )
        self.history.append(snap)

        if self._failure_time and coverage >= 0.95:
            self.mark_recovery(sim_time, coverage)

        return snap

    def summary(self) -> Dict[str, float]:
        if not self.history:
            return {}
        lats = [s.avg_latency_ms for s in self.history]
        hits = [s.cache_hit_ratio for s in self.history]
        covs = [s.coverage_ratio for s in self.history]
        tputs = [s.throughput_mbps for s in self.history]
        baseline = self._baseline_throughput or tputs[0] if tputs else 1.0
        return {
            "avg_latency_ms": float(np.mean(lats)),
            "p95_latency_ms": float(np.percentile(lats, 95)),
            "avg_cache_hit_ratio": float(np.mean(hits)),
            "avg_coverage_ratio": float(np.mean(covs)),
            "avg_throughput_mbps": float(np.mean(tputs)),
            "throughput_ratio_vs_baseline": float(np.mean(tputs)) / max(baseline, 1e-6),
            "recovery_time_sec": self.recovery_time_sec or -1.0,
        }
