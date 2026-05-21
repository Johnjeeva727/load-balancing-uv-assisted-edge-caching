"""
Network topology models: Base Stations, User Equipment, and UV nodes.

Channel models:
- BS/UGV ground links: Rayleigh fading (simplified SINR model)
- UAV links: ITU-R M.2135 inspired LoS probability vs elevation angle
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple

import numpy as np


class NodeType(Enum):
    BASE_STATION = "bs"
    UAV = "uav"
    UGV = "ugv"


class NodeStatus(Enum):
    ACTIVE = "active"
    FAILED = "failed"
    OVERLOADED = "overloaded"
    DEPLOYING = "deploying"
    IDLE = "idle"


@dataclass
class Position:
    """3D position in meters (x, y, z). Ground nodes use z=0."""

    x: float
    y: float
    z: float = 0.0

    def distance_to(self, other: Position) -> float:
        return math.sqrt(
            (self.x - other.x) ** 2
            + (self.y - other.y) ** 2
            + (self.z - other.z) ** 2
        )

    def horizontal_distance_to(self, other: Position) -> float:
        return math.sqrt((self.x - other.x) ** 2 + (self.y - other.y) ** 2)


@dataclass
class NetworkNode:
    """Base class for BS, UAV, and UGV nodes."""

    node_id: str
    position: Position
    capacity: int  # max concurrent UEs
    coverage_radius_m: float
    node_type: NodeType = NodeType.BASE_STATION
    status: NodeStatus = NodeStatus.ACTIVE
    associated_ues: List[str] = field(default_factory=list)
    current_load: float = 0.0  # fraction of capacity [0, 1]
    tx_power_dbm: float = 43.0

    @property
    def available_capacity(self) -> int:
        return max(0, self.capacity - len(self.associated_ues))

    @property
    def is_serving(self) -> bool:
        return self.status in (NodeStatus.ACTIVE, NodeStatus.OVERLOADED)

    def update_load(self) -> None:
        self.current_load = len(self.associated_ues) / max(self.capacity, 1)
        if self.current_load >= 0.85 and self.status == NodeStatus.ACTIVE:
            self.status = NodeStatus.OVERLOADED
        elif self.current_load < 0.75 and self.status == NodeStatus.OVERLOADED:
            self.status = NodeStatus.ACTIVE

    def associate_ue(self, ue_id: str) -> bool:
        if not self.is_serving or len(self.associated_ues) >= self.capacity:
            return False
        if ue_id not in self.associated_ues:
            self.associated_ues.append(ue_id)
            self.update_load()
        return True

    def disassociate_ue(self, ue_id: str) -> None:
        if ue_id in self.associated_ues:
            self.associated_ues.remove(ue_id)
            self.update_load()


@dataclass
class BaseStation(NetworkNode):
    """Macro base station — fixed infrastructure."""

    backhaul_latency_ms: float = 10.0

    def __post_init__(self) -> None:
        self.node_type = NodeType.BASE_STATION

    def fail(self) -> None:
        self.status = NodeStatus.FAILED
        self.associated_ues.clear()
        self.current_load = 0.0


@dataclass
class UVNode(NetworkNode):
    """UAV or UGV mobile edge/cache node."""

    battery_remaining_min: float = 30.0
    cache_size: int = 50
    is_airborne: bool = True

    def __post_init__(self) -> None:
        if self.node_type not in (NodeType.UAV, NodeType.UGV):
            self.node_type = NodeType.UAV

    def consume_energy(self, dt_sec: float, comm_power_w: float = 5.0) -> None:
        """Rotary-wing propulsion model inspired by Zeng et al., 2019 (simplified)."""
        # Simplified: hover + horizontal motion energy drain
        hover_power_w = 150.0
        speed_factor = 1.2 if self.status == NodeStatus.DEPLOYING else 1.0
        energy_wh = (hover_power_w + comm_power_w) * speed_factor * (dt_sec / 3600.0)
        self.battery_remaining_min -= energy_wh / (hover_power_w * 0.5 / 60.0)
        self.battery_remaining_min = max(0.0, self.battery_remaining_min)

    @property
    def has_battery(self) -> bool:
        return self.battery_remaining_min > 0


@dataclass
class UserEquipment:
    """Mobile user (UE) in disaster scenario."""

    ue_id: str
    position: Position
    velocity: Tuple[float, float] = (0.0, 0.0)  # m/s (vx, vy)
    associated_node_id: Optional[str] = None
    content_requests: int = 0
    cache_hits: int = 0
    handoff_count: int = 0
    last_handoff_time: float = -999.0
    sinr_db: float = 0.0
    latency_ms: float = 0.0

    def move(self, dt_sec: float, area_size: float = 2000.0) -> None:
        vx, vy = self.velocity
        self.position.x = (self.position.x + vx * dt_sec) % area_size
        self.position.y = (self.position.y + vy * dt_sec) % area_size

    @property
    def cache_hit_ratio(self) -> float:
        if self.content_requests == 0:
            return 0.0
        return self.cache_hits / self.content_requests


def los_probability(elevation_angle_deg: float, env: str = "urban") -> float:
    """
    ITU-R M.2135 inspired LoS probability for UAV links.
    P_LoS = 1 / (1 + a * exp(-b * (theta - a))) where theta is elevation angle.
    """
    a, b = {"urban": (9.61, 0.16), "suburban": (4.88, 0.43), "rural": (0.0, 0.0)}.get(
        env, (9.61, 0.16)
    )
    if env == "rural":
        return 1.0 if elevation_angle_deg > 0 else 0.0
    return 1.0 / (1.0 + a * math.exp(-b * (elevation_angle_deg - a)))


def compute_sinr_db(
    ue_pos: Position,
    node_pos: Position,
    node_type: NodeType,
    tx_power_dbm: float = 43.0,
    noise_dbm: float = -100.0,
    frequency_ghz: float = 3.5,
) -> float:
    """
    Simplified SINR: free-space path loss + shadowing/fading.
    UAV: LoS/NLoS blend per ITU-R M.2135 style probability.
    """
    d = max(ue_pos.distance_to(node_pos), 1.0)
    # Free-space path loss (dB): 20*log10(d) + 20*log10(f_GHz) + 32.45
    pl_db = 20 * math.log10(d) + 20 * math.log10(frequency_ghz) + 32.45

    if node_type == NodeType.UAV:
        horizontal_d = ue_pos.horizontal_distance_to(node_pos)
        elev_deg = math.degrees(math.atan2(node_pos.z, max(horizontal_d, 1.0)))
        p_los = los_probability(elev_deg)
        pl_los = pl_db
        pl_nlos = pl_db + 20.0  # additional NLoS penalty
        pl_db = p_los * pl_los + (1 - p_los) * pl_nlos
    else:
        # Rayleigh fading: ~10 dB penalty on average
        pl_db += 10.0 * np.random.exponential(1.0)

    rx_power_dbm = tx_power_dbm - pl_db
    sinr_db = rx_power_dbm - noise_dbm
    return sinr_db


class NetworkTopology:
    """Graph-based network of BSs, UVs, and UEs."""

    def __init__(self, area_size_m: float = 2000.0, frequency_ghz: float = 3.5):
        self.area_size_m = area_size_m
        self.frequency_ghz = frequency_ghz
        self.base_stations: Dict[str, BaseStation] = {}
        self.uv_nodes: Dict[str, UVNode] = {}
        self.users: Dict[str, UserEquipment] = {}

    def add_base_station(self, bs: BaseStation) -> None:
        self.base_stations[bs.node_id] = bs

    def add_uv_node(self, uv: UVNode) -> None:
        self.uv_nodes[uv.node_id] = uv

    def add_user(self, ue: UserEquipment) -> None:
        self.users[ue.ue_id] = ue

    @property
    def all_serving_nodes(self) -> List[NetworkNode]:
        nodes: List[NetworkNode] = []
        for bs in self.base_stations.values():
            if bs.is_serving:
                nodes.append(bs)
        for uv in self.uv_nodes.values():
            if uv.is_serving and uv.has_battery:
                nodes.append(uv)
        return nodes

    def best_sinr_node(self, ue: UserEquipment) -> Optional[NetworkNode]:
        """Return serving node with highest SINR within coverage."""
        best: Optional[NetworkNode] = None
        best_sinr = -999.0
        for node in self.all_serving_nodes:
            d = ue.position.horizontal_distance_to(node.position)
            if d > node.coverage_radius_m:
                continue
            sinr = compute_sinr_db(
                ue.position, node.position, node.node_type,
                node.tx_power_dbm, frequency_ghz=self.frequency_ghz,
            )
            if sinr > best_sinr:
                best_sinr = sinr
                best = node
        ue.sinr_db = best_sinr if best else -999.0
        return best

    def coverage_ratio(self, sinr_threshold_db: float = 5.0) -> float:
        if not self.users:
            return 0.0
        covered = sum(1 for u in self.users.values() if u.sinr_db >= sinr_threshold_db)
        return covered / len(self.users)
