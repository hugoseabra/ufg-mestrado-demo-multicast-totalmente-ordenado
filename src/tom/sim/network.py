"""Discrete-event network with virtual time in milliseconds (tests only)."""

from __future__ import annotations

import heapq
import itertools
from collections.abc import Callable

from tom.core.packet import Packet
from tom.net.shaper import LinkShaper


class SimNetwork:
    """Event queue with virtual time in ms; delivers packets after the shaper's delay."""

    def __init__(self, shaper: LinkShaper) -> None:
        self.shaper = shaper
        self.now_ms = 0.0
        self._queue: list[tuple[float, int, Callable[[], None]]] = []
        self._counter = itertools.count()
        self._handlers: dict[int, Callable[[Packet], None]] = {}
        self.packets = 0

    def register(self, node: int, handler: Callable[[Packet], None]) -> None:
        """Sets the function that receives packets addressed to ``node``."""
        self._handlers[node] = handler

    def schedule(self, at_ms: float, fn: Callable[[], None]) -> None:
        """Runs ``fn`` at virtual time ``at_ms``."""
        heapq.heappush(self._queue, (at_ms, next(self._counter), fn))

    def send(self, src: int, dst: int, packet: Packet) -> None:
        """Sends a packet from ``src`` to ``dst``; it arrives after the drawn delay."""
        self.packets += 1
        arrival = self.now_ms + self.shaper.delay(src, dst)
        self.schedule(arrival, lambda: self._handlers[dst](packet))

    def run_until_idle(self) -> None:
        """Processes events in time order until none is left."""
        while self._queue:
            at, _, fn = heapq.heappop(self._queue)
            self.now_ms = max(self.now_ms, at)
            fn()
