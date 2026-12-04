"""Runs a scenario in the deterministic simulator."""

from __future__ import annotations

from typing import Literal, cast

from tom.net.shaper import INTER_MS, INTRA_MS, LinkShaper
from tom.runner.metrics import RunResult
from tom.runner.scenario import NetSpec, Scenario
from tom.sim.cluster import SimCluster


def base_matrix(topology: str):
    """Approximate one-way latencies of a topology (PRD §7)."""
    return INTER_MS if topology == "inter" else INTRA_MS


def make_shaper(sc: Scenario, seed: int | None = None, overrides=None, matrix=None) -> LinkShaper:
    """Builds the link shaper of a scenario; arguments override its network block."""
    net = sc.network or NetSpec()
    return LinkShaper(
        seed=net.seed if seed is None else seed,
        base_ms=matrix or base_matrix(sc.topology),
        jitter_ms=net.jitter_ms,
        reorder=net.reorder,
        overrides=net.overrides if overrides is None else overrides,
        first_packet_delay=net.first_packet_delay,
    )


def run_sim(
    sc: Scenario, mode: str, implicit_ack: bool = False, seed: int | None = None, overrides=None, matrix=None
) -> RunResult:
    """Runs a scenario in the simulator in one mode.

    Args:
        sc: The scenario.
        mode: ``naive`` or ``tom``.
        implicit_ack: Turn on implicit ACKs (E1).
        seed: Replace the scenario's seed.
        overrides: Replace the scenario's link overrides.
        matrix: Replace the base latency matrix (e.g. the one measured on AWS).
    """
    if sc.app == "mutex":
        from tom.sim.mutex_cluster import run_mutex_sim

        return run_mutex_sim(sc, mode, make_shaper(sc, seed, overrides, matrix))
    cluster = SimCluster(
        sc.members,
        mode,
        sc.fifo,
        sc.initial_clocks,
        implicit_ack,
        cast(Literal["account", "mutex"], sc.app),
        make_shaper(sc, seed, overrides, matrix),
    )
    for f in sc.failures:
        cluster.stop(f.at_ms, f.node)
    for op in sc.workload:
        cluster.op(op.at_ms, op.node, op.payload)
    result = cluster.run()
    result.meta.update({"scenario": sc.id, "implicit_ack": implicit_ack})
    return result
