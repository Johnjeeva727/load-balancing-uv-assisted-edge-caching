"""
Handoff Manager — seamless UE migration between BS/UV nodes.

Minimizes ping-pong via cooldown + hysteresis on SINR improvement threshold.
"""

from __future__ import annotations

import logging
from typing import Dict, Optional

from core.network import NetworkTopology, UserEquipment, compute_sinr_db

logger = logging.getLogger(__name__)


class HandoffManager:
    """
    Decides when a UE should hand off to a better serving node.
    Target: handoff rate < 0.1 per UE/min (enforced via cooldown + hysteresis).
    """

    def __init__(
        self,
        sinr_hysteresis_db: float = 3.0,
        handoff_cooldown_sec: float = 30.0,
        min_sinr_db: float = 5.0,
    ):
        self.sinr_hysteresis_db = sinr_hysteresis_db
        self.handoff_cooldown_sec = handoff_cooldown_sec
        self.min_sinr_db = min_sinr_db
        self.total_handoffs = 0

    def should_handoff(
        self,
        ue: UserEquipment,
        topology: NetworkTopology,
        sim_time: float,
    ) -> Optional[str]:
        """
        Returns target node_id if handoff recommended, else None.
        """
        if sim_time - ue.last_handoff_time < self.handoff_cooldown_sec:
            return None

        current_id = ue.associated_node_id
        if current_id is None:
            best = topology.best_sinr_node(ue)
            return best.node_id if best else None

        # Find current node SINR
        current_sinr = ue.sinr_db
        best_node = topology.best_sinr_node(ue)
        if best_node is None:
            return None

        if best_node.node_id == current_id:
            return None

        # Require significant SINR improvement (hysteresis)
        best_sinr = compute_sinr_db(
            ue.position, best_node.position, best_node.node_type,
            best_node.tx_power_dbm, frequency_ghz=topology.frequency_ghz,
        )
        if best_sinr < self.min_sinr_db:
            return None
        if best_sinr < current_sinr + self.sinr_hysteresis_db:
            return None
        if best_node.available_capacity <= 0:
            return None

        return best_node.node_id

    def execute_handoff(
        self,
        ue: UserEquipment,
        target_node_id: str,
        topology: NetworkTopology,
        sim_time: float,
    ) -> bool:
        """Perform handoff if valid."""
        target = None
        for n in topology.all_serving_nodes:
            if n.node_id == target_node_id:
                target = n
                break
        if target is None:
            return False

        if ue.associated_node_id:
            for n in topology.all_serving_nodes:
                if n.node_id == ue.associated_node_id:
                    n.disassociate_ue(ue.ue_id)
                    break

        if not target.associate_ue(ue.ue_id):
            return False

        ue.associated_node_id = target_node_id
        ue.handoff_count += 1
        ue.last_handoff_time = sim_time
        self.total_handoffs += 1
        return True

    def handoff_rate_per_ue_per_min(
        self, num_ues: int, sim_duration_sec: float,
    ) -> float:
        if num_ues == 0 or sim_duration_sec <= 0:
            return 0.0
        minutes = sim_duration_sec / 60.0
        return self.total_handoffs / (num_ues * minutes)
