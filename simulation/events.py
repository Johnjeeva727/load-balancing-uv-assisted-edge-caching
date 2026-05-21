"""Simulation event definitions."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Union


@dataclass
class SimEvent:
    time_sec: float
    event_type: str


@dataclass
class BSFailureEvent(SimEvent):
    event_type: str = "bs_failure"
    node_id: Optional[str] = None
    node_ids: Optional[List[int]] = None


@dataclass
class UVDeployEvent(SimEvent):
    event_type: str = "uv_deploy"
    uv_id: str = ""
    target_x: float = 0.0
    target_y: float = 0.0


def parse_failure_events(raw_events: list) -> List[BSFailureEvent]:
    events: List[BSFailureEvent] = []
    for e in raw_events or []:
        if e.get("type") != "bs_failure":
            continue
        t = float(e["time_sec"])
        if "node_ids" in e:
            for nid in e["node_ids"]:
                events.append(BSFailureEvent(time_sec=t, node_id=f"bs_{nid}"))
        elif "node_id" in e:
            events.append(BSFailureEvent(time_sec=t, node_id=f"bs_{e['node_id']}"))
    return sorted(events, key=lambda x: x.time_sec)
