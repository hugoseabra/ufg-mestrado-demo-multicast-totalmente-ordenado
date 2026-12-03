"""Hold-back queue ordered by (ts, sender) (§5.2, p. 263; PRD RF-04/05).

ACKs are stored by message key even if the message itself has not arrived
yet: with different link latencies an ACK can overtake the message it
acknowledges (slide 14)."""

from __future__ import annotations

import heapq
from collections.abc import Callable

from tom.core.packet import MsgKey, Packet


class HoldBackQueue:
    def __init__(self, others_of: Callable[[int], set[int]]) -> None:
        # others_of(sender): the processes that must acknowledge a message from sender.
        self.others_of = others_of
        self._heap: list[tuple[int, int, Packet]] = []
        self._acks: dict[MsgKey, set[int]] = {}

    def add(self, p: Packet) -> None:
        heapq.heappush(self._heap, (p.ts, p.sender, p))

    def ack(self, key: MsgKey, by: int) -> None:
        self._acks.setdefault(key, set()).add(by)

    def head(self) -> Packet | None:
        return self._heap[0][2] if self._heap else None

    def acked_by(self, key: MsgKey) -> set[int]:
        return set(self._acks.get(key, set()))

    def missing_acks(self, p: Packet) -> list[int]:
        return sorted(self.others_of(p.sender) - self._acks.get(p.key, set()))

    def pop_head(self) -> Packet:
        _, _, p = heapq.heappop(self._heap)
        self._acks.pop(p.key, None)
        return p

    def packets(self) -> list[Packet]:
        return [entry[2] for entry in sorted(self._heap, key=lambda e: (e[0], e[1]))]

    def snapshot(self) -> list[dict]:
        return [{"key": list(p.key), "missing_acks": self.missing_acks(p)} for p in self.packets()]

    def clear(self) -> None:
        self._heap.clear()
        self._acks.clear()

    def __len__(self) -> int:
        return len(self._heap)
