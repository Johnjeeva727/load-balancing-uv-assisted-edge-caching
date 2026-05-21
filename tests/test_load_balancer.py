"""Unit tests for load balancing."""

from core.load_balancer import WeightedRoundRobinBalancer
from core.network import BaseStation, Position, UserEquipment, NetworkTopology


def _build_small_topo():
    topo = NetworkTopology()
    for i in range(3):
        topo.add_base_station(BaseStation(
            f"bs_{i}", Position(500 * i, 500, 0), capacity=50, coverage_radius_m=800,
        ))
    for i in range(10):
        topo.add_user(UserEquipment(f"ue_{i}", Position(500, 500 + i * 10)))
    return topo


class TestWRR:
    def test_select_node(self):
        lb = WeightedRoundRobinBalancer()
        topo = _build_small_topo()
        ue = topo.users["ue_0"]
        node = lb.select_node(ue, topo, 0.0)
        assert node is not None

    def test_balance_orphans(self):
        lb = WeightedRoundRobinBalancer()
        topo = _build_small_topo()
        bs = topo.base_stations["bs_0"]
        orphans = [f"ue_{i}" for i in range(5)]
        for uid in orphans:
            bs.associate_ue(uid)
        bs.fail()
        assignments = lb.balance_orphaned_ues(orphans, topo, 10.0)
        assert len(assignments) > 0
