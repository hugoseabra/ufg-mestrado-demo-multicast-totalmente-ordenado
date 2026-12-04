"""Command line: ``python -m tom.runner.cli demo <id> --target {sim,aws} [--panel] [--record]``."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from tom.report.summary import summary_text, write_run
from tom.runner.scenario import load_scenario


def demo(args) -> int:
    """Runs one scenario in each declared mode, writes the reports and prints the summaries."""
    path = Path(args.scenarios) / f"{args.id}.yaml"
    if not path.exists():
        print(f"cenário desconhecido: {args.id}", file=sys.stderr)
        return 2
    sc = load_scenario(path)
    results = []
    for mode in sc.modes:
        for implicit in sc.implicit_ack:
            if args.target == "sim":
                from tom.runner.sim_target import run_sim

                r = run_sim(sc, mode, implicit_ack=implicit)
            else:
                from tom.runner.aws_target import (
                    http_halt_hook,
                    load_inventory,
                    run_naive_with_disorder,
                    run_until_expected_violation,
                )

                inv = load_inventory(args.inventory)
                hook = http_halt_hook(inv)
                if mode == "naive":
                    r = run_naive_with_disorder(sc, inv, implicit_ack=implicit, failure_hook=hook)
                else:
                    r = run_until_expected_violation(sc, mode, inv, implicit_ack=implicit, failure_hook=hook)
            run_dir = write_run(r, sc, Path(args.out))
            print(summary_text(r, sc))
            print(f"gravado em {run_dir}\n")
            results.append(r)
    if args.panel and sc.app == "account":
        from rich.console import Console

        from tom.panel.dashboard import render_side_by_side

        naive = next((r for r in results if r.mode == "naive"), None)
        tom = next((r for r in results if r.mode == "tom"), None)
        Console().print(render_side_by_side(naive, tom, compact=args.record))
    return 0


def divergence(args: argparse.Namespace) -> int:
    """Runs naive ``--runs`` times and records how many runs diverged (hypothesis 1, PRD §8).

    No retry and no injection: the point is the natural rate on the real network.
    """
    import json
    import time

    from tom.runner.metrics import converged
    from tom.runner.metrics import divergence as rate

    path = Path(args.scenarios) / f"{args.id}.yaml"
    if not path.exists():
        print(f"cenário desconhecido: {args.id}", file=sys.stderr)
        return 2
    sc = load_scenario(path)
    results = []
    for i in range(args.runs):
        if args.target == "sim":
            from tom.runner.sim_target import run_sim

            r = run_sim(sc, "naive", seed=i)
        else:
            from tom.runner.aws_target import load_inventory, run_remote

            r = run_remote(sc, "naive", load_inventory(args.inventory), injection=False)
        results.append(r)
        print(f"execução {i + 1}/{args.runs}: {'convergiram' if converged(r) else 'divergiram'}")
    data = {
        "scenario": sc.id,
        "target": args.target,
        "runs": args.runs,
        "divergence": rate(results),
        "per_run": [
            {"converged": converged(r), "balances": sorted({str(n.balance) for n in r.nodes.values()})} for r in results
        ],
    }
    out = Path(args.out) / sc.id / f"divergencia-{time.strftime('%Y%m%d-%H%M%S')}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1))
    print(f"{sc.id}: divergência sem ordenação = {data['divergence']:.0%} em {args.runs} execuções (gravado em {out})")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Command line entry point; returns the process exit code."""
    ap = argparse.ArgumentParser(prog="tom")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo", help="run one scenario in naive and tom modes")
    d.add_argument("id")
    d.add_argument("--target", choices=["sim", "aws"], default="sim")
    # Relative to the working directory (the repo root), so an installed package works on va-a.
    d.add_argument("--inventory", default="infra/ansible/inventory.yml")
    d.add_argument("--out", default="docs/resultados")
    d.add_argument("--scenarios", default="scenarios")
    d.add_argument("--panel", action="store_true")
    d.add_argument("--record", action="store_true", help="recording mode: compact columns for full-screen video")
    v = sub.add_parser("divergence", help="naive divergence rate over N runs (hypothesis 1)")
    v.add_argument("id")
    v.add_argument("--target", choices=["sim", "aws"], default="sim")
    v.add_argument("--runs", type=int, default=20)
    v.add_argument("--inventory", default="infra/ansible/inventory.yml")
    v.add_argument("--out", default="docs/resultados")
    v.add_argument("--scenarios", default="scenarios")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    for noisy in ("httpx", "httpcore"):  # one line per HTTP poll would bury the panel in the video
        logging.getLogger(noisy).setLevel(logging.WARNING)
    if args.cmd == "demo":
        return demo(args)
    if args.cmd == "divergence":
        return divergence(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
