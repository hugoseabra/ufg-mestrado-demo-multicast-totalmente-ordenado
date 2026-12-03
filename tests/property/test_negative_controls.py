"""The tests can detect the failures they guard against (PRD §8, controle negativo)."""

from pathlib import Path

from tom.runner import invariants as inv
from tom.runner.metrics import divergence
from tom.runner.scenario import load_scenario
from tom.runner.sim_target import run_sim

ROOT = Path(__file__).resolve().parents[2] / "scenarios"


def test_naive_diverges_inter():
    sc = load_scenario(ROOT / "x1.yaml")
    results = [run_sim(sc, "naive", seed=s) for s in range(20)]
    assert divergence(results) > 0


def test_fifo_off_breaks_order_on_fixed_seed():
    sc = load_scenario(ROOT / "x3a.yaml")
    assert inv.total_order(run_sim(sc, "tom"))
