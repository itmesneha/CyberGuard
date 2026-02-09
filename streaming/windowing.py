# streaming/windowing.py
import pandas as pd
from pathlib import Path
from collections import defaultdict
from typing import Dict, Any, List, Tuple

class WindowBuffer:
    def __init__(self, out_dir="runtime/windows", max_rows=500):
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.max_rows = max_rows
        self.buffers: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
        self.counter = 0

    def add(self, event: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Returns a list of flush outputs (could be empty)."""
        key = (event["dst_zone"], event["dst_asset"])
        self.buffers[key].append(event)

        flushed = []
        if len(self.buffers[key]) >= self.max_rows:
            flushed.append(self.flush(key))
        return flushed

    def flush(self, key: Tuple[str, str]) -> Dict[str, Any]:
        zone, asset = key
        events = self.buffers[key]
        self.buffers[key] = []

        # Convert to dataframe of *features* (what DriftCatcher expects)
        df = pd.DataFrame([e["features"] for e in events])
        self.counter += 1
        path = self.out_dir / f"window_{self.counter}_{zone}_{asset}.csv"
        df.to_csv(path, index=False)

        return {"zone": zone, "asset": asset, "csv_path": str(path), "n_rows": len(df)}
