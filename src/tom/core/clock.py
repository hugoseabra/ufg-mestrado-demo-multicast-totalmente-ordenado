"""Lamport logical clock (Distributed Systems, 4th ed., §5.2.1, p. 258-260; used by §5.2, p. 262)."""


class LamportClock:
    """Lamport logical clock (§5.2.1, p. 258-260).

    Args:
        initial: Starting value; slide 14 uses 5, 4, 8 and 7.
    """

    def __init__(self, initial: int = 0) -> None:
        self.value = initial

    def tick_send(self) -> int:
        """Before sending (or any local event): C <- C + 1 (p. 260, step 1)."""
        self.value += 1
        return self.value

    def tick_receive(self, ts: int) -> int:
        """On receipt: C <- max(C, ts) + 1 (p. 260, steps 2-3)."""
        self.value = max(self.value, ts) + 1
        return self.value
