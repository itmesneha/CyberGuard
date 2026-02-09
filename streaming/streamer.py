# digital_twin/topology.py
import yaml
import random

def load_topology(path="../digital_twin/topology.yaml"):
    with open(path, "r") as f:
        topo = yaml.safe_load(f)
    return topo

def normalize_attack_family(label: str) -> str:
    l = str(label).strip().lower()
    if l == "benign":
        return "benign"
    if "portscan" in l:
        return "portscan"
    if "ddos" in l:
        return "ddos"
    if "dos" in l:
        return "dos"
    if "bruteforce" in l or "brute force" in l:
        return "bruteforce"
    if "web attack" in l or "xss" in l or "sql" in l:
        return "webattack"
    if "infiltration" in l:
        return "infiltration"
    if "bot" in l:
        return "botnet"
    return "attack"


def choose_destination(topo: dict, attack_family: str) -> tuple[str, str]:
    # returns (dst_zone, dst_asset_name)
    if attack_family in {"portscan", "webattack", "bruteforce"}:
        zone = "dmz"
        asset = topo["mapping"]["hash_to_asset"]["dmz_default_asset"]
        return zone, asset

    if attack_family in {"infiltration", "botnet", "ddos", "dos"}:
        zone = "internal"
        asset = topo["mapping"]["hash_to_asset"]["internal_default_asset"]
        return zone, asset

    # benign / unknown: mostly dmz, some internal
    zone = "dmz" if random.random() < 0.8 else "internal"
    asset = topo["mapping"]["hash_to_asset"]["dmz_default_asset"] if zone == "dmz" else topo["mapping"]["hash_to_asset"]["internal_default_asset"]
    return zone, asset

def synthesize_ips(topo: dict, dst_asset_name: str, src_zone_hint: str) -> tuple[str, str]:
    dst_ip = topo["assets"][dst_asset_name]["ip"]

    # external attacker vs internal source
    if src_zone_hint == "external":
        # generate some public-ish looking IP
        src_ip = f"203.0.113.{random.randint(1, 254)}"  # TEST-NET-3 range
    else:
        # internal client IP
        src_ip = f"10.0.0.{random.randint(10, 200)}"

    return src_ip, dst_ip

# streaming/streamer.py
import pandas as pd
import time
from typing import Iterator, Dict, Any

def stream_cicids(csv_path: str, topo: dict, speed_rows_per_sec: float = 50.0, chunk_size: int = 2000) -> Iterator[Dict[str, Any]]:
    sleep_s = 1.0 / speed_rows_per_sec if speed_rows_per_sec > 0 else 0

    for chunk in pd.read_csv(csv_path, chunksize=chunk_size):
        # basic cleanup
        chunk.columns = [c.strip() for c in chunk.columns]

        for row_raw in chunk.itertuples(index=False):
            row = row_raw._asdict() 
            label = row.get("Label", "BENIGN")
            attack_family = normalize_attack_family(label)

            dst_zone, dst_asset = choose_destination(topo, attack_family)

            # decide if src is external or internal
            src_zone = "external" if attack_family != "benign" else ("external" if random.random() < 0.2 else "internal")
            src_ip, dst_ip = synthesize_ips(topo, dst_asset, src_zone)

            event = {
                "label": str(label),
                "attack_family": attack_family,
                "src_ip": src_ip,
                "dst_ip": dst_ip,
                "dst_zone": dst_zone,
                "dst_asset": dst_asset,
                "features": row,   # all original numeric fields + Label
            }

            yield event

            if sleep_s > 0:
                time.sleep(sleep_s)


