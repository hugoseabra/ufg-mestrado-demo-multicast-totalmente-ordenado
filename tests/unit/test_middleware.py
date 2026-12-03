from tom.core.middleware import Middleware

MEMBERS = [1, 2, 3, 4]


def make(mode="tom", members=MEMBERS, **kw):
    return {i: Middleware(i, members, mode, wall=lambda: 0.0, **kw) for i in members}


def flood(nodes, outputs):
    """Deliver every sent packet to every other member, in FIFO order, until quiet."""
    pending = [(src, p) for src, o in outputs for p in o.send]
    count = 0
    while pending:
        src, p = pending.pop(0)
        count += 1
        for dst, n in nodes.items():
            if dst != src:
                o = n.receive(p)
                pending += [(dst, q) for q in o.send]
    return count


def test_sender_sends_no_self_ack():
    nodes = make()
    o = nodes[1].multicast({"x": 1})
    acks = 0
    for i in (2, 3, 4):
        out = nodes[i].receive(o.send[0])
        acks += sum(1 for p in out.send if p.kind == "ACK")
    assert acks == 3
    assert not any(p.kind == "ACK" for p in o.send)


def test_delivers_only_when_all_others_acked():
    nodes = make()
    (m,) = nodes[1].multicast({"x": 1}).send
    (ack2,) = nodes[2].receive(m).send
    (ack3,) = nodes[3].receive(m).send
    assert nodes[1].receive(ack2).deliver == []
    assert nodes[1].receive(ack3).deliver == []
    (ack4,) = nodes[4].receive(m).send
    assert [p.key for p in nodes[1].receive(ack4).deliver] == [m.key]


def test_delivery_does_not_tick():
    nodes = make(members=[1, 2])
    (m,) = nodes[1].multicast({}).send
    out = nodes[2].receive(m)
    clock_after_ack = nodes[2].clock
    assert out.deliver
    assert nodes[2].clock == clock_after_ack
    delivered = [e for e in out.events if e.kind == "DELIVERED"]
    assert delivered[0].clock == clock_after_ack


def test_all_replicas_same_order_concurrent():
    nodes = make()
    outs = [(i, nodes[i].multicast({"n": i})) for i in (1, 2, 3, 4)]
    flood(nodes, outs)
    logs = [n.log for n in nodes.values()]
    assert all(log == logs[0] for log in logs)
    assert len(logs[0]) == 4
    assert logs[0] == sorted(logs[0])


def test_naive_delivers_on_receive_no_ack():
    nodes = make("naive")
    (m,) = nodes[1].multicast({}).send
    assert nodes[1].log == [m.key]
    out = nodes[2].receive(m)
    assert [p.key for p in out.deliver] == [m.key]
    assert out.send == []


def test_arrivals_record_only_msgs():
    nodes = make()
    (m,) = nodes[1].multicast({}).send
    (ack,) = nodes[2].receive(m).send
    nodes[3].receive(ack)
    nodes[3].receive(m)
    assert nodes[3].arrivals == [m.key]
    assert nodes[1].arrivals == [m.key]


def test_duplicate_packet_not_delivered_twice():
    nodes = make(members=[1, 2])
    (m,) = nodes[1].multicast({}).send
    first = nodes[2].receive(m)
    second = nodes[2].receive(m)
    kinds = [e.kind for e in first.events + second.events]
    assert kinds.count("DELIVERED") == 1
    assert kinds.count("DROPPED") == 1
    assert nodes[2].log == [m.key]


def test_fifo_held_event():
    nodes = make("naive", members=[1, 2])
    (a,) = nodes[1].multicast({}).send
    (b,) = nodes[1].multicast({}).send
    out = nodes[2].receive(b)
    assert [e.kind for e in out.events] == ["FIFO_HELD"]
    assert out.deliver == []
    out = nodes[2].receive(a)
    assert [p.key for p in out.deliver] == [a.key, b.key]


def test_reset_restores_initial_state():
    nodes = make(initial_clock=3)
    nodes[1].multicast({})
    nodes[1].reset()
    assert nodes[1].clock == 3
    assert nodes[1].log == []
    assert len(nodes[1].queue) == 0
    (m,) = nodes[1].multicast({}).send
    assert m.seq == 0
    assert m.ts == 4
