from tom.core.holdback import HoldBackQueue
from tom.core.packet import Packet

MEMBERS = {1, 2, 3, 4}


def others(sender):
    return MEMBERS - {sender}


def msg(ts, sender):
    return Packet(sender=sender, seq=0, ts=ts, kind="MSG")


def test_empty_head_is_none():
    q = HoldBackQueue(others)
    assert q.head() is None
    assert len(q) == 0


def test_orders_by_ts_then_id():
    q = HoldBackQueue(others)
    for p in [msg(9, 1), msg(6, 3), msg(6, 2)]:
        q.add(p)
    assert q.head().key == (6, 2)


def test_tie_numeric_id():
    q = HoldBackQueue(lambda s: {1, 2, 10} - {s})
    q.add(msg(5, 10))
    q.add(msg(5, 2))
    assert q.head().sender == 2


def test_ack_before_message_kept():
    q = HoldBackQueue(others)
    q.ack((6, 1), by=2)
    q.add(msg(6, 1))
    assert q.acked_by((6, 1)) == {2}


def test_pop_clears_acks():
    q = HoldBackQueue(others)
    q.add(msg(6, 1))
    q.ack((6, 1), by=2)
    assert q.pop_head().key == (6, 1)
    assert q.acked_by((6, 1)) == set()
    assert len(q) == 0


def test_snapshot_lists_missing_acks_in_order():
    q = HoldBackQueue(others)
    q.add(msg(9, 2))
    q.add(msg(6, 1))
    q.ack((6, 1), by=3)
    assert q.snapshot() == [
        {"key": [6, 1], "missing_acks": [2, 4]},
        {"key": [9, 2], "missing_acks": [1, 3, 4]},
    ]
