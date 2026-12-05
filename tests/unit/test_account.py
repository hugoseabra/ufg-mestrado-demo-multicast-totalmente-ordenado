import hashlib
from decimal import Decimal

from tom.app.account import Account
from tom.core.packet import Packet

DEP = Packet(sender=1, seq=0, ts=6, kind="MSG", payload={"op": "deposit", "amount": "100"})
INT = Packet(sender=2, seq=0, ts=9, kind="MSG", payload={"op": "interest", "percent": "1"})


def test_fig59_orders():
    a, b = Account(), Account()
    a.apply(DEP)
    a.apply(INT)
    b.apply(INT)
    b.apply(DEP)
    assert a.balance == Decimal("1111.00")
    assert b.balance == Decimal("1110.00")


def test_rounding_half_up():
    a = Account(Decimal("1000.005"))
    a.apply(Packet(sender=1, seq=0, ts=1, kind="MSG", payload={"op": "interest", "percent": "0"}))
    assert a.balance == Decimal("1000.01")


def test_log_hash_format():
    a = Account()
    a.apply(DEP)
    a.apply(INT)
    assert a.log == [(6, 1), (9, 2)]
    assert a.log_hash() == hashlib.sha256(b"6:1,9:2").hexdigest()


def test_unknown_op_rejected():
    import pytest

    with pytest.raises(ValueError, match="unknown account operation"):
        Account().apply(Packet(sender=1, seq=0, ts=1, kind="MSG", payload={"op": "withdraw"}))
