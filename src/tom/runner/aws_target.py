"""Runs a scenario on real nodes through their control API (EC2, or local processes in tests)."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path

import httpx
import yaml

from tom.core.events import Event
from tom.runner.metrics import NodeResult, RunResult, arrivals_differ
from tom.runner.scenario import NetSpec, Scenario

log = logging.getLogger("tom.runner")
CONTROL_PORT = 7100
MAX_DISORDER_TRIES = 5


class RemoteError(RuntimeError):
    """A node could not be reset, verified or scheduled; nothing was run."""

    pass


def load_inventory(path: str | Path) -> dict[int, str]:
    """Ansible YAML inventory written by Terraform -> {node_id: host}."""
    data = yaml.safe_load(Path(path).read_text())
    hosts = data["all"]["children"]["nodes"]["hosts"]
    return {int(h["node_id"]): str(h["ansible_host"]) for h in hosts.values()}


def _base(addr: str) -> str:
    return f"http://{addr}" if ":" in addr else f"http://{addr}:{CONTROL_PORT}"


def verify_clean(states: dict[int, dict], initial_clocks: dict[int, int]) -> None:
    """Review Focus #3: every node must be at its initial clock with an empty queue."""
    dirty = [
        f"node {n}: clock={s['clock']} queue={len(s['queue'])}"
        for n, s in states.items()
        if s["clock"] != initial_clocks.get(n, 0) or s["queue"]
    ]
    if dirty:
        raise RemoteError("nodes did not reset cleanly: " + "; ".join(dirty))


def _shaper_for(sc: Scenario, injection: bool, fallback_seed: int | None = None) -> dict:
    if not injection:
        return {"enabled": False}
    net = sc.network or NetSpec(seed=fallback_seed or 0, jitter_ms=20.0)
    return {
        "enabled": True,
        "seed": net.seed,
        "jitter_ms": net.jitter_ms,
        "reorder": net.reorder,
        "overrides": {f"{a}->{b}": ms for (a, b), ms in net.overrides.items()},
    }


def http_halt_hook(inventory: dict[int, str]) -> Callable[[int, str], None]:
    """X5 on EC2: crash-stop a node through its control API (POST /halt)."""

    def hook(node: int, action: str) -> None:
        if action != "stop":
            raise RemoteError(f"unsupported failure action {action!r}")
        httpx.post(_base(inventory[node]) + "/halt", timeout=5.0).raise_for_status()

    return hook


def _reset_and_verify(
    http: httpx.Client, sc: Scenario, mode: str, inventory: dict[int, str], implicit_ack: bool, shaper: dict
) -> None:
    for n in sc.members:
        body = {
            "mode": mode,
            "fifo": sc.fifo,
            "implicit_ack": implicit_ack,
            "initial_clock": sc.initial_clocks.get(n, 0),
            "app": sc.app,
            "shaper": shaper,
        }
        try:
            http.post(_base(inventory[n]) + "/reset", json=body).raise_for_status()
        except httpx.HTTPError as e:
            raise RemoteError(f"reset failed on node {n}: {e}") from e
    states = {n: http.get(_base(inventory[n]) + "/state").json() for n in sc.members}
    verify_clean(states, sc.initial_clocks)


def _schedule_all(http: httpx.Client, sc: Scenario, inventory: dict[int, str], t0: float) -> None:
    for op in sc.workload:
        r = http.post(
            _base(inventory[op.node]) + "/schedule", json={"at_wall": t0 + op.at_ms / 1000.0, "payload": op.payload}
        )
        if r.status_code != 202:
            raise RemoteError(f"node {op.node} refused schedule: {r.status_code} {r.text}")


def _wait_idle(
    http: httpx.Client,
    sc: Scenario,
    inventory: dict[int, str],
    t0: float,
    idle_s: float,
    cap_s: float,
    failure_hook: Callable[[int, str], None] | None,
) -> None:
    """Fires scheduled failures (X5) and returns once no node produced events for idle_s."""
    last_op = t0 + max((o.at_ms for o in sc.workload), default=0) / 1000.0
    pending_failures = sorted(sc.failures, key=lambda f: f.at_ms)
    counts = dict.fromkeys(sc.members, 0)
    last_change = time.time()
    deadline = time.time() + cap_s
    while time.time() < deadline:
        now = time.time()
        while pending_failures and now >= t0 + pending_failures[0].at_ms / 1000.0:
            f = pending_failures.pop(0)
            if failure_hook is None:
                raise RemoteError("scenario has failures but no failure_hook was given")
            failure_hook(f.node, f.action)
        for n in sc.members:
            try:
                c = len(http.get(_base(inventory[n]) + "/events", params={"since": counts[n]}).json())
            except httpx.HTTPError:
                c = 0  # a stopped node does not answer
            if c:
                counts[n] += c
                last_change = now
        if now > last_op and not pending_failures and now - last_change >= idle_s:
            return
        time.sleep(0.25)


def _collect(http: httpx.Client, sc: Scenario, inventory: dict[int, str]) -> tuple[dict[int, NodeResult], int]:
    nodes: dict[int, NodeResult] = {}
    packets = 0
    stopped = {f.node for f in sc.failures}
    for n in sc.members:
        try:
            s = http.get(_base(inventory[n]) + "/state").json()
            ev = [Event.from_dict(e) for e in http.get(_base(inventory[n]) + "/events").json()]
        except httpx.HTTPError:
            s, ev = {"arrivals": [], "log": [], "balance": None, "log_hash": ""}, []
        packets += s.get("packets", 0)
        nodes[n] = NodeResult(
            node=n,
            arrivals=[tuple(k) for k in s["arrivals"]],
            log=[tuple(k[:2]) for k in s["log"]],
            balance=Decimal(s["balance"]) if s.get("balance") is not None else None,
            log_hash=s["log_hash"],
            events=ev,
            max_queue=s.get("max_queue", 0),
            fifo_held=s.get("fifo_held", 0),
            stopped=n in stopped,
        )
    return nodes, packets


def run_remote(
    sc: Scenario,
    mode: str,
    inventory: dict[int, str],
    implicit_ack: bool = False,
    injection: bool | None = None,
    lead_s: float = 2.0,
    idle_s: float = 5.0,
    cap_s: float = 120.0,
    failure_hook: Callable[[int, str], None] | None = None,
) -> RunResult:
    """Reset + verify every node -> schedule each op at t0 + at_ms -> wait until idle -> collect."""
    missing = [m for m in sc.members if m not in inventory]
    if missing:
        raise RemoteError(f"inventory lacks nodes {missing}")
    injection = sc.aws_injection if injection is None else injection
    with httpx.Client(timeout=5.0) as http:
        _reset_and_verify(http, sc, mode, inventory, implicit_ack, _shaper_for(sc, injection))
        t0 = time.time() + lead_s
        _schedule_all(http, sc, inventory, t0)
        _wait_idle(http, sc, inventory, t0, idle_s, cap_s, failure_hook)
        nodes, packets = _collect(http, sc, inventory)
    meta = {"scenario": sc.id, "implicit_ack": implicit_ack, "injection": injection, "target": "aws", "t0": t0}
    return RunResult(nodes=nodes, packets=packets, mode=mode, multicasts=len(sc.workload), meta=meta)


def run_naive_with_disorder(sc: Scenario, inventory: dict[int, str], **kw) -> RunResult:
    """Runs naive so that its disorder is reproducible (design §7).

    Repeats until arrival orders differ (max 5 tries), else falls back to link injection with
    a fixed seed. Scenarios without an ``arrival_order_differs`` expectation (I1) run once.
    """
    if not sc.expect.get("naive", {}).get("arrival_order_differs"):
        return run_remote(sc, "naive", inventory, **kw)
    for attempt in range(1, MAX_DISORDER_TRIES + 1):
        r = run_remote(sc, "naive", inventory, **kw)
        r.meta["attempt"] = attempt
        if arrivals_differ(r):
            return r
        log.warning("%s naive attempt %d: arrival orders coincided, repeating", sc.id, attempt)
    log.warning(
        "%s: no disorder after %d tries; falling back to link injection with a fixed seed", sc.id, MAX_DISORDER_TRIES
    )
    r = run_remote(sc, "naive", inventory, injection=True, **kw)
    r.meta["fallback_injection"] = True
    return r
