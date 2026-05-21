"""
Scenario definitions — builds topology from YAML config.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import yaml

from core.network import BaseStation, NodeType, Position, UVNode, UserEquipment, NetworkTopology
from simulation.events import BSFailureEvent, parse_failure_events


def load_config(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    if "extends" in cfg:
        base_path = Path(path).parent / cfg["extends"]
        base = load_config(str(base_path))
        return _deep_merge(base, {k: v for k, v in cfg.items() if k != "extends"})
    return cfg


def _deep_merge(base: dict, override: dict) -> dict:
    result = base.copy()
    for k, v in override.items():
        if k in result and isinstance(result[k], dict) and isinstance(v, dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result


class ScenarioBuilder:
    """Constructs network topology and failure schedule from config."""

    def __init__(self, config: Dict[str, Any], seed: int = 42):
        self.config = config
        self.rng = np.random.default_rng(seed)
        net = config.get("network", {})
        self.area_size = 2000.0
        self.num_users = net.get("num_users", 500)
        self.num_bs = net.get("num_base_stations", 5)
        self.num_uavs = net.get("num_uavs", 3)
        self.num_ugvs = net.get("num_ugvs", 2)
        self.bs_coverage = net.get("bs_coverage_m", 500)
        self.uav_coverage = net.get("uav_coverage_m", 200)
        self.ugv_coverage = net.get("ugv_coverage_m", 100)
        self.uav_altitude = net.get("uav_altitude_m", 100)
        self.frequency_ghz = net.get("frequency_ghz", 3.5)

    def build_topology(self) -> NetworkTopology:
        topo = NetworkTopology(self.area_size, self.frequency_ghz)

        # Grid-placed BSs
        grid_n = math.ceil(math.sqrt(self.num_bs))
        spacing = self.area_size / (grid_n + 1)
        for i in range(self.num_bs):
            row, col = divmod(i, grid_n)
            bs = BaseStation(
                node_id=f"bs_{i}",
                position=Position(
                    spacing * (col + 1),
                    spacing * (row + 1),
                ),
                capacity=120,
                coverage_radius_m=self.bs_coverage,
            )
            topo.add_base_station(bs)

        # Idle UV pool at depot corner
        for i in range(self.num_uavs):
            uv = UVNode(
                node_id=f"uav_{i}",
                node_type=NodeType.UAV,
                position=Position(50, 50, 0),
                capacity=40,
                coverage_radius_m=self.uav_coverage,
                cache_size=self.config.get("caching", {}).get("cache_size_per_uv", 50),
                is_airborne=False,
            )
            from core.network import NodeStatus
            uv.status = NodeStatus.IDLE
            topo.add_uv_node(uv)

        for i in range(self.num_ugvs):
            ugv = UVNode(
                node_id=f"ugv_{i}",
                node_type=NodeType.UGV,
                position=Position(80, 50, 0),
                capacity=30,
                coverage_radius_m=self.ugv_coverage,
                is_airborne=False,
            )
            from core.network import NodeStatus
            ugv.status = NodeStatus.IDLE
            topo.add_uv_node(ugv)

        # Random UE placement with optional mobility
        users_cfg = self.config.get("users", {})
        max_speed = users_cfg.get("max_speed_mps", 1.0)

        for i in range(self.num_users):
            angle = self.rng.uniform(0, 2 * math.pi)
            speed = self.rng.uniform(0, max_speed)
            ue = UserEquipment(
                ue_id=f"ue_{i}",
                position=Position(
                    self.rng.uniform(0, self.area_size),
                    self.rng.uniform(0, self.area_size),
                ),
                velocity=(speed * math.cos(angle), speed * math.sin(angle)),
            )
            topo.add_user(ue)

        return topo

    def failure_events(self) -> List[BSFailureEvent]:
        failures = self.config.get("failures", {})
        return parse_failure_events(failures.get("events", []))
