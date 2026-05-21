# UV-Assisted Edge Caching with Dynamic Load Balancing

A Python simulation framework for **disaster-resilient wireless networks** where UAVs/UGVs act as mobile edge nodes to restore coverage, balance load, and cache popular content when base stations fail.

## Quick Start

```powershell
cd c:\Users\johnj\Desktop\loadbalancing
pip install -r requirements.txt
python main.py --scenario a
python -m pytest tests/ -v
```

## Documentation

| Document | Description |
|----------|-------------|
| **[Full Documentation](docs/DOCUMENTATION.md)** | Complete guide: architecture, modules, configs, scenarios, algorithms, metrics, API reference, troubleshooting |
| [configs/default.yaml](configs/default.yaml) | Default parameters |
| [main.py](main.py) | CLI entry point |

## Project Layout

```
loadbalancing/
├── core/              # Network entities and control modules
├── simulation/        # SimPy engine and scenarios
├── algorithms/        # Load balancing & cache policies
├── configs/           # YAML scenario definitions
├── tests/             # Unit and integration tests
├── results/           # Simulation output (JSON, plots)
├── docs/              # Documentation
└── main.py            # Run simulations from CLI
```

## Scenarios

| ID | Command | Description |
|----|---------|-------------|
| A | `python main.py --scenario a` | Single BS failure, 1 UAV |
| B | `python main.py --scenario b` | 50% BS mass failure |
| C | `python main.py --scenario c` | Progressive failures over 10 min |
| D | `python main.py --scenario d` | High-mobility evacuees |
| E | `python main.py --compare-cache` | Cache on vs off comparison |

## License

Academic / research use. See [docs/DOCUMENTATION.md](docs/DOCUMENTATION.md) for research references.
