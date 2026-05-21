"""
UV Deployment Controller — decides when/where to dispatch UAVs/UGVs.

Uses overload detection + coverage gap analysis after BS failures.
Path planning: minimum-energy trajectory (simplified straight-line + altitude).
Energy: Zeng et al., 2019 rotary-wing model (simplified in UVNode).
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from core.failure_detection import FailureEvent
from core.network import NodeStatus, NodeType, Position, UVNode, UserEquipment

logger = logging.getLogger(__name__)


@dataclass
class DeploymentOrder:
    uv_id: str
    target: Position
    reason: str
    priority: float
    created_at: float


class UVDeploymentController:
    """
    Autonomously repositions/deploys UV nodes to restore coverage
    after BS failures or sustained overload.
    """

    def __init__(
        self,
        deployment_threshold_load: float = 0.75,
        max_speed_horizontal_mps: float = 15.0,
        max_speed_vertical_mps: float = 5.0,
        uav_altitude_m: float = 100.0,
    ):
        self.deployment_threshold_load = deployment_threshold_load
        self.max_speed_horizontal_mps = max_speed_horizontal_mps
        self.max_speed_vertical_mps = max_speed_vertical_mps
        self.uav_altitude_m = uav_altitude_m
        self._idle_uvs: List[str] = []
        self._active_orders: Dict[str, DeploymentOrder] = {}
        self._deployed_count = 0

    def register_idle_uv(self, uv_id: str) -> None:
        if uv_id not in self._idle_uvs:
            self._idle_uvs.append(uv_id)

    def on_failure(
        self,
        event: FailureEvent,
        orphaned_ues: List[UserEquipment],
        uv_pool: Dict[str, UVNode],
        sim_time: float,
    ) -> List[DeploymentOrder]:
        """Generate deployment orders for coverage gaps after BS failure."""
        orders: List[DeploymentOrder] = []
        if not orphaned_ues:
            return orders

        # Cluster centroid of orphaned UEs
        cx = sum(u.position.x for u in orphaned_ues) / len(orphaned_ues)
        cy = sum(u.position.y for u in orphaned_ues) / len(orphaned_ues)
        target = Position(cx, cy, self.uav_altitude_m)

        num_needed = max(1, len(orphaned_ues) // 80)
        for _ in range(num_needed):
            if not self._idle_uvs:
                break
            uv_id = self._idle_uvs.pop(0)
            order = DeploymentOrder(
                uv_id=uv_id,
                target=target,
                reason=f"coverage_gap_bs_{event.node_id}",
                priority=len(orphaned_ues) / 100.0,
                created_at=sim_time,
            )
            orders.append(order)
            self._active_orders[uv_id] = order
            if uv_id in uv_pool:
                uv = uv_pool[uv_id]
                uv.status = NodeStatus.DEPLOYING
                self._deployed_count += 1

        return orders

    def on_overload(
        self,
        overloaded_node_id: str,
        uv_pool: Dict[str, UVNode],
        sim_time: float,
        node_position: Position,
    ) -> Optional[DeploymentOrder]:
        if not self._idle_uvs:
            return None
        uv_id = self._idle_uvs.pop(0)
        target = Position(
            node_position.x + 200, node_position.y, self.uav_altitude_m
        )
        order = DeploymentOrder(
            uv_id=uv_id,
            target=target,
            reason=f"overload_{overloaded_node_id}",
            priority=0.5,
            created_at=sim_time,
        )
        self._active_orders[uv_id] = order
        if uv_id in uv_pool:
            uv_pool[uv_id].status = NodeStatus.DEPLOYING
        return order

    def update_mobility(
        self, uv: UVNode, dt_sec: float,
    ) -> bool:
        """
        Move UV toward deployment target. Returns True when arrived.
        Minimum-energy: constant speed straight-line (simplified).
        """
        order = self._active_orders.get(uv.node_id)
        if order is None:
            return True

        target = order.target
        dx = target.x - uv.position.x
        dy = target.y - uv.position.y
        dz = target.z - uv.position.z
        dist_h = math.sqrt(dx * dx + dy * dy)
        dist_total = math.sqrt(dist_h * dist_h + dz * dz)

        if dist_total < 5.0:
            uv.position = Position(target.x, target.y, target.z)
            uv.status = NodeStatus.ACTIVE
            del self._active_orders[uv.node_id]
            return True

        step_h = self.max_speed_horizontal_mps * dt_sec
        step_v = self.max_speed_vertical_mps * dt_sec

        if dist_h > 0:
            ratio = min(1.0, step_h / dist_h)
            uv.position.x += dx * ratio
            uv.position.y += dy * ratio

        if abs(dz) > 0.1:
            sign = 1 if dz > 0 else -1
            uv.position.z += sign * min(step_v, abs(dz))

        uv.consume_energy(dt_sec)
        return False

    @property
    def deployed_count(self) -> int:
        return self._deployed_count
