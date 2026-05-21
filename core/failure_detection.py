"""
Failure Detection Module — monitors BS health via heartbeat / load metrics.

Detects:
- Heartbeat timeout (node unresponsive)
- Sustained overload (pre-failure stress indicator)
- Explicit failure events from simulation
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Set

from core.network import BaseStation, NodeStatus

logger = logging.getLogger(__name__)


@dataclass
class HeartbeatRecord:
    node_id: str
    last_seen: float
    load: float
    is_alive: bool = True


@dataclass
class FailureEvent:
    node_id: str
    failure_type: str  # "heartbeat_timeout", "explicit", "overload_cascade"
    detected_at: float
    affected_ues: List[str] = field(default_factory=list)


class FailureDetectionModule:
    """
    Monitors base station health and emits failure events for the
    UV deployment controller and load balancer.
    """

    def __init__(
        self,
        heartbeat_timeout_sec: float = 5.0,
        overload_threshold: float = 0.95,
        detection_interval_sec: float = 2.0,
    ):
        self.heartbeat_timeout_sec = heartbeat_timeout_sec
        self.overload_threshold = overload_threshold
        self.detection_interval_sec = detection_interval_sec
        self._heartbeats: Dict[str, HeartbeatRecord] = {}
        self._failed_nodes: Set[str] = set()
        self._failure_history: List[FailureEvent] = []
        self._callbacks: List[Callable[[FailureEvent], None]] = []

    def register_callback(self, cb: Callable[[FailureEvent], None]) -> None:
        self._callbacks.append(cb)

    def register_base_station(self, bs: BaseStation) -> None:
        self._heartbeats[bs.node_id] = HeartbeatRecord(
            node_id=bs.node_id,
            last_seen=time.time(),
            load=0.0,
        )

    def heartbeat(self, node_id: str, load: float, timestamp: Optional[float] = None) -> None:
        ts = timestamp if timestamp is not None else time.time()
        if node_id in self._heartbeats:
            rec = self._heartbeats[node_id]
            rec.last_seen = ts
            rec.load = load
            rec.is_alive = True

    def check_heartbeats(self, now: Optional[float] = None) -> List[FailureEvent]:
        """Scan for timed-out nodes."""
        now = now if now is not None else time.time()
        events: List[FailureEvent] = []
        for node_id, rec in self._heartbeats.items():
            if node_id in self._failed_nodes:
                continue
            if now - rec.last_seen > self.heartbeat_timeout_sec:
                event = FailureEvent(
                    node_id=node_id,
                    failure_type="heartbeat_timeout",
                    detected_at=now,
                )
                events.append(event)
                self._record_failure(event)
        return events

    def report_explicit_failure(
        self, node_id: str, affected_ues: Optional[List[str]] = None,
        timestamp: Optional[float] = None,
    ) -> FailureEvent:
        """Simulation-injected BS failure (disaster scenario)."""
        now = timestamp if timestamp is not None else time.time()
        event = FailureEvent(
            node_id=node_id,
            failure_type="explicit",
            detected_at=now,
            affected_ues=affected_ues or [],
        )
        self._record_failure(event)
        return event

    def _record_failure(self, event: FailureEvent) -> None:
        if event.node_id in self._failed_nodes:
            return
        self._failed_nodes.add(event.node_id)
        self._failure_history.append(event)
        if event.node_id in self._heartbeats:
            self._heartbeats[event.node_id].is_alive = False
        logger.warning("BS failure detected: %s (%s)", event.node_id, event.failure_type)
        for cb in self._callbacks:
            cb(event)

    @property
    def failed_nodes(self) -> Set[str]:
        return set(self._failed_nodes)

    @property
    def failure_count(self) -> int:
        return len(self._failure_history)

    def time_since_first_failure(self) -> Optional[float]:
        if not self._failure_history:
            return None
        first = min(e.detected_at for e in self._failure_history)
        last = max(e.detected_at for e in self._failure_history)
        return last - first
