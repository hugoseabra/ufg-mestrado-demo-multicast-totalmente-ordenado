import time

import httpx


def schedule(fleet, i, at, payload):
    return httpx.post(fleet.url(i, "/schedule"), json={"at_wall": at, "payload": payload}, timeout=2)


def wait_logs(fleet, n, timeout=10):
    deadline = time.time() + timeout
    while time.time() < deadline:
        states = {i: httpx.get(fleet.url(i, "/state"), timeout=2).json() for i in fleet.members}
        if all(len(s["log"]) >= n for s in states.values()):
            return states
        time.sleep(0.2)
    return states


def test_i1_converges_over_tcp(fleet):
    for i in fleet.members:
        fleet.start(i)
    t0 = time.time() + 1.0
    assert schedule(fleet, 1, t0, {"op": "deposit", "amount": "100.00"}).status_code == 202
    assert schedule(fleet, 2, t0 + 0.005, {"op": "interest", "percent": "1"}).status_code == 202
    states = wait_logs(fleet, 2)
    assert len({s["log_hash"] for s in states.values()}) == 1
    assert len({s["balance"] for s in states.values()}) == 1
    events = httpx.get(fleet.url(1, "/events"), params={"since": 0}).json()
    assert any(e["kind"] == "DELIVERED" for e in events)
    assert httpx.get(fleet.url(1, "/events"), params={"since": len(events)}).json() == []


def test_peer_starts_late(fleet):
    for i in (1, 2, 3):
        fleet.start(i)
    assert schedule(fleet, 1, time.time() + 0.3, {"op": "deposit", "amount": "100.00"}).status_code == 202
    time.sleep(2.0)
    fleet.start(4)
    states = wait_logs(fleet, 1)
    assert all(s["log"] == states[1]["log"] and len(s["log"]) == 1 for s in states.values())


def test_schedule_in_past_rejected(fleet):
    fleet.start(1)
    r = schedule(fleet, 1, time.time() - 1, {"op": "deposit", "amount": "1"})
    assert r.status_code == 409


def test_reset_clears_state(fleet):
    for i in fleet.members:
        fleet.start(i)
    schedule(fleet, 1, time.time() + 0.3, {"op": "deposit", "amount": "100.00"})
    wait_logs(fleet, 1)
    r = httpx.post(fleet.url(1, "/reset"), json={"mode": "naive", "initial_clock": 5})
    assert r.status_code == 200
    s = httpx.get(fleet.url(1, "/state")).json()
    assert s["clock"] == 5
    assert s["log"] == []
    assert s["queue"] == []
    assert s["mode"] == "naive"


def test_halt_stops_participation(fleet):
    for i in fleet.members:
        fleet.start(i)
    assert httpx.post(fleet.url(4, "/halt")).status_code == 200
    schedule(fleet, 1, time.time() + 0.3, {"op": "deposit", "amount": "100.00"})
    time.sleep(1.5)
    states = {i: httpx.get(fleet.url(i, "/state")).json() for i in fleet.members}
    assert states[4]["halted"]
    assert states[4]["arrivals"] == []
    assert all(states[i]["log"] == [] for i in (1, 2, 3))  # tom blocks without node 4's ACK
    assert schedule(fleet, 4, time.time() + 1, {"op": "deposit", "amount": "1"}).status_code == 409
    httpx.post(fleet.url(4, "/reset"), json={})
    assert httpx.get(fleet.url(4, "/state")).json()["halted"] is False
