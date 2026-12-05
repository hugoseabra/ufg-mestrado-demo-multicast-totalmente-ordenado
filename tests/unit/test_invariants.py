from decimal import Decimal

from tom.app.account import log_hash
from tom.core.events import Event
from tom.runner import invariants as inv
from tom.runner.metrics import NodeResult, RunResult, arrivals_differ, divergence, packets_per_multicast


def send(node, key, wall=0.0):
    return Event("SEND", node, key[0], key, "MSG", wall)


def deliver(node, key, wall):
    return Event("DELIVERED", node, 0, key, "MSG", wall)


def node(i, log, balance="1000.00", arrivals=None, events=None, stopped=False):
    return NodeResult(i, arrivals or list(log), list(log), Decimal(balance), log_hash(log), events or [], 1, 0, stopped)


SENT = [send(1, (1, 1)), send(2, (1, 2))]


def run(*nodes, packets=0, multicasts=0):
    return RunResult({n.node: n for n in nodes}, packets, "tom", multicasts)


def good():
    log = [(1, 1), (1, 2)]
    return run(node(1, log, events=[SENT[0]]), node(2, log, events=[SENT[1]]))


def test_good_run_has_no_violations():
    assert inv.check_tom(good()) == []


def test_total_order_violation():
    r = run(node(1, [(1, 1), (1, 2)], events=[SENT[0]]), node(2, [(1, 2), (1, 1)], events=[SENT[1]]))
    assert inv.total_order(r)
    assert inv.ts_order(r)


def test_validity_violation():
    r = run(node(1, [(1, 1), (1, 2)], events=[SENT[0]]), node(2, [(1, 1)], events=[SENT[1]]))
    assert inv.validity(r)


def test_integrity_duplicate_and_unsent():
    r = run(node(1, [(1, 1), (1, 1), (1, 2)], events=[SENT[0]]), node(2, [(1, 2), (9, 9)], events=[SENT[1]]))
    v = inv.integrity(r)
    assert any("twice" in s for s in v)
    assert any("never sent" in s for s in v)


def test_fifo_per_sender_violation():
    events = [send(1, (1, 1)), send(1, (2, 1))]
    r = run(node(1, [(2, 1), (1, 1)], events=events))
    assert inv.fifo_per_sender(r)


def test_convergence_violation():
    log = [(1, 1), (1, 2)]
    r = run(node(1, log, "1111.00", events=[SENT[0]]), node(2, log, "1110.00", events=[SENT[1]]))
    assert inv.convergence(r)


def test_prefix_consistency():
    ok = run(node(1, [(1, 1), (1, 2)]), node(2, [(1, 1)]))
    bad = run(node(1, [(1, 1), (1, 2)]), node(2, [(1, 2)]))
    assert inv.prefix_consistency(ok) == []
    assert inv.prefix_consistency(bad)


def test_metrics():
    a = good()
    b = run(node(1, [(1, 1)], "1"), node(2, [(1, 1)], "2"))
    assert divergence([a, b]) == 0.5
    r = run(node(1, [], arrivals=[(1, 1), (1, 2)]), node(2, [], arrivals=[(1, 2), (1, 1)]), packets=24, multicasts=2)
    assert arrivals_differ(r)
    assert not arrivals_differ(good())
    assert packets_per_multicast(r) == 12


def test_latency_ratio_expectation():
    from tom.runner.scenario import Scenario

    walls = {1: 0.058, 2: 0.0625, 5: 0.031}
    nodes = [
        NodeResult(
            n,
            [],
            [(1, 1)],
            Decimal("1"),
            "h",
            ([send(1, (1, 1), 0.0)] if n == 1 else []) + [deliver(n, (1, 1), w)],
            1,
            0,
        )
        for n, w in walls.items()
    ]
    r = RunResult({n.node: n for n in nodes}, 0, "tom", 1)
    ok = {
        "tom": {
            "invariants": [],
            "latency_ratio": [
                {"from": 1, "at": 2, "over_at": 1, "min": 0.85, "max": 1.15},
                {"from": 1, "at": 2, "over_at": 5, "min": 1.6},
            ],
        }
    }
    sc = Scenario(id="x", title="", topology="inter", modes=["tom"], expect=ok)
    assert inv.check_expect(sc, "tom", r) == []
    sc.expect = {"tom": {"invariants": [], "latency_ratio": [{"from": 1, "at": 2, "over_at": 5, "min": 2.5}]}}
    assert inv.check_expect(sc, "tom", r)
