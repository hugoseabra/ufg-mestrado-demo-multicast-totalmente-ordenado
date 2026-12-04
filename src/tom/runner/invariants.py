"""Invariants of PRD §8. Each takes a RunResult and returns a list of violations."""

from __future__ import annotations

import itertools

from tom.core.packet import MsgKey
from tom.runner.metrics import RunResult, arrivals_differ, converged

VIRGINIA = {1, 2, 3, 4}
OREGON = {5, 6, 7, 8}


def _alive(r: RunResult):
    return [n for n in r.nodes.values() if not n.stopped]


def _sent(r: RunResult) -> dict[int, list[MsgKey]]:
    """Application messages per sender, in send order."""
    out: dict[int, list[MsgKey]] = {}
    for n in r.nodes.values():
        for e in n.events:
            if e.kind == "SEND" and e.packet_kind in ("MSG", "ENTER") and e.node == n.node and e.key is not None:
                out.setdefault(n.node, []).append(e.key)
    return out


def total_order(r: RunResult) -> list[str]:
    """Every running replica delivered the same sequence."""
    alive = _alive(r)
    if not alive:
        return []
    ref = alive[0]
    return [
        f"node {n.node} delivered {n.log} but node {ref.node} delivered {ref.log}"
        for n in alive[1:]
        if n.log != ref.log
    ]


def validity(r: RunResult) -> list[str]:
    """Without failures, every message sent was delivered by every replica."""
    sent = {k for ks in _sent(r).values() for k in ks}
    out = []
    for n in _alive(r):
        missing = sorted(sent - set(n.log))
        if missing:
            out.append(f"node {n.node} never delivered {missing}")
    return out


def integrity(r: RunResult) -> list[str]:
    """No message delivered twice, and nothing delivered that was never sent."""
    sent = {k for ks in _sent(r).values() for k in ks}
    out = []
    for n in r.nodes.values():
        seen = set()
        for k in n.log:
            if k in seen:
                out.append(f"node {n.node} delivered {k} twice")
            seen.add(k)
            if k not in sent:
                out.append(f"node {n.node} delivered {k}, which was never sent")
    return out


def fifo_per_sender(r: RunResult) -> list[str]:
    """Messages from one sender are delivered in the order they were sent."""
    order = {k: i for ks in _sent(r).values() for i, k in enumerate(ks)}
    out = []
    for n in r.nodes.values():
        last: dict[int, int] = {}
        for k in n.log:
            i = order.get(k)
            if i is None:
                continue
            if i < last.get(k[1], -1):
                out.append(f"node {n.node} delivered {k} after a later message from sender {k[1]}")
            last[k[1]] = max(i, last.get(k[1], -1))
    return out


def ts_order(r: RunResult) -> list[str]:
    """Each delivery log is sorted by ``(ts, id)``."""
    return [f"node {n.node} log not sorted by (ts, id): {n.log}" for n in r.nodes.values() if n.log != sorted(n.log)]


def convergence(r: RunResult) -> list[str]:
    """Final balances of the running replicas are equal."""
    balances = {n.node: n.balance for n in _alive(r)}
    if len(set(balances.values())) > 1:
        return [f"balances differ: {balances}"]
    return []


def prefix_consistency(r: RunResult) -> list[str]:
    """Under failure (X5): every log is a prefix of the longest log."""
    longest = max((n.log for n in r.nodes.values()), key=len, default=[])
    return [
        f"node {n.node} log {n.log} is not a prefix of {longest}"
        for n in r.nodes.values()
        if n.log != longest[: len(n.log)]
    ]


def _cs_intervals(r: RunResult):
    out = []
    for n in r.nodes.values():
        enter = None
        for e in n.events:
            if e.kind == "CS_ENTER":
                enter = e
            elif e.kind == "CS_EXIT" and enter is not None:
                out.append((enter.wall, e.wall, n.node, enter.key))
                enter = None
    return sorted(out)


def mutex_safety(r: RunResult) -> list[str]:
    """Never two processes in the critical section at the same time (E2)."""
    iv = _cs_intervals(r)
    return [
        f"nodes {a[2]} and {b[2]} were in the critical section together"
        for a, b in itertools.pairwise(iv)
        if b[0] < a[1]
    ]


def mutex_order(r: RunResult) -> list[str]:
    """Critical-section entries follow ``(clock, procID)`` order (E2)."""
    keys = [x[3] for x in _cs_intervals(r)]
    return [] if keys == sorted(keys) else [f"entries not in (clock, procID) order: {keys}"]


TOM_INVARIANTS = {
    "total_order": total_order,
    "validity": validity,
    "integrity": integrity,
    "fifo_per_sender": fifo_per_sender,
    "ts_order": ts_order,
    "convergence": convergence,
}
ALL = {
    **TOM_INVARIANTS,
    "prefix_consistency": prefix_consistency,
    "mutex_safety": mutex_safety,
    "mutex_order": mutex_order,
}


def check_tom(r: RunResult) -> list[str]:
    """Runs the six invariants every tom run must satisfy (PRD §8)."""
    return [v for f in TOM_INVARIANTS.values() for v in f(r)]


def _region_nodes(r: RunResult, name: str) -> list[int]:
    if name == "virginia":
        return [n for n in r.nodes if n in VIRGINIA]
    if name == "oregon":
        return [n for n in r.nodes if n in OREGON]
    return [int(name)]


def check_expect(sc, mode: str, r: RunResult) -> list[str]:
    """Compares a run with the scenario's expect block for that mode."""
    from tom.runner.metrics import latency_ms

    exp = dict(sc.expect.get(mode, {}))
    out: list[str] = []
    names = exp.pop("invariants", list(TOM_INVARIANTS) if mode == "tom" else [])
    for name in names:
        out += ALL[name](r)
    for name in exp.pop("violated", []):
        if not ALL[name](r):
            out.append(f"expected a {name} violation, found none")
    if "converge" in exp:
        want = exp.pop("converge")
        if converged(r) != want:
            out.append(f"expected converge={want}")
    for region, value in exp.pop("balances", {}).items():
        for n in _region_nodes(r, str(region)):
            if str(r.nodes[n].balance) != str(value):
                out.append(f"node {n}: balance {r.nodes[n].balance}, expected {value}")
    if "first_delivered_sender" in exp:
        want = exp.pop("first_delivered_sender")
        out += [
            f"node {n.node} first delivered {n.log[:1]}" for n in r.nodes.values() if not n.log or n.log[0][1] != want
        ]
    if "timestamps" in exp:
        want = exp.pop("timestamps")
        got = sorted(e.clock for n in r.nodes.values() for e in n.events if e.kind == "SEND")
        if got != want:
            out.append(f"timestamps {got}, expected {want}")
    if "fifo_held_min" in exp:
        want = exp.pop("fifo_held_min")
        total = sum(n.fifo_held for n in r.nodes.values())
        if total < want:
            out.append(f"fifo_held {total} < {want}")
    if "arrival_order_differs" in exp:
        want = exp.pop("arrival_order_differs")
        if arrivals_differ(r) != want:
            out.append(f"expected arrival_order_differs={want}")
    for region, sender_order in exp.pop("arrival_first", {}).items():
        for n in _region_nodes(r, str(region)):
            seen = [k[1] for k in r.nodes[n].arrivals if k[1] in sender_order]
            first = list(dict.fromkeys(seen))
            if first[: len(sender_order)] != list(sender_order):
                out.append(f"node {n}: first arrivals by sender {first}, expected {sender_order}")
    if exp.pop("blocked_after_failure", False):
        t_fail = r.meta.get("t0", 0.0) + min(f.at_ms for f in sc.failures) / 1000.0
        late_keys = {
            e.key
            for nr in r.nodes.values()
            for e in nr.events
            if e.kind == "SEND" and e.packet_kind == "MSG" and e.wall >= t_fail and e.key is not None
        }
        for nr in r.nodes.values():
            hit = late_keys & set(nr.log)
            if hit:
                out.append(f"node {nr.node} delivered {sorted(hit)} after the failure")
        if not late_keys:
            out.append("no message was sent after the failure")
    for item in exp.pop("latency_ms", []):
        origin = r.nodes[item["from"]]
        key = next(k for k in origin.log if k[1] == item["from"])
        got_ms = latency_ms(r, key, item["at"])
        if abs(got_ms - item["ms"]) > item.get("tol", 5):
            out.append(f"latency {item['from']}->{item['at']} = {got_ms:.1f} ms, expected ~{item['ms']}")
    for item in exp.pop("latency_ratio", []):
        # Relations instead of absolute ms: they hold for the simulator and for any real network.
        origin = r.nodes[item["from"]]
        key = next(k for k in origin.log if k[1] == item["from"])
        ratio = latency_ms(r, key, item["at"]) / latency_ms(r, key, item["over_at"])
        if not item.get("min", 0.0) <= ratio <= item.get("max", float("inf")):
            out.append(
                f"latency {item['from']}->{item['at']} / {item['from']}->{item['over_at']} = {ratio:.2f}, "
                f"expected in [{item.get('min', 0.0)}, {item.get('max', 'inf')}]"
            )
    for k in exp:
        out.append(f"unknown expect key {k!r}")
    return out
