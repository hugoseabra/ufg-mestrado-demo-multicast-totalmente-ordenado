"""Every scenario YAML, in every mode it declares, against its expect block (PRD §7)."""

from pathlib import Path

import pytest

from tom.runner import invariants as inv
from tom.runner.metrics import latency_ms
from tom.runner.scenario import load_scenario
from tom.runner.sim_target import run_sim

ROOT = Path(__file__).resolve().parents[2] / "scenarios"
FILES = sorted(ROOT.glob("*.yaml"))
CASES = [(f, m) for f in FILES for m in load_scenario(f).modes]


@pytest.mark.parametrize(("path", "mode"), CASES, ids=[f"{f.stem}-{m}" for f, m in CASES])
def test_scenario_expectations(path, mode):
    sc = load_scenario(path)
    for implicit in sc.implicit_ack:
        result = run_sim(sc, mode, implicit_ack=implicit)
        assert inv.check_expect(sc, mode, result) == []


def test_catalog_complete():
    assert {f.stem for f in FILES} >= {"i1", "i2", "i3", "i4", "x1", "x2", "x3a", "x3b", "x4", "x5", "x6"}


def test_i2_naive_diverges_in_some_seed():
    sc = load_scenario(ROOT / "i2.yaml")
    results = [run_sim(sc, "naive", seed=s) for s in range(10)]
    assert any(inv.convergence(r) or inv.total_order(r) for r in results)


def test_x2_latencies():
    sc = load_scenario(ROOT / "x2.yaml")
    r = run_sim(sc, "tom")
    key = r.nodes[1].log[0]
    assert abs(latency_ms(r, key, 2) - 70) <= 5
    assert abs(latency_ms(r, key, 1) - 70) <= 5
    assert abs(latency_ms(r, key, 5) - 36) <= 5


def test_x3b_same_network_as_x3a():
    a, b = load_scenario(ROOT / "x3a.yaml"), load_scenario(ROOT / "x3b.yaml")
    assert a.network == b.network
    assert a.workload == b.workload
    assert not a.fifo
    assert b.fifo


def test_x4_slower_than_baseline():
    sc = load_scenario(ROOT / "x4.yaml")
    slow = run_sim(sc, "tom")
    fast = run_sim(sc, "tom", overrides={})
    for n in slow.nodes:
        k_slow = max(latency_ms(slow, k, n) for k in slow.nodes[n].log)
        k_fast = max(latency_ms(fast, k, n) for k in fast.nodes[n].log)
        assert k_slow > k_fast + 100


def test_e1_same_order_fewer_packets():
    sc = load_scenario(ROOT / "e1.yaml")
    off = run_sim(sc, "tom", implicit_ack=False)
    on = run_sim(sc, "tom", implicit_ack=True)
    assert inv.check_tom(on) == []
    assert inv.check_tom(off) == []
    assert on.packets < off.packets
    # Skipping ACKs ticks clocks less, so (ts, id) — and the order between concurrent
    # operations — may differ from the explicit-ACK run. Same operations, total order in each run.
    assert sorted(op_sequence(on)) == sorted(op_sequence(off))
    assert all(n.log == on.nodes[1].log for n in on.nodes.values())


def op_sequence(r):
    """Delivered operations named by (sender, n-th multicast of that sender)."""
    sent = {}
    for n in r.nodes.values():
        mine = [e.key for e in n.events if e.kind == "SEND" and e.packet_kind == "MSG"]
        sent.update({k: (n.node, i) for i, k in enumerate(mine)})
    return [sent[k] for k in r.nodes[1].log]
