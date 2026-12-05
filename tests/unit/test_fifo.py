from tom.core.fifo import FifoBuffer
from tom.core.packet import Packet


def pkt(sender, seq):
    return Packet(sender=sender, seq=seq, ts=seq + 1, kind="MSG")


def test_next_out_seq_increments():
    f = FifoBuffer(1, [1, 2, 3])
    assert [f.next_out_seq() for _ in range(3)] == [0, 1, 2]


def test_in_order_passes():
    f = FifoBuffer(1, [1, 2])
    p0, p1 = pkt(2, 0), pkt(2, 1)
    assert f.accept(p0) == ([p0], False)
    assert f.accept(p1) == ([p1], False)


def test_gap_holds_then_releases():
    f = FifoBuffer(1, [1, 2])
    p0, p1 = pkt(2, 0), pkt(2, 1)
    assert f.accept(p1) == ([], True)
    assert f.accept(p0) == ([p0, p1], False)


def test_senders_are_independent():
    f = FifoBuffer(1, [1, 2, 3])
    assert f.accept(pkt(3, 1)) == ([], True)
    p = pkt(2, 0)
    assert f.accept(p) == ([p], False)


def test_disabled_passes_out_of_order():
    f = FifoBuffer(1, [1, 2], enabled=False)
    p1 = pkt(2, 1)
    assert f.accept(p1) == ([p1], False)


def test_duplicate_dropped():
    f = FifoBuffer(1, [1, 2])
    p0 = pkt(2, 0)
    f.accept(p0)
    assert f.accept(p0) == ([], False)
    assert f.last_dropped == p0


def test_duplicate_of_held_dropped():
    f = FifoBuffer(1, [1, 2])
    p1 = pkt(2, 1)
    f.accept(p1)
    assert f.accept(p1) == ([], False)
    assert f.last_dropped == p1


def test_duplicate_dropped_even_when_disabled():
    f = FifoBuffer(1, [1, 2], enabled=False)
    p0 = pkt(2, 0)
    f.accept(p0)
    assert f.accept(p0) == ([], False)


def test_unknown_sender_dropped():
    f = FifoBuffer(1, [1, 2])
    p = pkt(9, 0)
    assert f.accept(p) == ([], False)
    assert f.last_dropped == p
