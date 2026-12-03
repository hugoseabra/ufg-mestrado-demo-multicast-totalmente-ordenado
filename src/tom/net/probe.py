"""Latency probe (Task 17): TCP connect RTT from this node to each peer's protocol port.

On each node:  python -m tom.net.probe measure --config /etc/tom/node.yaml --count 50 --out row.json
Merge rows:    python -m tom.net.probe merge row-*.json --out docs/resultados/latency-matrix.json
One-way latency is estimated as p50(RTT) / 2."""

from __future__ import annotations

import argparse
import json
import socket
import statistics
import time
from pathlib import Path


def build_matrix(rtts: dict[tuple[int, int], list[float]]) -> dict:
    return {
        "method": "p50 of TCP connect RTT / 2",
        "samples": max((len(v) for v in rtts.values()), default=0),
        "one_way_ms": {f"{a}->{b}": round(statistics.median(v) / 2.0, 3) for (a, b), v in sorted(rtts.items())},
    }


def write_matrix(matrix: dict, path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(matrix, indent=1, sort_keys=True))


def measure(config_path: str, count: int) -> dict[str, list[float]]:
    from tom.node.config import NodeConfig

    cfg = NodeConfig.load(config_path)
    out = {}
    for peer in cfg.peers:
        host, port = cfg.peer_address(peer)
        samples = []
        for _ in range(count):
            t = time.perf_counter()
            with socket.create_connection((host, port), timeout=3):
                samples.append((time.perf_counter() - t) * 1000.0)
            time.sleep(0.02)
        out[f"{cfg.node_id}->{peer}"] = samples
    return out


def main() -> None:
    ap = argparse.ArgumentParser(prog="tom-probe")
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("measure")
    m.add_argument("--config", default="/etc/tom/node.yaml")
    m.add_argument("--count", type=int, default=50)
    m.add_argument("--out", required=True)
    g = sub.add_parser("merge")
    g.add_argument("rows", nargs="+")
    g.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.cmd == "measure":
        Path(a.out).write_text(json.dumps({"rtts": measure(a.config, a.count)}))
    else:
        rtts = {}
        for row in a.rows:
            for k, v in json.loads(Path(row).read_text())["rtts"].items():
                s, d = k.split("->")
                rtts[(int(s), int(d))] = v
        write_matrix(build_matrix(rtts), a.out)


if __name__ == "__main__":
    main()
