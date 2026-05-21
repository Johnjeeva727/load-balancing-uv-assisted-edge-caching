"""
DRL-based load balancer stub — interface for DQN/PPO integration.

Use Stable-Baselines3 or PyTorch for full implementation.
State: per-node load, UE positions, SINR matrix (flattened).
Action: UE-to-node assignment index.
Reward: -latency - load_variance + coverage_bonus
"""

from __future__ import annotations

from typing import Dict, List, Optional

from core.load_balancer import WeightedRoundRobinBalancer
from core.network import NetworkTopology, UserEquipment


class DRLLoadBalancer:
    """
    Placeholder wrapping WRR until RL model is trained.
    Replace `select_node` with policy inference from trained agent.
    """

    def __init__(self, model_path: Optional[str] = None):
        self.model_path = model_path
        self._fallback = WeightedRoundRobinBalancer()
        self._trained = False

    def select_node(
        self,
        ue: UserEquipment,
        topology: NetworkTopology,
        sim_time: float,
    ):
        # TODO: load SB3/PPO model and run inference
        return self._fallback.select_node(ue, topology, sim_time)

    def balance_orphaned_ues(
        self,
        orphaned_ue_ids: List[str],
        topology: NetworkTopology,
        sim_time: float,
    ) -> Dict[str, str]:
        return self._fallback.balance_orphaned_ues(orphaned_ue_ids, topology, sim_time)
