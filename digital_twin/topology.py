import yaml
from pathlib import Path
from typing import Any, Dict

def load_topology(path: str = "topology.yaml") -> Dict[str, Any]:
    """
    Load the virtual network topology YAML.

    `path` is interpreted relative to the repo root (current working directory).
    """
    # Default to the correct relative path from project root
    if path == "topology.yaml":
        path = "digital_twin/topology.yaml"
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Topology file not found: {p.resolve()}")

    with p.open("r", encoding="utf-8") as f:
        topo = yaml.safe_load(f)

    if not isinstance(topo, dict) or "zones" not in topo or "assets" not in topo:
        raise ValueError("Invalid topology.yaml: expected keys like 'zones' and 'assets'.")

    return topo
