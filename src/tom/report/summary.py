"""Per-run report: events.jsonl, summary.txt (Portuguese) and spacetime.png (PRD §9)."""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

from tom.panel.labels import MODE_NAMES
from tom.runner import invariants as inv
from tom.runner.metrics import RunResult, converged, delivery_latency_ms, packets_per_multicast


def _verdict(result: RunResult, scenario) -> str:
    """Convergence for the account; whether mutual exclusion held for the mutex (E2)."""
    if scenario.app == "mutex":
        return "exclusão mútua violada" if inv.mutex_safety(result) else "exclusão mútua respeitada"
    return "convergiram" if converged(result) else "divergiram"


def summary_text(result: RunResult, scenario) -> str:
    """Human-readable summary of a run, in Portuguese, ending with the invariant verdict."""
    lines = [
        f"cenário: {scenario.id} — {scenario.title}",
        f"modo: {MODE_NAMES.get(result.mode, result.mode)}"
        + (" (ACK implícito)" if result.meta.get("implicit_ack") else ""),
        f"alvo: {result.meta.get('target', 'sim')}" + (" com injeção" if result.meta.get("injection") else ""),
        f"resultado: {_verdict(result, scenario)}",
        *(
            [f"tentativa: {result.meta['attempt']} (semente {result.meta.get('seed', '-')})"]
            if "attempt" in result.meta
            else []
        ),
        f"pacotes: {result.packets}; multicasts: {result.multicasts}; "
        f"pacotes por multicast: {packets_per_multicast(result):.1f}",
        f"fila máxima: {max((n.max_queue for n in result.nodes.values()), default=0)}",
        f"retidos FIFO: {sum(n.fifo_held for n in result.nodes.values())}",
        "latência de entrega no próprio emissor (ms):",
    ]
    for n in sorted(result.nodes):
        p50, p99 = delivery_latency_ms(result, n)
        if not math.isnan(p50):  # this node sent something
            lines.append(f"  nó {n}: p50 {p50:.1f}  p99 {p99:.1f}")
    lines.append("réplica: saldo | hash do log | entregas")
    for n, r in sorted(result.nodes.items()):
        lines.append(f"  nó {n}: {r.balance} | {r.log_hash[:12]} | {len(r.log)}" + (" (parado)" if r.stopped else ""))
    violations = inv.check_expect(scenario, result.mode, result)
    lines.append("invariantes: ok" if not violations else "invariantes: FALHOU")
    lines += [f"  - {v}" for v in violations]
    return "\n".join(lines) + "\n"


def write_run(result: RunResult, scenario, out_dir: Path) -> Path:
    """Writes ``events.jsonl``, ``summary.txt``, ``result.json`` and ``spacetime.png``.

    Returns:
        The run directory ``<out_dir>/<scenario>/<YYYYmmdd-HHMMSS>-<mode>``.
    """
    from tom.report.spacetime import draw_spacetime

    stamp = time.strftime("%Y%m%d-%H%M%S")
    suffix = result.mode + ("-implicit" if result.meta.get("implicit_ack") else "")
    run_dir = Path(out_dir) / scenario.id / f"{stamp}-{suffix}"
    run_dir.mkdir(parents=True, exist_ok=True)
    events = sorted(
        ((e.wall, e.node, i, e) for n in result.nodes.values() for i, e in enumerate(n.events)),
        key=lambda t: t[:3],
    )
    with open(run_dir / "events.jsonl", "w") as f:
        for *_, e in events:
            f.write(json.dumps(e.to_dict()) + "\n")
    (run_dir / "summary.txt").write_text(summary_text(result, scenario))
    (run_dir / "result.json").write_text(json.dumps(result_to_dict(result), indent=1))
    draw_spacetime(result, run_dir / "spacetime.png", f"{scenario.id} — {result.mode}")
    return run_dir


def result_to_dict(result: RunResult) -> dict:
    """Serializes a run's per-node results to plain JSON types."""
    return {
        "mode": result.mode,
        "packets": result.packets,
        "multicasts": result.multicasts,
        "meta": result.meta,
        "nodes": {
            str(n): {
                "arrivals": r.arrivals,
                "log": r.log,
                "balance": str(r.balance),
                "log_hash": r.log_hash,
                "max_queue": r.max_queue,
                "fifo_held": r.fifo_held,
                "stopped": r.stopped,
                "queue": r.queue,
            }
            for n, r in result.nodes.items()
        },
    }
