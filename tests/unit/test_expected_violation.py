"""On AWS, a scenario that expects a violation (X3a) is repeated with new seeds until it shows."""

from tom.runner import aws_target
from tom.runner.metrics import NodeResult, RunResult
from tom.runner.scenario import NetSpec, Scenario


def result(logs):
    nodes = {n: NodeResult(n, [], log, None, str(log), [], 0, 0) for n, log in logs.items()}
    return RunResult(nodes, 0, "tom", 0)


SC = Scenario(
    id="x3a",
    title="",
    topology="inter",
    modes=["tom"],
    fifo=False,
    aws_injection=True,
    network=NetSpec(seed=7, jitter_ms=40, reorder=True),
    expect={"tom": {"invariants": [], "violated": ["total_order"]}},
)


def test_repeats_with_new_seeds_until_violation(monkeypatch):
    seeds = []

    def fake_run(sc, mode, inventory, seed=None, **kw):
        seeds.append(seed)
        same = {1: [(1, 1)], 2: [(1, 1)]}
        broken = {1: [(1, 1), (1, 2)], 2: [(1, 2), (1, 1)]}
        return result(broken if len(seeds) == 3 else same)

    monkeypatch.setattr(aws_target, "run_remote", fake_run)
    r = aws_target.run_until_expected_violation(SC, "tom", {1: "h", 2: "h"})
    assert seeds == [7, 8, 9]
    assert r.meta["attempt"] == 3


def test_gives_up_after_five(monkeypatch):
    calls = []

    def fake_run(sc, mode, inventory, seed=None, **kw):
        calls.append(seed)
        return result({1: [(1, 1)], 2: [(1, 1)]})

    monkeypatch.setattr(aws_target, "run_remote", fake_run)
    r = aws_target.run_until_expected_violation(SC, "tom", {1: "h", 2: "h"})
    assert len(calls) == 5
    assert r.meta["attempt"] == 5
    assert r.meta["violation_found"] is False


def test_scenarios_without_expected_violation_run_once(monkeypatch):
    calls = []
    monkeypatch.setattr(aws_target, "run_remote", lambda *a, **k: calls.append(1) or result({1: []}))
    sc = Scenario(id="x1", title="", topology="inter", modes=["tom"])
    aws_target.run_until_expected_violation(sc, "tom", {1: "h"})
    assert calls == [1]
