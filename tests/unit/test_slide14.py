"""Slide 14 / book §5.2 p. 263-264: exact Lamport values with ACKs overtaking m1."""

from tom.core.middleware import Middleware

MEMBERS = [1, 2, 3, 4]


def clocks(node, out_events):
    return [e.clock for e in out_events if e.node == node and e.kind in ("RECV", "SEND")]


def test_slide14_values():
    initial = {1: 5, 2: 4, 3: 8, 4: 7}
    nodes = {i: Middleware(i, MEMBERS, "tom", initial_clock=c, wall=lambda: 0.0) for i, c in initial.items()}
    events = []

    o = nodes[1].multicast({"op": "deposit", "amount": "100"})
    (m1,) = o.send
    events += o.events

    o = nodes[2].receive(m1)
    (ack2,) = o.send
    events += o.events

    o = nodes[3].receive(ack2)
    events += o.events
    o = nodes[3].receive(m1)
    (ack3,) = o.send
    events += o.events

    for p in (ack2, ack3, m1):
        o = nodes[4].receive(p)
        events += o.events
    (ack4,) = o.send

    assert m1.ts == 6
    assert ack2.ts == 8
    assert ack3.ts == 11
    assert ack4.ts == 14
    assert clocks(2, events) == [7, 8]
    assert clocks(3, events) == [9, 10, 11]
    assert clocks(4, events) == [9, 12, 13, 14]

    # Before the remaining ACKs flow, m1 sits at the head of every queue that has not delivered it.
    for i in (1, 2, 3):
        assert [s["key"] for s in nodes[i].queue.snapshot()] == [[6, 1]]

    pending = {1: [ack2, ack3, ack4], 2: [ack3, ack4], 3: [ack4]}
    for i, acks in pending.items():
        for a in acks:
            nodes[i].receive(a)

    assert all(n.log == [(6, 1)] for n in nodes.values())
