"""Run results and metrics shared by the simulator and the AWS runner."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from tom.core.events import Event
from tom.core.packet import MsgKey


@dataclass
class NodeResult:
    """What one replica ended with: arrival order, delivery log, balance, events, counters."""

    node: int
    arrivals: list[MsgKey]
    log: list[MsgKey]
    balance: Decimal | None
    log_hash: str
    events: list[Event]
    max_queue: int
    fifo_held: int
    stopped: bool = False
    queue: list[dict] = field(default_factory=list)  # hold-back queue left at the end (X5: stuck messages)


@dataclass
class RunResult:
    """Every replica's result plus packet and multicast counts for one run."""

    nodes: dict[int, NodeResult]
    packets: int
    mode: str
    multicasts: int = 0
    meta: dict = field(default_factory=dict)


# -- metrics (PRD §8) -----------------------------------------------------------------
def _send_walls(result: RunResult) -> dict[MsgKey, float]:
    out = {}
    for n in result.nodes.values():
        for e in n.events:
            if e.kind == "SEND" and e.packet_kind in ("MSG", "ENTER") and e.key is not None:
                out[e.key] = e.wall
    return out


def _deliver_walls(node: NodeResult) -> dict[MsgKey, float]:
    return {e.key: e.wall for e in node.events if e.kind == "DELIVERED" and e.key is not None}


def latency_ms(result: RunResult, key: MsgKey, at_node: int) -> float:
    """Time from the multicast at its origin to its delivery at `at_node`, in ms."""
    sent = _send_walls(result)[key]
    return (_deliver_walls(result.nodes[at_node])[key] - sent) * 1000.0


def _percentile(values: list[float], q: float) -> float:
    if not values:
        return float("nan")
    s = sorted(values)
    idx = min(len(s) - 1, max(0, round(q * (len(s) - 1))))
    return s[idx]


def delivery_latency_ms(result: RunResult, node: int) -> tuple[float, float]:
    """Send -> delivery at the sender itself, p50 and p99 (one machine, no clock sync needed)."""
    sent = _send_walls(result)
    delivered = _deliver_walls(result.nodes[node])
    values = [(delivered[k] - w) * 1000.0 for k, w in sent.items() if k[1] == node and k in delivered]
    return _percentile(values, 0.50), _percentile(values, 0.99)


def packets_per_multicast(result: RunResult) -> float:
    """Packets on the wire per multicast; N·(N−1) expected with explicit ACKs."""
    return result.packets / result.multicasts if result.multicasts else 0.0


def converged(result: RunResult) -> bool:
    """True when every running replica has the same log hash and balance."""
    alive = [n for n in result.nodes.values() if not n.stopped]
    return len({n.log_hash for n in alive}) <= 1 and len({n.balance for n in alive}) <= 1


def divergence(results: list[RunResult]) -> float:
    """Fraction of runs that did not converge (hypothesis 1)."""
    return sum(0 if converged(r) else 1 for r in results) / len(results) if results else 0.0


def arrivals_differ(result: RunResult) -> bool:
    """True when replicas received the messages in different orders."""
    seqs = [tuple(n.arrivals) for n in result.nodes.values() if not n.stopped]
    return len(set(seqs)) > 1
