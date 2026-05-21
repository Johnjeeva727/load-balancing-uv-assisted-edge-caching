"""
Load Balancer — Weighted Round Robin with dynamic weight adjustment.

Primary algorithm: WRR with weights inversely proportional to current load,
plus handoff cooldown to prevent ping-pong (per spec constraints).

Alternative: Lyapunov optimization in algorithms/lyapunov.py
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional, Tuple

from core.network import NetworkNode, NetworkTopology, UserEquipment

logger = logging.getLogger(__name__)


class WeightedRoundRobinBalancer:
    """
    Distributes UE associations across BSs + UV nodes using dynamic weights.

    Weight w_i = (1 - load_i) * capacity_i for active nodes.
    Respects max_load_ratio and delegates handoff decisions to HandoffManager.
    """

    def __init__(
        self,
        max_load_ratio: float = 0.85,
        handoff_cooldown_sec: float = 30.0,
    ):
        self.max_load_ratio = max_load_ratio
        self.handoff_cooldown_sec = handoff_cooldown_sec
        self._rr_index: int = 0
        self._assignment_count: Dict[str, int] = {}

    def compute_weights(self, nodes: List[NetworkNode]) -> Dict[str, float]:
        weights: Dict[str, float] = {}
        for node in nodes:
            if not node.is_serving:
                continue
            spare = max(0.0, self.max_load_ratio - node.current_load)
            weights[node.node_id] = spare * node.capacity + 0.01
        return weights

    def select_node(
        self,
        ue: UserEquipment,
        topology: NetworkTopology,
        sim_time: float,
    ) -> Optional[NetworkNode]:
        """Pick best node for UE: SINR-feasible, under capacity, highest weight."""
        candidates: List[Tuple[NetworkNode, float]] = []
        weights = self.compute_weights(topology.all_serving_nodes)

        for node in topology.all_serving_nodes:
            if node.current_load >= self.max_load_ratio:
                continue
            d = ue.position.horizontal_distance_to(node.position)
            if d > node.coverage_radius_m:
                continue
            from core.network import compute_sinr_db
            sinr = compute_sinr_db(
                ue.position, node.position, node.node_type,
                node.tx_power_dbm, frequency_ghz=topology.frequency_ghz,
            )
            if sinr < 5.0:
                continue
            w = weights.get(node.node_id, 0.01)
            candidates.append((node, w * (1.0 + sinr / 30.0)))

        if not candidates:
            return None

        # Weighted selection with round-robin tie-break
        total_w = sum(c[1] for c in candidates)
        if total_w <= 0:
            return candidates[0][0]

        self._rr_index = (self._rr_index + 1) % max(len(candidates), 1)
        candidates.sort(key=lambda x: x[1], reverse=True)
        # Prefer top-weighted; rotate among top-3 for fairness
        top_k = min(3, len(candidates))
        idx = self._rr_index % top_k
        return candidates[idx][0]

    def balance_orphaned_ues(
        self,
        orphaned_ue_ids: List[str],
        topology: NetworkTopology,
        sim_time: float,
    ) -> Dict[str, str]:
        """Re-associate UEs after BS failure."""
        assignments: Dict[str, str] = {}
        for ue_id in orphaned_ue_ids:
            ue = topology.users.get(ue_id)
            if ue is None:
                continue
            node = self.select_node(ue, topology, sim_time)
            if node and node.associate_ue(ue_id):
                ue.associated_node_id = node.node_id
                assignments[ue_id] = node.node_id
                self._assignment_count[node.node_id] = (
                    self._assignment_count.get(node.node_id, 0) + 1
                )
        return assignments

    def rebalance(self, topology: NetworkTopology, sim_time: float) -> int:
        """Move overloaded UEs to underloaded nodes. Returns handoff count."""
        handoffs = 0
        serving = topology.all_serving_nodes
        overloaded = [n for n in serving if n.current_load >= self.max_load_ratio]
        underloaded = [n for n in serving if n.current_load < self.max_load_ratio * 0.6]

        for src in overloaded:
            if not underloaded:
                break
            ues_to_move = src.associated_ues[: max(1, len(src.associated_ues) // 4)]
            for ue_id in ues_to_move:
                ue = topology.users.get(ue_id)
                if ue is None:
                    continue
                if sim_time - ue.last_handoff_time < self.handoff_cooldown_sec:
                    continue
                dst = self.select_node(ue, topology, sim_time)
                if dst and dst.node_id != src.node_id and dst.node_id != ue.associated_node_id:
                    src.disassociate_ue(ue_id)
                    if dst.associate_ue(ue_id):
                        ue.associated_node_id = dst.node_id
                        ue.handoff_count += 1
                        ue.last_handoff_time = sim_time
                        handoffs += 1
        return handoffs

    def load_variance(self, topology: NetworkTopology) -> float:
        loads = [n.current_load for n in topology.all_serving_nodes]
        if len(loads) < 2:
            return 0.0
        mean = sum(loads) / len(loads)
        return sum((l - mean) ** 2 for l in loads) / len(loads)
