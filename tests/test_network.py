"""Unit tests for network topology and channel models."""

import math

import pytest

from core.network import (
    BaseStation,
    Position,
    UserEquipment,
    UVNode,
    NetworkTopology,
    compute_sinr_db,
    los_probability,
    NodeType,
)


class TestPosition:
    def test_distance(self):
        p1 = Position(0, 0, 0)
        p2 = Position(3, 4, 0)
        assert p1.distance_to(p2) == pytest.approx(5.0)


class TestLoS:
    def test_rural_always_los(self):
        assert los_probability(30, "rural") == 1.0

    def test_urban_bounded(self):
        p = los_probability(15, "urban")
        assert 0 < p <= 1.0


class TestTopology:
    def test_associate_ue(self):
        bs = BaseStation("bs_0", Position(100, 100), capacity=10, coverage_radius_m=500)
        ue = UserEquipment("ue_0", Position(110, 110))
        topo = NetworkTopology()
        topo.add_base_station(bs)
        topo.add_user(ue)
        assert bs.associate_ue("ue_0")
        assert len(bs.associated_ues) == 1
        assert bs.current_load == pytest.approx(0.1)

    def test_bs_failure_clears_ues(self):
        bs = BaseStation("bs_0", Position(0, 0), capacity=10, coverage_radius_m=500)
        bs.associate_ue("ue_0")
        bs.fail()
        assert len(bs.associated_ues) == 0


class TestSINR:
    def test_closer_higher_sinr(self):
        ue = Position(0, 0, 0)
        near = Position(50, 0, 100)
        far = Position(500, 0, 100)
        s_near = compute_sinr_db(ue, near, NodeType.UAV)
        s_far = compute_sinr_db(ue, far, NodeType.UAV)
        assert s_near > s_far
