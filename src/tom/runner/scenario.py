"""Scenario YAML format (PRD §7, "Formato de um cenário")."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from tom.linkmap import LinkMap

TOPOLOGIES = {"intra": [1, 2, 3, 4], "four": [1, 2, 3, 4], "inter": [1, 2, 3, 4, 5, 6, 7, 8]}


@dataclass(frozen=True)
class Op:
    """One application operation fired by ``node`` at ``at_ms`` after the run starts."""

    at_ms: float
    node: int
    payload: dict


@dataclass(frozen=True)
class Failure:
    """A node that stops at ``at_ms`` (X5)."""

    at_ms: float
    node: int
    action: str = "stop"


class NetSpec(BaseModel):
    """Simulated network (and AWS injection) settings of a scenario."""

    model_config = ConfigDict(extra="forbid")

    seed: int = 0
    jitter_ms: float = 0.0
    reorder: bool = False
    overrides: LinkMap = Field(default_factory=dict)
    first_packet_delay: LinkMap = Field(default_factory=dict)


class Scenario(BaseModel):
    """A scenario of the catalog (PRD §7), loaded from ``scenarios/<id>.yaml``.

    Unknown keys are rejected, so a typo in a YAML file fails loudly instead of being ignored.
    """

    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    topology: Literal["intra", "four", "inter"]
    modes: list[Literal["naive", "tom"]]
    fifo: bool = True
    implicit_ack: list[bool] = Field(default_factory=lambda: [False])
    app: Literal["account", "mutex"] = "account"
    initial_clocks: dict[int, int] = Field(default_factory=dict)
    workload: list[Op] = Field(default_factory=list)
    network: NetSpec | None = None
    aws_injection: bool = False
    failures: list[Failure] = Field(default_factory=list)
    expect: dict = Field(default_factory=dict)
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
    """Reads and validates a scenario YAML, expanding ``workload`` and ``burst`` into operations."""
    d = dict(yaml.safe_load(Path(path).read_text()))
    raw_workload = d.pop("workload", None) or []
    burst = d.pop("burst", None)
    implicit = d.get("implicit_ack", [False])
    if not isinstance(implicit, list):
        d["implicit_ack"] = [bool(implicit)]
    sc = Scenario.model_validate(d)
    workload = [Op(float(w["at_ms"]), int(w["node"]), _payload(w["op"])) for w in raw_workload]
    if burst:
        workload += _burst(burst, sc.members)
    sc.workload = sorted(workload, key=lambda o: (o.at_ms, o.node))
    return sc
