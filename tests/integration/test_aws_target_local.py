from pathlib import Path

import httpx
import pytest

from tom.runner import invariants as inv
from tom.runner.aws_target import RemoteError, run_remote, verify_clean
from tom.runner.scenario import load_scenario

ROOT = Path(__file__).resolve().parents[2] / "scenarios"
FAST = {"lead_s": 0.8, "idle_s": 1.0, "cap_s": 20}


def test_verify_clean_rejects_dirty_state():
    states = {1: {"clock": 0, "queue": []}, 2: {"clock": 3, "queue": []}}
    with pytest.raises(RemoteError):
        verify_clean(states, {})
    with pytest.raises(RemoteError):
        verify_clean({1: {"clock": 0, "queue": [{"key": [1, 1]}]}}, {})
    verify_clean({1: {"clock": 5, "queue": []}}, {1: 5})


def test_reset_verified_before_run(fleet):
    for i in (1, 2, 3):
        fleet.start(i)  # node 4 is down: its reset fails
    sc = load_scenario(ROOT / "i1.yaml")
    with pytest.raises(RemoteError):
        run_remote(sc, "tom", fleet.inventory(), **FAST)
    for i in (1, 2, 3):
        assert httpx.get(fleet.url(i, "/events")).json() == []  # nothing was scheduled


def test_naive_then_tom_independent(fleet):
    for i in fleet.members:
        fleet.start(i)
    sc = load_scenario(ROOT / "i1.yaml")
    naive = run_remote(sc, "naive", fleet.inventory(), **FAST)
    tom = run_remote(sc, "tom", fleet.inventory(), **FAST)
    assert naive.mode == "naive"
    assert tom.mode == "tom"
    assert inv.check_tom(tom) == []
    assert all(len(n.log) == 2 for n in tom.nodes.values())
    assert tom.packets == 2 * 12
    assert naive.packets == 2 * 3
    assert all(e.packet_kind != "ACK" for n in naive.nodes.values() for e in n.events)


def test_x5_intra_halt_blocks(fleet, tmp_path):
    from tom.runner.aws_target import http_halt_hook
    from tom.runner.scenario import Failure, Op, Scenario

    for i in fleet.members:
        fleet.start(i)
    sc = Scenario(
        id="x5-local",
        title="",
        topology="intra",
        modes=["tom"],
        workload=[Op(0, 1, {"op": "deposit", "amount": "1"}), Op(600, 2, {"op": "deposit", "amount": "2"})],
        failures=[Failure(300, 4)],
        expect={"tom": {"invariants": ["prefix_consistency", "integrity"], "blocked_after_failure": True}},
    )
    r = run_remote(sc, "tom", fleet.inventory(), failure_hook=http_halt_hook(fleet.inventory()), **FAST)
    assert inv.check_expect(sc, "tom", r) == []
    assert all(len(r.nodes[i].log) == 1 for i in (1, 2, 3))


def test_scenario_members_subset_of_fleet(fleet):
    """An intra scenario (nodes 1-3 here) on a larger running fleet must not wait for the others."""
    from tom.runner.scenario import Op, Scenario

    for i in fleet.members:
        fleet.start(i)
    sc = Scenario(
        id="sub", title="", topology="intra", modes=["tom"], workload=[Op(0, 1, {"op": "deposit", "amount": "1"})]
    )
    sc_members = [1, 2, 3]
    r = run_remote(sc, "tom", {i: fleet.inventory()[i] for i in sc_members}, members=sc_members, **FAST)
    assert inv.check_tom(r) == []
    assert r.packets == 1 * (2 + 2 * 2)  # 3 nodes: MSG to 2 peers + 2 ACKs to 2 peers each
    assert httpx.get(fleet.url(4, "/state")).json()["arrivals"] == []
