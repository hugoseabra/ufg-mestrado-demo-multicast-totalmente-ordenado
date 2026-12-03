"""Per-sender FIFO buffer (PRD RF-03). The book assumes FIFO channels for
totally ordered multicast (§5.2, p. 263); this buffer enforces it on top of
any transport by holding packets until all earlier ones from the same sender
have arrived."""

from __future__ import annotations

from tom.core.packet import Packet


class FifoBuffer:
    def __init__(self, self_id: int, peers: list[int], enabled: bool = True) -> None:
        self.self_id = self_id
        self.peers = set(peers)
        self.enabled = enabled
        self._out_seq = 0
        self.next_expected: dict[int, int] = dict.fromkeys(self.peers, 0)
        self.held: dict[int, dict[int, Packet]] = {p: {} for p in self.peers}
        self._seen: dict[int, set[int]] = {p: set() for p in self.peers}
        self.last_dropped: Packet | None = None

    def next_out_seq(self) -> int:
        seq = self._out_seq
        self._out_seq += 1
        return seq

    def _drop(self, p: Packet) -> tuple[list[Packet], bool]:
        self.last_dropped = p
        return [], False

    def accept(self, p: Packet) -> tuple[list[Packet], bool]:
        """Returns (packets released in order, held). Duplicates and unknown
        senders are dropped (([], False), last_dropped set)."""
        if p.sender not in self.peers:
            return self._drop(p)

        if not self.enabled:
            # FIFO off: no reordering, but a duplicate is still never released twice.
            if p.seq in self._seen[p.sender]:
                return self._drop(p)

            self._seen[p.sender].add(p.seq)
            return [p], False

        expected = self.next_expected[p.sender]
        if p.seq < expected or p.seq in self.held[p.sender]:
            return self._drop(p)

        if p.seq > expected:
            self.held[p.sender][p.seq] = p
            return [], True

        released = [p]
        expected += 1
        held = self.held[p.sender]
        while expected in held:
            released.append(held.pop(expected))
            expected += 1

        self.next_expected[p.sender] = expected
        return released, False

    def held_count(self) -> int:
        return sum(len(h) for h in self.held.values())
