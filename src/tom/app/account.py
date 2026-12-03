"""Replicated bank account of Fig. 5.9 (Distributed Systems, 4th ed., §5.2, p. 262).

Deposit and interest do not commute: deposit-then-interest on 1000.00 gives
1111.00, interest-then-deposit gives 1110.00. Replicas converge only if every
one applies the operations in the same order (PRD RF-08)."""

from __future__ import annotations

import hashlib
from decimal import ROUND_HALF_UP, Decimal

from tom.core.packet import MsgKey, Packet

CENT = Decimal("0.01")


def log_hash(log: list[MsgKey]) -> str:
    return hashlib.sha256(",".join(f"{ts}:{sender}" for ts, sender in log).encode()).hexdigest()


class Account:
    def __init__(self, initial: Decimal = Decimal("1000.00")) -> None:
        self.initial = Decimal(initial)
        self.balance = self.initial
        self.log: list[MsgKey] = []

    def apply(self, p: Packet) -> None:
        op = p.payload.get("op")
        if op == "deposit":
            value = self.balance + Decimal(str(p.payload["amount"]))
        elif op == "interest":
            value = self.balance * (1 + Decimal(str(p.payload["percent"])) / 100)
        else:
            raise ValueError(f"unknown account operation {op!r}")
        self.balance = value.quantize(CENT, rounding=ROUND_HALF_UP)
        self.log.append(p.key)

    def log_hash(self) -> str:
        return log_hash(self.log)
