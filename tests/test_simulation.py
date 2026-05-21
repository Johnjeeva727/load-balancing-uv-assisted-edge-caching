"""Integration test for simulation engine."""

from pathlib import Path

import pytest

from simulation.scenario import load_config
from simulation.engine import SimulationEngine


@pytest.fixture
def default_config():
    root = Path(__file__).parent.parent
    return load_config(str(root / "configs" / "scenario_a.yaml"))


class TestSimulation:
    def test_short_run(self, default_config):
        default_config["simulation"]["duration_sec"] = 30
        engine = SimulationEngine(default_config)
        results = engine.run()
        assert "avg_latency_ms" in results
        assert results["avg_coverage_ratio"] >= 0

    def test_failure_triggers(self, default_config):
        default_config["simulation"]["duration_sec"] = 120
        engine = SimulationEngine(default_config)
        results = engine.run()
        assert engine.failure_detector.failure_count >= 1
