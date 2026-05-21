# UV-Assisted Edge Caching & Dynamic Load Balancing — Complete Documentation

**Version:** 1.0  
**Language:** Python 3.10+  
**Simulation:** Discrete-event (SimPy)

---

## Table of Contents

1. [Introduction](#1-introduction)
2. [Problem Statement](#2-problem-statement)
3. [System Architecture](#3-system-architecture)
4. [Installation](#4-installation)
5. [Running the Simulator](#5-running-the-simulator)
6. [Project Structure](#6-project-structure)
7. [Core Modules](#7-core-modules)
8. [Algorithms](#8-algorithms)
9. [Simulation Engine](#9-simulation-engine)
10. [Configuration Reference](#10-configuration-reference)
11. [Failure Scenarios](#11-failure-scenarios)
12. [Performance Metrics](#12-performance-metrics)
13. [Channel & Energy Models](#13-channel--energy-models)
14. [API Reference](#14-api-reference)
15. [Testing](#15-testing)
16. [Extending the Project](#16-extending-the-project)
17. [Research References](#17-research-references)
18. [Troubleshooting](#18-troubleshooting)
19. [Roadmap](#19-roadmap)

---

## 1. Introduction

This project simulates a **disaster-recovery cellular network** where fixed base stations (BSs) may fail due to earthquakes, floods, or wildfires. Remaining infrastructure becomes overloaded. The system responds by:

1. **Detecting** BS failures in real time  
2. **Deploying** UAV/UGV nodes to coverage gaps  
3. **Load-balancing** user equipment (UE) across surviving BSs and UV nodes  
4. **Caching** popular content at the edge to reduce backhaul load  
5. **Managing handoffs** to keep users connected with minimal disruption  

The simulator is **not** a packet-level NS-3 model. It is an **abstract system-level** discrete-event simulator suitable for algorithm validation, parameter sweeps, and comparative studies.

---

## 2. Problem Statement

### Symptoms when BSs fail

| Symptom | Cause |
|---------|--------|
| High latency | Queue buildup on overloaded BSs |
| Dropped connections | Coverage holes where BS failed |
| Congestion | UE re-association storms |
| Backhaul overload | All traffic routed to core |

### Solution approach

Portable **UV nodes** (UAVs in the air, UGVs on the ground) act as:

- **Mobile small cells** — restore radio coverage  
- **Edge cache servers** — serve popular content locally  
- **Load sinks** — absorb UEs from failed/overloaded BSs  

---

## 3. System Architecture

### 3.1 High-level diagram

```
┌─────────────────────────────────────────────────────┐
│              CORE NETWORK / CLOUD                   │
│        (Content Server, SDN Controller)             │
└────────────────────┬────────────────────────────────┘
                     │ Backhaul (possibly degraded)
        ┌────────────┴────────────┐
        │                         │
   [BS Active]              [BS FAILED]
        │
   [BS Overloaded]
        │
   ┌────┴──────────────────────────────┐
   │         UV LAYER (Dynamic)         │
   │   [UAV Edge]  [UAV Edge]  [UGV]   │
   └────────────────────────────────────┘
                     │
        ┌────────────┴────────────┐
   [User Cluster A]      [User Cluster B]
```

### 3.2 Software module map

```
main.py
   └── SimulationEngine (simulation/engine.py)
          ├── ScenarioBuilder      → topology from YAML
          ├── FailureDetectionModule
          ├── UVDeploymentController
          ├── WeightedRoundRobinBalancer
          ├── EdgeCacheManager
          ├── HandoffManager
          └── QoSMonitor
```

### 3.3 Simulation tick flow (each second)

```
1. Process scheduled BS failure events
2. Update BS heartbeats → detect timeouts
3. Move UEs (mobility model)
4. Move deploying UVs toward targets
5. Every 10s: rebalance overloaded nodes
6. Evaluate handoffs (SINR + hysteresis)
7. Generate content requests at UV-served UEs
8. Record QoS snapshot
```

### 3.4 Failure callback chain

When a BS fails:

```
FailureDetectionModule.report_explicit_failure()
   → SimulationEngine._on_failure()
        → BS.fail() — clear associations
        → QoSMonitor.mark_failure()
        → UVDeploymentController.on_failure() — dispatch UAV
        → EdgeCacheManager.proactive_prefetch() — warm cache
        → LoadBalancer.balance_orphaned_ues() — re-associate UEs
```

---

## 4. Installation

### 4.1 Prerequisites

- **Python 3.10 or newer**
- **pip** package manager
- Windows, Linux, or macOS

### 4.2 Install dependencies

```powershell
cd c:\Users\johnj\Desktop\loadbalancing
pip install -r requirements.txt
```

### 4.3 Dependencies

| Package | Purpose |
|---------|---------|
| `numpy`, `scipy` | Numerical models, Zipf distribution |
| `simpy` | Discrete-event simulation |
| `networkx` | Graph topology (reserved for future use) |
| `pyyaml` | Scenario configuration |
| `matplotlib` | Result plots (`--plot`) |
| `pytest` | Unit and integration tests |

### 4.4 Optional (not in requirements.txt)

| Package | Purpose |
|---------|---------|
| `stable-baselines3` | DRL load balancing training |
| `torch` | Neural network policies |
| `plotly` | Interactive dashboards |

---

## 5. Running the Simulator

### 5.1 Basic commands

```powershell
# Default: Scenario A
python main.py

# Named scenario (a–e)
python main.py --scenario b

# Custom config file
python main.py --config configs\scenario_c.yaml

# Save metrics + generate plots
python main.py --scenario a --plot --output results

# Disable edge caching
python main.py --scenario b --no-cache

# Scenario E: compare cache on vs off
python main.py --compare-cache
```

### 5.2 CLI reference

| Argument | Description |
|----------|-------------|
| `--config PATH` | Path to YAML config (overrides `--scenario`) |
| `--scenario {a,b,c,d,e}` | Shortcut to `configs/scenario_*.yaml` |
| `--plot` | Save 4-panel Matplotlib chart to `results/` |
| `--compare-cache` | Run Scenario E A/B comparison |
| `--output DIR` | Output directory (default: `results`) |
| `--no-cache` | Disable `EdgeCacheManager` |

### 5.3 Output files

| File | Content |
|------|---------|
| `results/last_run.json` | Summary metrics from last run |
| `results/<scenario_name>.png` | Plots when `--plot` is used |

### 5.4 Example console output

```
=== Simulation Results ===
  avg_latency_ms: 112.6751
  avg_coverage_ratio: 0.5210
  cache_hit_ratio: 0.0000
  throughput_ratio_vs_baseline: 0.8453
  handoff_rate_per_ue_min: 0.2840
  load_variance: 0.0526
  uv_deployed: 1
  scenario: scenario_a_single_bs_failure
```

> **Note:** Early versions may not hit all research targets (50 ms latency, 95% coverage, 70% cache hit). See [Section 12](#12-performance-metrics) and [Troubleshooting](#18-troubleshooting).

### 5.5 Programmatic usage

```python
from simulation.scenario import load_config
from simulation.engine import SimulationEngine

config = load_config("configs/scenario_a.yaml")
engine = SimulationEngine(config)
results = engine.run()
print(results)
```

---

## 6. Project Structure

```
loadbalancing/
│
├── main.py                      # CLI entry point
├── requirements.txt             # Python dependencies
├── README.md                    # Quick overview
│
├── configs/
│   ├── default.yaml             # Base parameters (inherited by scenarios)
│   ├── scenario_a.yaml          # Single BS failure
│   ├── scenario_b.yaml          # Mass failure (50%)
│   ├── scenario_c.yaml          # Progressive failure
│   ├── scenario_d.yaml          # High mobility users
│   └── scenario_e.yaml          # Cache comparison (extends B)
│
├── core/
│   ├── network.py               # BS, UE, UVNode, topology, SINR
│   ├── failure_detection.py     # Heartbeat & failure events
│   ├── load_balancer.py         # Weighted Round Robin
│   ├── cache_manager.py         # Edge caching orchestration
│   ├── uav_controller.py        # UV deployment & mobility
│   ├── handoff_manager.py       # UE migration logic
│   └── qos_monitor.py           # Metrics aggregation
│
├── algorithms/
│   ├── cache_policies.py        # LRU, LFU, Zipf-aware
│   ├── lyapunov.py              # Lyapunov drift-plus-penalty LB
│   └── drl_agent.py               # DRL stub (WRR fallback)
│
├── simulation/
│   ├── engine.py                # SimPy main loop
│   ├── scenario.py              # Topology builder, config loader
│   └── events.py                # BS failure event parsing
│
├── tests/
│   ├── test_network.py
│   ├── test_cache.py
│   ├── test_load_balancer.py
│   └── test_simulation.py
│
├── results/                     # Generated output (gitignored recommended)
└── docs/
    └── DOCUMENTATION.md         # This file
```

---

## 7. Core Modules

### 7.1 `core/network.py` — Network Topology

**Classes:**

| Class | Role |
|-------|------|
| `Position` | 3D coordinates (x, y, z meters) |
| `NetworkNode` | Base for BS and UV (capacity, load, associations) |
| `BaseStation` | Fixed macro cell; `fail()` marks offline |
| `UVNode` | UAV/UGV; battery, cache size, energy consumption |
| `UserEquipment` | Mobile user; position, velocity, SINR, latency |
| `NetworkTopology` | Container for all nodes; SINR/coverage queries |

**Key methods:**

- `NetworkNode.associate_ue(ue_id)` / `disassociate_ue(ue_id)`
- `NetworkTopology.best_sinr_node(ue)` — best serving node in range
- `NetworkTopology.coverage_ratio(threshold_db)` — fraction of UEs above SINR threshold
- `compute_sinr_db(...)` — path loss + fading model
- `los_probability(elevation_angle, env)` — ITU-R M.2135 inspired UAV LoS

**Default capacities (scenario builder):**

| Node | Capacity (UEs) | Coverage |
|------|----------------|----------|
| BS | 120 | 500 m |
| UAV | 40 | 200 m |
| UGV | 30 | 100 m |

---

### 7.2 `core/failure_detection.py` — Failure Detection

Monitors BS health via:

- **Heartbeats** — periodic load reports; timeout → failure  
- **Explicit events** — simulation-injected disasters  

**Classes:**

- `FailureDetectionModule` — registration, heartbeat, callbacks  
- `FailureEvent` — `node_id`, `failure_type`, `detected_at`, `affected_ues`  

**Usage:**

```python
detector = FailureDetectionModule(heartbeat_timeout_sec=5)
detector.register_base_station(bs)
detector.register_callback(on_failure_handler)
detector.heartbeat("bs_0", load=0.6, timestamp=sim_time)
detector.report_explicit_failure("bs_2", timestamp=60.0)
```

---

### 7.3 `core/load_balancer.py` — Weighted Round Robin

**Algorithm:** Dynamic Weighted Round Robin (WRR)

**Weight formula:**

```
w_i = max(0, max_load_ratio - load_i) × capacity_i
```

Selection also factors in **SINR** and respects `max_load_ratio` (default 0.85).

**Methods:**

| Method | Description |
|--------|-------------|
| `select_node(ue, topology, sim_time)` | Assign UE to best feasible node |
| `balance_orphaned_ues(ids, topology, t)` | Re-associate after BS failure |
| `rebalance(topology, t)` | Move UEs off overloaded nodes (every 10s in engine) |
| `load_variance(topology)` | σ² of load across active nodes |

**Constraints enforced:**

- Max load per node ≤ `max_load_ratio`  
- Handoff cooldown (via `HandoffManager` + balancer)  

---

### 7.4 `core/cache_manager.py` — Edge Cache Manager

**Features:**

- Zipf content popularity: `P(i) ∝ 1 / i^α`  
- Configurable policy: `lru`, `lfu`, `zipf`  
- **Proactive prefetch** before UAV deployment  
- Global hit ratio tracking  

**Methods:**

| Method | Description |
|--------|-------------|
| `register_uv_node(uv)` | Create per-node cache |
| `proactive_prefetch(uv_id, top_k)` | Pre-load popular items |
| `sample_content_id(rng)` | Zipf-weighted request |
| `request(uv_id, content_id)` | Cache lookup / insert |
| `hit_ratio` | `hits / total_requests` |

---

### 7.5 `core/uav_controller.py` — UV Deployment Controller

**Triggers:**

- BS failure → deploy UAV to **orphaned UE centroid**  
- Overload → optional adjacent UAV (stub in mass scenarios)  

**Mobility:**

- Straight-line movement at 15 m/s horizontal, 5 m/s vertical  
- On arrival: node status → `ACTIVE`  
- Energy drain via `UVNode.consume_energy()` (Zeng-style simplified model)  

**Classes:**

- `DeploymentOrder` — target position, priority, reason  
- `UVDeploymentController` — idle pool, active orders, mobility updates  

---

### 7.6 `core/handoff_manager.py` — Handoff Manager

**Goals:** Minimize ping-pong; target &lt; 0.1 handoffs/UE/min  

**Rules:**

1. **Cooldown** — no handoff within `handoff_cooldown_sec` (default 30s)  
2. **Hysteresis** — new SINR must exceed current by `sinr_hysteresis_db` (3 dB)  
3. **Capacity** — target node must have `available_capacity > 0`  

**Methods:**

- `should_handoff(ue, topology, t)` → target `node_id` or `None`  
- `execute_handoff(ue, target_id, topology, t)` → `bool`  
- `handoff_rate_per_ue_per_min(n_ues, duration_sec)`  

---

### 7.7 `core/qos_monitor.py` — QoS Monitor

Records per-tick snapshots and final summary.

**Per-tick (`QoSSnapshot`):**

- `avg_latency_ms` — base + queuing delay  
- `throughput_mbps` — Shannon-like sum over UEs  
- `cache_hit_ratio`, `load_variance`, `handoff_rate`  
- `coverage_ratio`, `avg_sinr_db`  

**Recovery time:**

- Marked at first failure (`mark_failure`)  
- Recovery when coverage ≥ 95% (`mark_recovery`)  
- `recovery_time_sec = t_recovery - t_failure`  

---

## 8. Algorithms

### 8.1 Cache policies (`algorithms/cache_policies.py`)

| Policy | Class | Eviction rule |
|--------|-------|---------------|
| LRU | `LRUCache` | Least recently used |
| LFU | `LFUCache` | Least frequently used |
| Zipf-aware | `ZipfAwareCache` | Lowest priority score `1/(id+1)^α` |

Factory:

```python
from algorithms.cache_policies import create_cache_policy
cache = create_cache_policy("lru", capacity=50)
```

---

### 8.2 Lyapunov load balancing (`algorithms/lyapunov.py`)

Based on **Neely, Lyapunov Optimization** framework.

**Drift-plus-penalty score per node:**

```
score_i = Q_i(t) + V × load_i²
```

- `Q_i` — virtual queue (arrival − service)  
- `V` — throughput vs stability tradeoff (`lyapunov_V` in config)  

**To enable:** Replace `WeightedRoundRobinBalancer` with `LyapunovLoadBalancer` in `simulation/engine.py`.

---

### 8.3 DRL agent (`algorithms/drl_agent.py`)

**Status:** Stub — delegates to WRR until a trained model is loaded.

**Planned interface:**

- **State:** per-node loads, UE positions, SINR features  
- **Action:** node assignment index  
- **Reward:** `−latency − load_variance + coverage_bonus`  

Integrate with Stable-Baselines3 (PPO/DQN) for production use.

---

## 9. Simulation Engine

### 9.1 `simulation/scenario.py`

**`load_config(path)`** — Loads YAML; supports `extends: default.yaml` for inheritance.

**`ScenarioBuilder`** — Creates:

- Grid-placed BSs in 2000 m × 2000 m area  
- Idle UAV/UGV pool at depot (50, 50)  
- Random UE positions with optional velocity  

**`failure_events()`** — Parses `failures.events` from YAML into `BSFailureEvent` list.

---

### 9.2 `simulation/events.py`

Parses failure definitions:

```yaml
failures:
  events:
    - type: bs_failure
      time_sec: 60
      node_id: 2          # single BS → bs_2

    - type: bs_failure
      time_sec: 30
      node_ids: [1, 3, 4] # multiple BSs
```

---

### 9.3 `simulation/engine.py`

**Class:** `SimulationEngine`

**Constructor:** Accepts merged config `dict` from YAML.

**`run()`** — Starts SimPy environment, runs until `duration_sec`, returns summary dict.

**Configurable via YAML sections:**

- `simulation` — duration, tick, seed  
- `network` — counts, coverage, frequency  
- `load_balancer`, `caching`, `uav`, `qos`, `failures`  

---

## 10. Configuration Reference

### 10.1 Inheritance

Scenario files use:

```yaml
extends: default.yaml
scenario:
  name: my_scenario
# Only override what changes
simulation:
  duration_sec: 300
```

### 10.2 Full parameter table (`configs/default.yaml`)

#### `simulation`

| Key | Default | Description |
|-----|---------|-------------|
| `duration_sec` | 600 | Total simulated time (seconds) |
| `tick_sec` | 1.0 | Simulation step size |
| `seed` | 42 | Random seed for reproducibility |

#### `network`

| Key | Default | Description |
|-----|---------|-------------|
| `num_users` | 500 | Number of UEs |
| `num_base_stations` | 5 | Macro BS count |
| `num_uavs` | 3 | Deployable UAVs |
| `num_ugvs` | 2 | Deployable UGVs |
| `bs_coverage_m` | 500 | BS cell radius |
| `uav_coverage_m` | 200 | UAV cell radius |
| `ugv_coverage_m` | 100 | UGV cell radius |
| `uav_altitude_m` | 100 | Deployment altitude |
| `frequency_ghz` | 3.5 | Carrier frequency |

#### `load_balancer`

| Key | Default | Description |
|-----|---------|-------------|
| `algorithm` | weighted_round_robin | LB algorithm name |
| `max_load_ratio` | 0.85 | Max fraction of capacity |
| `handoff_cooldown_sec` | 30 | Min time between handoffs |
| `lyapunov_V` | 10.0 | V parameter (Lyapunov mode) |

#### `caching`

| Key | Default | Description |
|-----|---------|-------------|
| `policy` | lru | `lru`, `lfu`, or `zipf` |
| `cache_size_per_uv` | 50 | Items per UV cache |
| `zipf_alpha` | 1.2 | Popularity skewness |
| `num_content_items` | 1000 | Content catalog size |
| `proactive` | true | Prefetch before deploy |

#### `uav`

| Key | Default | Description |
|-----|---------|-------------|
| `max_speed_horizontal_mps` | 15 | Travel speed |
| `max_speed_vertical_mps` | 5 | Climb/descent speed |
| `battery_mission_min` | 30 | Mission time budget |
| `deployment_threshold_load` | 0.75 | Overload deploy trigger |

#### `qos`

| Key | Default | Description |
|-----|---------|-------------|
| `sinr_threshold_db` | 5.0 | Minimum acceptable SINR |
| `target_latency_ms` | 50 | Design target (reference line in plots) |
| `target_cache_hit_ratio` | 0.70 | Design target |

#### `failures`

| Key | Default | Description |
|-----|---------|-------------|
| `detection_interval_sec` | 2 | Heartbeat check period |
| `heartbeat_timeout_sec` | 5 | Missed heartbeats → fail |
| `recovery_target_sec` | 60 | Target recovery time |
| `events` | (scenario-specific) | Scheduled BS failures |

#### `users` (Scenario D)

| Key | Default | Description |
|-----|---------|-------------|
| `max_speed_mps` | 8.0 | UE mobility speed |
| `pause_sec` | 0 | Random waypoint pause |

---

## 11. Failure Scenarios

### Scenario A — Single BS Failure

| Property | Value |
|----------|-------|
| Config | `configs/scenario_a.yaml` |
| Command | `python main.py --scenario a` |
| BS count | 5 |
| Failure | `bs_2` fails at t = 60 s |
| UV | 1 UAV available |
| Duration | 300 s |

**Expected behavior:** One UAV deploys toward orphaned UE cluster; load balancer redistributes UEs.

---

### Scenario B — Mass Failure (50%)

| Property | Value |
|----------|-------|
| Config | `configs/scenario_b.yaml` |
| BS count | 6 |
| Failure | `bs_1`, `bs_3`, `bs_4` fail at t = 30 s |
| UV | 6 UAVs + 3 UGVs |
| Duration | 600 s (from default) |

**Expected behavior:** Multiple UAVs deploy; severe load imbalance initially, gradual recovery.

---

### Scenario C — Progressive Failure

| Property | Value |
|----------|-------|
| Failures | `bs_4` @ 120s, `bs_2` @ 240s, `bs_0` @ 360s |
| Duration | 600 s |

**Expected behavior:** Continuous adaptation; repeated deployment and rebalancing cycles.

---

### Scenario D — High Mobility

| Property | Value |
|----------|-------|
| Mobility | Up to 8 m/s, no pause |
| Stress | Handoff manager, SINR tracking |

**Expected behavior:** Higher handoff rate; tests ping-pong prevention.

---

### Scenario E — Cache Effectiveness

| Property | Value |
|----------|-------|
| Command | `python main.py --compare-cache` |
| Base | Extends Scenario B |
| Comparison | Caching enabled vs disabled |

**Output table:** Latency, hit ratio, throughput ratio, coverage, recovery time.

---

## 12. Performance Metrics

### 12.1 Targets vs implementation

| Metric | Target | How measured | JSON key |
|--------|--------|--------------|----------|
| Avg latency | &lt; 50 ms | Base + queue delay per UE | `avg_latency_ms` |
| Throughput | &gt; 80% baseline | Shannon sum / baseline | `throughput_ratio_vs_baseline` |
| Cache hit ratio | &gt; 70% | hits / requests | `cache_hit_ratio` |
| Load variance | Minimize | Var(load across nodes) | `load_variance` |
| Handoff rate | &lt; 0.1 / UE / min | handoffs / (UEs × min) | `handoff_rate_per_ue_min` |
| Coverage | &gt; 95% | SINR ≥ threshold | `avg_coverage_ratio` |
| Recovery time | &lt; 60 s | failure → 95% coverage | `recovery_time_sec` |
| UAV energy | Minimize | `UVNode.battery_remaining_min` | (per-node, future) |

### 12.2 Interpreting results

- **`recovery_time_sec: -1`** — Coverage never reached 95% after failure  
- **`cache_hit_ratio: 0`** — Few requests at UV nodes (UAV still deploying or UEs not associated to UV)  
- **High `handoff_rate`** — Reduce mobility, increase hysteresis, or lengthen cooldown  

---

## 13. Channel & Energy Models

### 13.1 Path loss (all links)

Free-space path loss (dB):

```
PL = 20·log10(d) + 20·log10(f_GHz) + 32.45
```

### 13.2 UAV links (ITU-R M.2135 inspired)

LoS probability (urban):

```
P_LoS = 1 / (1 + a · exp(−b · (θ − a)))
```

where θ = elevation angle (degrees).

Blended path loss:

```
PL = P_LoS · PL_LoS + (1 − P_LoS) · (PL_LoS + 20)
```

### 13.3 Ground links

Rayleigh-style penalty: `PL += 10 · Exp(1)` (random fading).

### 13.4 SINR

```
SINR_dB = P_rx_dBm − N_dBm
P_rx_dBm = P_tx_dBm − PL
```

### 13.5 UAV energy (Zeng et al. simplified)

Hover-dominated power ~150 W + communication 5 W; battery drains `battery_remaining_min` over mission.

---

## 14. API Reference

### 14.1 Entry points

```python
# CLI
python main.py [--scenario a|b|c|d|e] [--plot] [--no-cache]

# Python
from simulation.scenario import load_config
from simulation.engine import SimulationEngine

config = load_config("configs/scenario_a.yaml")
engine = SimulationEngine(config)
results = engine.run()
```

### 14.2 Results dictionary keys

| Key | Type | Description |
|-----|------|-------------|
| `avg_latency_ms` | float | Mean UE latency |
| `p95_latency_ms` | float | 95th percentile latency |
| `avg_cache_hit_ratio` | float | Time-averaged hit ratio |
| `avg_coverage_ratio` | float | Time-averaged coverage |
| `avg_throughput_mbps` | float | Mean system throughput |
| `throughput_ratio_vs_baseline` | float | vs first 30s baseline |
| `recovery_time_sec` | float | Seconds to 95% coverage (−1 if N/A) |
| `cache_hit_ratio` | float | Final cumulative hit ratio |
| `total_handoffs` | int | Total handoff count |
| `handoff_rate_per_ue_min` | float | Normalized handoff rate |
| `load_variance` | float | Final load variance |
| `uv_deployed` | int | UAVs dispatched |
| `scenario` | str | Scenario name from YAML |

### 14.3 Accessing time series

```python
engine = SimulationEngine(config)
engine.run()
for snap in engine.qos_monitor.history:
    print(snap.sim_time, snap.avg_latency_ms, snap.coverage_ratio)
```

---

## 15. Testing

### 15.1 Run all tests

```powershell
python -m pytest tests/ -v
```

### 15.2 Test coverage

| File | Tests |
|------|-------|
| `test_network.py` | Position, LoS, association, BS failure, SINR distance |
| `test_cache.py` | LRU eviction, edge manager hit ratio, Zipf sampling |
| `test_load_balancer.py` | Node selection, orphan balancing |
| `test_simulation.py` | Short engine run, failure trigger |

### 15.3 Add a new test

Place files in `tests/` with prefix `test_`. Use fixtures from `test_simulation.py` for config loading.

---

## 16. Extending the Project

### 16.1 Add a new scenario

1. Create `configs/scenario_f.yaml`:
   ```yaml
   extends: default.yaml
   scenario:
     name: scenario_f_custom
   failures:
     events:
       - type: bs_failure
         time_sec: 100
         node_id: 1
   ```
2. Register in `main.py` `SCENARIOS` dict (optional shortcut).
3. Run: `python main.py --config configs/scenario_f.yaml`

### 16.2 Switch load balancer to Lyapunov

In `simulation/engine.py`:

```python
from algorithms.lyapunov import LyapunovLoadBalancer

self.load_balancer = LyapunovLoadBalancer(
    V=lb_cfg.get("lyapunov_V", 10.0),
    max_load_ratio=lb_cfg.get("max_load_ratio", 0.85),
)
```

### 16.3 Change cache policy

In `configs/default.yaml`:

```yaml
caching:
  policy: zipf   # or lfu
  zipf_alpha: 1.5
```

### 16.4 Add React dashboard (planned)

1. Stream `QoSSnapshot` over WebSocket from a thin Flask/FastAPI wrapper.  
2. React + Recharts for live latency, coverage, cache hits.  

### 16.5 Integrate NS-3 (optional)

Export association decisions and UV positions from this simulator as mobility/attachment traces for packet-level validation in NS-3.

---

## 17. Research References

| Topic | Reference |
|-------|-----------|
| UAV MEC | "UAV-Enabled Mobile Edge Computing", IEEE Trans. Wireless Commun. |
| Proactive caching | "Proactive Caching in 5G Small Cell Networks", IEEE JSAC |
| Lyapunov optimization | Neely, "Lyapunov Optimization for Dynamic Resource Allocation" |
| UAV channel | ITU-R M.2135 (LoS/NLoS probability) |
| UAV energy | Zeng et al., 2019 (rotary-wing power model) |
| Content popularity | Zipf distribution, α ≈ 0.8–1.5 in mobile networks |

Citations are noted in source file docstrings (`core/network.py`, `algorithms/lyapunov.py`, etc.).

---

## 18. Troubleshooting

### `ModuleNotFoundError: No module named 'core'`

Run from project root:

```powershell
cd c:\Users\johnj\Desktop\loadbalancing
python main.py
```

Or set `PYTHONPATH`:

```powershell
$env:PYTHONPATH = "c:\Users\johnj\Desktop\loadbalancing"
```

### `pip` / `python` not found

Use `py -3` on Windows:

```powershell
py -3 -m pip install -r requirements.txt
py -3 main.py --scenario a
```

### PowerShell `&&` error

Use semicolons instead:

```powershell
cd c:\Users\johnj\Desktop\loadbalancing; python main.py
```

### Simulation runs but metrics are poor

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| Low coverage | UAV not arrived; BS failures too severe | Increase `uav_coverage_m`, more UAVs |
| Zero cache hits | UEs not on UV nodes | Wait for deploy; increase `request_rate` in engine |
| High handoffs | Aggressive mobility / low cooldown | Increase `handoff_cooldown_sec`, `sinr_hysteresis_db` |
| `recovery_time_sec: -1` | Never hit 95% coverage | Add UVs, reduce failures, tune SINR threshold |

### Tests fail on import

Ensure Python ≥ 3.10 and dependencies installed:

```powershell
pip install -r requirements.txt
python -m pytest tests/ -q
```

### Plots not generated

```powershell
pip install matplotlib
python main.py --scenario a --plot
```

---

## 19. Roadmap

| Feature | Status |
|---------|--------|
| Core topology (BS, UE, UV) | ✅ Done |
| Failure detection | ✅ Done |
| WRR load balancer | ✅ Done |
| LRU / LFU / Zipf cache | ✅ Done |
| UAV deployment & mobility | ✅ Done |
| Lyapunov LB | ✅ Implemented (not default) |
| DRL load balancer | ⬜ Stub only |
| SimPy simulation engine | ✅ Done |
| Scenarios A–E configs | ✅ Done |
| Matplotlib plots | ✅ Done |
| React dashboard | ⬜ Not started |
| NS-3 integration | ⬜ Not started |
| Parameter tuning for target KPIs | ⬜ In progress |

---

## Document History

| Date | Change |
|------|--------|
| 2026-05-16 | Initial comprehensive documentation v1.0 |

---

*For questions or extensions, open the relevant module docstrings or run `python main.py --help`.*
