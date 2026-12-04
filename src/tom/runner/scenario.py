"""Scenario YAML format (PRD §7, "Formato de um cenário")."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

TOPOLOGIES = {"intra": [1, 2, 3, 4], "four": [1, 2, 3, 4], "inter": [1, 2, 3, 4, 5, 6, 7, 8]}


@dataclass(frozen=True)
class Op:
    """One application operation fired by ``node`` at ``at_ms`` after the run starts."""

    at_ms: float
    node: int
    payload: dict


@dataclass
class NetSpec:
    """Simulated network (and AWS injection) settings of a scenario."""

    seed: int = 0
    jitter_ms: float = 0.0
    reorder: bool = False
    overrides: dict[tuple[int, int], float] = field(default_factory=dict)
    first_packet_delay: dict[tuple[int, int], float] = field(default_factory=dict)


@dataclass(frozen=True)
class Failure:
    """A node that stops at ``at_ms`` (X5)."""

    at_ms: float
    node: int
    action: str = "stop"


@dataclass
class Scenario:
    """A scenario of the catalog (PRD §7), loaded from ``scenarios/<id>.yaml``."""

    id: str
    title: str
    topology: str
    modes: list[str]
    fifo: bool = True
    implicit_ack: list[bool] = field(default_factory=lambda: [False])
    app: str = "account"
    initial_clocks: dict[int, int] = field(default_factory=dict)
    workload: list[Op] = field(default_factory=list)
    network: NetSpec | None = None
    aws_injection: bool = False
    failures: list[Failure] = field(default_factory=list)
    expect: dict = field(default_factory=dict)
    book: str = ""

    @property
    def members(self) -> list[int]:
        """Node ids of the scenario's topology."""
        return TOPOLOGIES[self.topology]


def _payload(op: dict) -> dict:
    op = dict(op)
    kind = op.pop("type")
    return {"op": kind, **{k: str(v) for k, v in op.items()}}


def _burst(spec: dict, members: list[int]) -> list[Op]:
    nodes = spec.get("nodes", members)
    ops = spec["ops"]
    out = []
    for i in range(spec["count"]):
        for n in nodes:
            out.append(
                Op(spec.get("start_ms", 0) + i * spec.get("interval_ms", 0.0), n, _payload(ops[(i + n) % len(ops)]))
            )
    return out


def load_scenario(path: str | Path) -> Scenario:
    """Reads a scenario YAML, expanding ``burst`` blocks into operations."""
    d = yaml.safe_load(Path(path).read_text())
    topology = d["topology"]
    members = TOPOLOGIES[topology]
    workload = [Op(float(w["at_ms"]), int(w["node"]), _payload(w["op"])) for w in d.get("workload", [])]
    if "burst" in d:
        workload += _burst(d["burst"], members)
    net = None
    if "network" in d:
        n = d["network"]
        net = NetSpec(
            seed=int(n.get("seed", 0)),
            jitter_ms=float(n.get("jitter_ms", 0.0)),
            reorder=bool(n.get("reorder", False)),
            overrides={(int(o["src"]), int(o["dst"])): float(o["ms"]) for o in n.get("overrides", [])},
            first_packet_delay={
                (int(o["src"]), int(o["dst"])): float(o["ms"]) for o in n.get("first_packet_delay", [])
            },
        )
    implicit = d.get("implicit_ack", [False])
    return Scenario(
        id=d["id"],
        title=d["title"],
        topology=topology,
        modes=list(d.get("modes", ["naive", "tom"])),
        fifo=bool(d.get("fifo", True)),
        implicit_ack=implicit if isinstance(implicit, list) else [bool(implicit)],
        app=d.get("app", "account"),
        initial_clocks={int(k): int(v) for k, v in (d.get("initial_clocks") or {}).items()},
        workload=sorted(workload, key=lambda o: (o.at_ms, o.node)),
        network=net,
        aws_injection=bool(d.get("aws_injection", False)),
        failures=[Failure(float(f["at_ms"]), int(f["node"]), f.get("action", "stop")) for f in d.get("failures", [])],
        expect=d.get("expect", {}),
        book=d.get("book", ""),
    )
