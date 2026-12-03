"""Run results and metrics shared by the simulator and the AWS runner."""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from tom.core.events import Event
from tom.core.packet import MsgKey


@dataclass
class NodeResult:
    node: int
    arrivals: list[MsgKey]
    log: list[MsgKey]
    balance: Decimal | None
    log_hash: str
    events: list[Event]
    max_queue: int
    fifo_held: int
    stopped: bool = False


@dataclass
class RunResult:
    nodes: dict[int, NodeResult]
    packets: int
    mode: str
    multicasts: int = 0
    meta: dict = field(default_factory=dict)
