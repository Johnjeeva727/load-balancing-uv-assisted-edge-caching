"""
Lyapunov optimization-based dynamic load balancing.

Based on: "Lyapunov Optimization for Dynamic Resource Allocation"
(Neely, stochastic network optimization framework).

Drift-plus-penalty minimizes queue backlog while penalizing load imbalance:
  minimize  Σ Q_i(t) * A_i(t) + V * C(t)
where Q_i = virtual queue (arrival - service), V = tradeoff parameter.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from core.network import NetworkNode, NetworkTopology, UserEquipment


class LyapunovLoadBalancer:
    """
    Lyapunov drift-plus-penalty association for UE-to-node mapping.
    V controls throughput vs queue stability tradeoff.
    """

    def __init__(self, V: float = 10.0, max_load_ratio: float = 0.85):
        self.V = V
        self.max_load_ratio = max_load_ratio
        self._queues: Dict[str, float] = {}  # virtual queues per node

    def _init_queues(self, nodes: List[NetworkNode]) -> None:
        for n in nodes:
            if n.node_id not in self._queues:
                self._queues[n.node_id] = 0.0

    def select_node(
        self,
        ue: UserEquipment,
        topology: NetworkTopology,
        sim_time: float,
    ) -> Optional[NetworkNode]:
        nodes = topology.all_serving_nodes
        self._init_queues(nodes)
        best_node: Optional[NetworkNode] = None
        best_score = float("inf")

        for node in nodes:
            if node.current_load >= self.max_load_ratio:
                continue
            d = ue.position.horizontal_distance_to(node.position)
            if d > node.coverage_radius_m:
                continue

            Q = self._queues.get(node.node_id, 0.0)
            # Drift: prefer nodes with low queue backlog
            # Penalty: load imbalance cost
            load_cost = node.current_load ** 2
            score = Q + self.V * load_cost

            if score < best_score:
                best_score = score
                best_node = node

        if best_node:
            # Update virtual queue (arrival)
            self._queues[best_node.node_id] = (
                self._queues.get(best_node.node_id, 0.0) + 1.0 - best_node.current_load
            )
        return best_node

    def balance_orphaned_ues(
        self,
        orphaned_ue_ids: List[str],
        topology: NetworkTopology,
        sim_time: float,
    ) -> Dict[str, str]:
        assignments: Dict[str, str] = {}
        for ue_id in orphaned_ue_ids:
            ue = topology.users.get(ue_id)
            if ue is None:
                continue
            node = self.select_node(ue, topology, sim_time)
            if node and node.associate_ue(ue_id):
                ue.associated_node_id = node.node_id
                assignments[ue_id] = node.node_id
        return assignments
