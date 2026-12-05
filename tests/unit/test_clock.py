from tom.core.clock import LamportClock


def test_send_increments():
    c = LamportClock(5)
    assert c.tick_send() == 6
    assert c.value == 6


def test_receive_takes_max_plus_one():
    c = LamportClock(8)
    assert c.tick_receive(8) == 9
    assert c.tick_receive(6) == 10
