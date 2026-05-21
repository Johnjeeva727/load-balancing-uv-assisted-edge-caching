"""Core modules for UV-assisted edge caching and load balancing."""

from core.network import BaseStation, UserEquipment, UVNode, NetworkTopology
from core.load_balancer import WeightedRoundRobinBalancer
from core.cache_manager import EdgeCacheManager
from core.uav_controller import UVDeploymentController
from core.handoff_manager import HandoffManager
from core.qos_monitor import QoSMonitor
from core.failure_detection import FailureDetectionModule

__all__ = [
    "BaseStation",
    "UserEquipment",
    "UVNode",
    "NetworkTopology",
    "WeightedRoundRobinBalancer",
    "EdgeCacheManager",
    "UVDeploymentController",
    "HandoffManager",
    "QoSMonitor",
    "FailureDetectionModule",
]
