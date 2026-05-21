#!/usr/bin/env python3
"""
UV-Assisted Edge Caching with Dynamic Load Balancing
Entry point for disaster-resilience network simulation.

Usage:
  python main.py --config configs/scenario_a.yaml
  python main.py --scenario b --plot
  python main.py --compare-cache  # Scenario E
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

# Ensure project root on path
sys.path.insert(0, str(Path(__file__).parent))

from simulation.engine import SimulationEngine
from simulation.scenario import load_config

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

SCENARIOS = {
    "a": "configs/scenario_a.yaml",
    "b": "configs/scenario_b.yaml",
    "c": "configs/scenario_c.yaml",
    "d": "configs/scenario_d.yaml",
    "e": "configs/scenario_e.yaml",
}


def run_simulation(
    config_path: str,
    caching_enabled: bool = True,
    uavs: int = None,
    sim_time: int = None,
    user_density: str = None
) -> dict:

    config = load_config(config_path)

    # Dynamic dashboard overrides

    if uavs:
        config["network"]["num_uavs"] = uavs

    if sim_time:
        config["simulation"]["duration"] = sim_time

    if user_density:

        if user_density == "Low":
            config["network"]["num_users"] = 20

        elif user_density == "Medium":
            config["network"]["num_users"] = 50

        else:
            config["network"]["num_users"] = 100

    engine = SimulationEngine(config)

    engine.cache_manager.enabled = caching_enabled

    results = engine.run()

    # Add dashboard parameters to results

    results["uav_count"] = uavs
    results["simulation_time"] = sim_time
    results["user_density"] = user_density

    return results


def compare_cache_scenario(config_path: str) -> None:
    """Scenario E: WITH vs WITHOUT edge caching."""
    print("\n=== Scenario E: Cache Effectiveness Comparison ===\n")
    with_cache = run_simulation(config_path, caching_enabled=True)
    without_cache = run_simulation(config_path, caching_enabled=False)

    rows = [
        ("Metric", "With Cache", "Without Cache"),
        ("-" * 20, "-" * 12, "-" * 12),
        ("Avg Latency (ms)", f"{with_cache.get('avg_latency_ms', 0):.1f}",
         f"{without_cache.get('avg_latency_ms', 0):.1f}"),
        ("Cache Hit Ratio", f"{with_cache.get('cache_hit_ratio', 0):.2%}",
         f"{without_cache.get('cache_hit_ratio', 0):.2%}"),
        ("Throughput Ratio", f"{with_cache.get('throughput_ratio_vs_baseline', 0):.2%}",
         f"{without_cache.get('throughput_ratio_vs_baseline', 0):.2%}"),
        ("Coverage Ratio", f"{with_cache.get('avg_coverage_ratio', 0):.2%}",
         f"{without_cache.get('avg_coverage_ratio', 0):.2%}"),
        ("Recovery Time (s)", f"{with_cache.get('recovery_time_sec', -1):.1f}",
         f"{without_cache.get('recovery_time_sec', -1):.1f}"),
    ]
    for row in rows:
        print(f"{row[0]:<22} {row[1]:>12} {row[2]:>12}")


def plot_results(config_path: str, output_dir: str = "results") -> None:
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        logger.error("matplotlib required for plotting: pip install matplotlib")
        return

    config = load_config(config_path)
    engine = SimulationEngine(config)
    engine.run()
    history = engine.qos_monitor.history
    if not history:
        return

    times = [s.sim_time for s in history]
    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    fig.suptitle(config.get("scenario", {}).get("name", "Simulation"))

    axes[0, 0].plot(times, [s.avg_latency_ms for s in history])
    axes[0, 0].set_title("Average Latency (ms)")
    axes[0, 0].axhline(50, color="r", linestyle="--", label="Target 50ms")
    axes[0, 0].legend()

    axes[0, 1].plot(times, [s.coverage_ratio for s in history])
    axes[0, 1].set_title("Coverage Ratio")
    axes[0, 1].axhline(0.95, color="r", linestyle="--", label="Target 95%")
    axes[0, 1].legend()

    axes[1, 0].plot(times, [s.cache_hit_ratio for s in history])
    axes[1, 0].set_title("Cache Hit Ratio")
    axes[1, 0].axhline(0.70, color="r", linestyle="--", label="Target 70%")
    axes[1, 0].legend()

    axes[1, 1].plot(times, [s.load_variance for s in history])
    axes[1, 1].set_title("Load Variance")

    Path(output_dir).mkdir(exist_ok=True)
    out = Path(output_dir) / f"{config.get('scenario', {}).get('name', 'sim')}.png"
    plt.tight_layout()
    plt.savefig(out, dpi=120)
    logger.info("Plot saved to %s", out)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="UV-Assisted Edge Caching & Load Balancing Simulator",
    )
    parser.add_argument("--config", type=str, help="Path to YAML config")
    parser.add_argument("--scenario", type=str, choices=list(SCENARIOS.keys()),
                        help="Shortcut: a, b, c, d, or e")
    parser.add_argument("--plot", action="store_true", help="Generate result plots")
    parser.add_argument("--compare-cache", action="store_true",
                        help="Run Scenario E cache comparison")
    parser.add_argument("--output", type=str, default="results",
                        help="Output directory for results")
    parser.add_argument("--no-cache", action="store_true",
                        help="Disable edge caching")
    parser.add_argument("--uavs", type=int, help="Number of UAVs")

    parser.add_argument("--sim-time", type=int,
                        help="Simulation duration")

    parser.add_argument("--user-density", type=str,
                        choices=["Low", "Medium", "High"],
                        help="User density level")
    args = parser.parse_args()

    if args.config:
        config_path = args.config
    elif args.scenario:
        config_path = SCENARIOS[args.scenario]
    else:
        config_path = "configs/scenario_a.yaml"

    root = Path(__file__).parent
    config_path = str(root / config_path) if not Path(config_path).is_absolute() else config_path

    if args.compare_cache or args.scenario == "e":
        compare_cache_scenario(config_path)
        return

    logger.info("Running simulation: %s", config_path)
    results = run_simulation(
    config_path,
    caching_enabled=not args.no_cache,
    uavs=args.uavs,
    sim_time=args.sim_time,
    user_density=args.user_density
)

    print("\n=== Simulation Results ===")
    for k, v in results.items():
        if isinstance(v, float):
            print(f"  {k}: {v:.4f}")
        else:
            print(f"  {k}: {v}")

    out_path = Path(args.output)
    out_path.mkdir(exist_ok=True)
    json_path = out_path / "last_run.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    logger.info("Results saved to %s", json_path)

    if args.plot:
        plot_results(config_path, args.output)


if __name__ == "__main__":
    main()
