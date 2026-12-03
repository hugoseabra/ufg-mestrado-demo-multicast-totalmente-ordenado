from tom.app.mutex import Mutex
from tom.core.packet import Packet
from tom.net.shaper import INTER_MS, LinkShaper
from tom.runner import invariants as inv
from tom.sim.mutex_cluster import MutexCluster

ALL = list(range(1, 9))


def run(coordinated, seed=0, jitter=2.0):
    c = MutexCluster(ALL, coordinated, LinkShaper(seed=seed, base_ms=INTER_MS, jitter_ms=jitter), cs_ms=50)
    for n in ALL:
        c.request(0, n)
    return c.run()


def test_one_at_a_time_in_ts_order():
    r = run(True)
    assert inv.mutex_safety(r) == []
    assert inv.mutex_order(r) == []
    entries = [e for n in r.nodes.values() for e in n.events if e.kind == "CS_ENTER"]
    assert len(entries) == 8


def test_message_count():
    r = run(True)
    assert r.packets == 8 * 21


def test_uncoordinated_overlaps():
    r = run(False)
    assert inv.mutex_safety(r)


def test_many_seeds_safe():
    for s in range(20):
        r = run(True, seed=s, jitter=10.0)
        assert inv.mutex_safety(r) == [], s
        assert inv.mutex_order(r) == [], s


def test_stale_ack_cleared():
    m = Mutex(1, [1, 2, 3], coordinated=True, wall=lambda: 0.0)
    # a late ALLOW from 2, from a round long gone, sits in the queue before we ask
    m.receive(Packet(sender=2, seq=0, ts=1, kind="ACK", ref=(0, 1)))
    out = m.request()
    (enter,) = out.send
    assert not m.in_cs
    m.receive(Packet(sender=2, seq=1, ts=enter.ts + 1, kind="ACK", ref=enter.key))
    assert not m.in_cs  # still nothing newer from 3
    m.receive(Packet(sender=3, seq=0, ts=enter.ts + 1, kind="ACK", ref=enter.key))
    assert m.in_cs
    out = m.release()
    assert not m.in_cs
    assert [p.kind for p in out.send] == ["RELEASE"]


def test_ack_goes_only_to_requester():
    a = Mutex(1, [1, 2, 3], coordinated=True, wall=lambda: 0.0)
    b = Mutex(2, [1, 2, 3], coordinated=True, wall=lambda: 0.0)
    (enter,) = a.request().send
    out = b.receive(enter)
    assert out.send == []
    assert [(d, p.kind) for d, p in out.direct] == [(1, "ACK")]
