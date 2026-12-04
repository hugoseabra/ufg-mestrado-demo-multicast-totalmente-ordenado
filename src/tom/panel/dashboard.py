"""Terminal panel (PRD §9).

One column per replica: name, region, Lamport clock, then arrival order (input),
hold-back queue with missing ACKs, FIFO-held packets, delivery order (output)
and balance; verdict in the footer.

    python -m tom.panel.dashboard live --inventory infra/ansible/inventory.yml [--record]
    python -m tom.panel.dashboard replay docs/resultados/<id>/<run>/events.jsonl [--record]
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from rich.console import Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from tom.panel import labels as L
from tom.runner.metrics import RunResult


def _k(key, compact: bool) -> str:
    ts, sender = key[0], key[1]
    return f"{ts}·{sender}" if compact else f"({ts},{sender})"


def _verdict(states: dict[int, dict]) -> str:
    alive = [s for s in states.values() if not s.get("stopped")]
    same = (
        len({tuple(map(tuple, s.get("log", []))) for s in alive}) <= 1 and len({s.get("balance") for s in alive}) <= 1
    )
    return L.CONVERGED if same else L.DIVERGED


def states_from_result(result: RunResult) -> dict[int, dict]:
    """Turns a finished run into the per-node state dicts the panel renders.

    ``held`` is the number of packets the FIFO held back during the run, and ``queue`` what
    was still waiting at the end (empty unless something blocked delivery, as in X5).
    """
    return {
        n: {
            "node": n,
            "clock": max((e.clock for e in r.events), default=0),
            "arrivals": [list(k) for k in r.arrivals],
            "log": [list(k) for k in r.log],
            "queue": list(r.queue),
            "held": r.fifo_held,
            "balance": None if r.balance is None else str(r.balance),
            "stopped": r.stopped,
        }
        for n, r in result.nodes.items()
    }


def render(states: dict[int, dict], verdict: str | None, compact: bool, title: str | None = None):
    """Renders the replica columns and the verdict.

    Args:
        states: ``node -> state`` as returned by ``GET /state``.
        verdict: Forced verdict; computed from logs and balances when None.
        compact: Recording mode: short keys so eight columns fit a full screen.
        title: Optional panel title.
    """
    sep = " " if compact else "\n"
    table = Table(show_header=True, header_style="bold", box=None, pad_edge=False, padding=(0, 1), expand=False)
    table.add_column("", style="dim", no_wrap=True)
    nodes = sorted(states)
    for n in nodes:
        states[n]
        name = L.NODE_NAMES.get(n, str(n))
        head = f"{name}" if compact else f"{name}\n{L.region_of(n)}"
        table.add_column(head, justify="left", overflow="fold", max_width=22 if compact else 28)

    def row(label, fn):
        table.add_row(label, *[fn(states[n]) for n in nodes])

    row(L.CLOCK, lambda s: str(s.get("clock", "")))
    row(L.ARRIVALS, lambda s: sep.join(_k(k, compact) for k in s.get("arrivals", [])) or "—")
    row(
        L.QUEUE,
        lambda s: (
            "\n".join(
                f"{_k(q['key'], compact)} {L.MISSING} {','.join(map(str, q['missing_acks']))}"
                if q.get("missing_acks")
                else _k(q["key"], compact)
                for q in s.get("queue", [])
            )
            or "—"
        ),
    )
    row(L.HELD, lambda s: str(s.get("held", 0)))
    row(L.DELIVERED, lambda s: sep.join(_k(k, compact) for k in s.get("log", [])) or "—")
    if any(states[n].get("balance") is not None for n in nodes):
        row(L.BALANCE, lambda s: Text(str(s.get("balance")), style="bold"))
    verdict = verdict or _verdict(states)
    color = "green" if verdict == L.CONVERGED else "red"
    footer = Text(f"{L.VERDICT}: {verdict}", style=f"bold {color}")
    body = Group(table, footer)
    return body if compact and title is None else Panel(body, title=title, expand=False)


def render_side_by_side(naive: RunResult | None, tom: RunResult | None, compact: bool = False):
    """Renders naive and tom runs one above the other: different inputs, same output."""
    blocks = []
    for result, title in ((naive, L.NAIVE_TITLE), (tom, L.TOM_TITLE)):
        if result is not None:
            blocks.append(render(states_from_result(result), None, compact, title=title))
    return Group(*blocks)


def replay_states(events_path: str | Path):
    """Yields the panel state after each event of a recorded run."""
    states: dict[int, dict] = {}
    queues: dict[int, dict[tuple, set]] = {}
    for line in Path(events_path).read_text().splitlines():
        e = json.loads(line)
        n = e["node"]
        s = states.setdefault(
            n, {"node": n, "clock": 0, "arrivals": [], "log": [], "queue": [], "held": 0, "balance": None}
        )
        q = queues.setdefault(n, {})
        s["clock"] = e["clock"]
        key = tuple(e["key"]) if e.get("key") else None
        if e["packet_kind"] == "MSG" and key is not None:
            arrived = e["kind"] == "RECV" or (e["kind"] == "SEND" and e["node"] == key[1])
            if arrived and list(key) not in s["arrivals"]:
                s["arrivals"].append(list(key))
            if e["kind"] == "QUEUED":
                q[key] = set()
            if e["kind"] == "DELIVERED":
                s["log"].append(list(key))
                q.pop(key, None)
        if e["kind"] == "FIFO_HELD":
            s["held"] += 1
        s["queue"] = [{"key": list(k), "missing_acks": []} for k in sorted(q)]
        yield {k: dict(v) for k, v in states.items()}
    result_file = Path(events_path).with_name("result.json")
    if result_file.exists() and states:
        final = json.loads(result_file.read_text())["nodes"]
        for n, s in states.items():
            s["balance"] = final.get(str(n), {}).get("balance")
        yield {k: dict(v) for k, v in states.items()}


def live(inventory: dict[int, str], interval: float = 0.2, compact: bool = False) -> None:
    """Polls every node's ``/state`` and redraws until interrupted."""
    import httpx
    from rich.live import Live

    from tom.runner.aws_target import _base

    with Live(refresh_per_second=10, screen=False) as view, httpx.Client(timeout=1.0) as http:
        while True:
            states = {}
            for n, addr in inventory.items():
                try:
                    states[n] = http.get(_base(addr) + "/state").json()
                except httpx.HTTPError:
                    states[n] = {"node": n, "stopped": True}
            view.update(render(states, None, compact))
            time.sleep(interval)


def replay(events_path: str | Path, delay: float = 0.15, compact: bool = False) -> None:
    """Replays a recorded ``events.jsonl`` on the panel."""
    from rich.live import Live

    with Live(refresh_per_second=20) as view:
        for states in replay_states(events_path):
            view.update(render(states, None, compact, title=L.REPLAY_TITLE))
            time.sleep(delay)


def main() -> None:
    """Command line entry point (``live`` and ``replay``)."""
    ap = argparse.ArgumentParser(prog="tom-panel")
    sub = ap.add_subparsers(dest="cmd", required=True)
    lv = sub.add_parser("live")
    lv.add_argument("--inventory", required=True)
    lv.add_argument("--record", action="store_true")
    rp = sub.add_parser("replay")
    rp.add_argument("events")
    rp.add_argument("--delay", type=float, default=0.15)
    rp.add_argument("--record", action="store_true")
    a = ap.parse_args()
    if a.cmd == "live":
        from tom.runner.aws_target import load_inventory

        live(load_inventory(a.inventory), compact=a.record)
    else:
        replay(a.events, a.delay, compact=a.record)


if __name__ == "__main__":
    main()
