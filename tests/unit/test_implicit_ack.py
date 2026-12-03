from tom.core.middleware import Middleware


def make(implicit=True, members=(1, 2, 3)):
    return {i: Middleware(i, list(members), "tom", implicit_ack=implicit, wall=lambda: 0.0) for i in members}


def test_higher_ts_message_counts_as_ack():
    n = make()
    (m1,) = n[1].multicast({"a": 1}).send          # ts 1
    n[2].receive(m1, will_multicast=True)           # no ACK from 2
    (m3,) = n[3].multicast({"c": 3}).send           # ts 1 from 3
    n[2].receive(m3, will_multicast=True)
    (m2,) = n[2].multicast({"b": 2}).send           # ts > 1: implicit ACK for m1 and m3
    out = n[1].receive(m2)
    # node 1 has 2's implicit ack via m2 but still needs 3: m3 (ts 1) is not > m1.ts
    assert out.deliver == []
    out = n[1].receive(m3)
    (ack_from_1,) = out.send
    assert out.deliver == []
    # an explicit ACK from 3 for m1 completes it
    (ack3,) = n[3].receive(m1).send
    assert [p.key for p in n[1].receive(ack3).deliver][:1] == [m1.key]


def test_no_ack_when_will_multicast():
    n = make()
    (m1,) = n[1].multicast({}).send
    assert n[2].receive(m1, will_multicast=True).send == []
    assert len(n[3].receive(m1, will_multicast=False).send) == 1


def test_option_off_ignores_higher_ts():
    n = make(implicit=False)
    (m1,) = n[1].multicast({}).send
    n[2].receive(m1, will_multicast=True)
    (m2,) = n[2].multicast({}).send
    (ack3,) = n[3].receive(m1).send
    n[1].receive(m2)
    out = n[1].receive(ack3)
    assert out.deliver == []  # still waits for 2's explicit ACK
