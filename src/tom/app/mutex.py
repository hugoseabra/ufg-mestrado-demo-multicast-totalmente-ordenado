"""Mutual exclusion with totally ordered requests (§5.2, Note 5.3 and Fig. 5.10, p. 264-266).

To enter, a process puts ENTER (clock, procID) in its own queue and sends it to
all. Whoever receives an ENTER queues it and always answers the requester with
an ACK (the book's ALLOW). A process enters when its own ENTER is the smallest
request in its queue and it has heard, from every other process, a message
newer than that request. On leaving it clears its queue of ACKs and sends
RELEASE; receivers drop the releaser's request. Messages older than our own
request are ignored, so a late ACK from a past round never blocks the head
(p. 266). Cost: 3·(N−1) messages per entry and exit.

coordinated=False is the negative control (design §7): enter as soon as asked.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from tom.core.clock import LamportClock
from tom.core.events import Event, EventKind, Output
from tom.core.packet import MsgKey, Packet


class Mutex:
    """One process of the mutual-exclusion algorithm of Fig. 5.10.

    Args:
        node_id: This process's id.
        members: Ids of every process in the group, including this one.
        coordinated: False for the uncoordinated control (enter on request).
        initial_clock: Starting Lamport clock.
        wall: Wall-clock source for events (virtual time in the simulator).
    """

    def __init__(
        self,
        node_id: int,
        members: list[int],
        coordinated: bool,
        initial_clock: int = 0,
        wall: Callable[[], float] = time.time,
    ) -> None:
        self.node_id = node_id
        self.members = sorted(members)
        self.others = [m for m in self.members if m != node_id]
        self.coordinated = coordinated
        self.initial_clock = initial_clock
        self.wall = wall
        self.reset()

    def reset(self) -> None:
        """Returns to the initial state: initial clock, empty queue, outside the critical section."""
        self._clock = LamportClock(self.initial_clock)
        self._seq = 0
        self.queue: list[tuple[MsgKey, str]] = []  # ((ts, sender), kind), all received messages
        self.my_request: MsgKey | None = None
        self.in_cs = False
        self.entries: list[MsgKey] = []
        self.max_queue = 0

    @property
    def clock(self) -> int:
        """Current Lamport clock value."""
        return self._clock.value

    def _next_seq(self) -> int:
        s = self._seq
        self._seq += 1
        return s

    def _event(
        self,
        kind: EventKind,
        key: MsgKey | None = None,
        packet_kind: str | None = None,
        peer: int | None = None,
        ref: MsgKey | None = None,
    ) -> Event:
        return Event(kind, self.node_id, self.clock, key, packet_kind, self.wall(), peer, ref)

    def request(self) -> Output:
        """Asks for the critical section: queue ENTER locally and send it to every other process.

        Returns:
            The ENTER to broadcast, and a CS_ENTER event if entry is already allowed.
        """
        out = Output.empty()
        ts = self._clock.tick_send()
        self.my_request = (ts, self.node_id)
        if not self.coordinated:
            self._enter(out)
            return out
        p = Packet(sender=self.node_id, seq=self._next_seq(), ts=ts, kind="ENTER")
        self.queue.append((p.key, "ENTER"))
        out.send.append(p)
        out.events.append(self._event("SEND", p.key, "ENTER"))
        self._try_enter(out)
        return out

    def receive(self, p: Packet) -> Output:
        """Handles ENTER, ACK or RELEASE from another process.

        An ENTER is always answered with a direct ACK to its sender.

        Returns:
            The direct ACK (if any) and a CS_ENTER event if this process may now enter.
        """
        out = Output.empty()
        self._clock.tick_receive(p.ts)
        out.events.append(self._event("RECV", p.key, p.kind, peer=p.sender, ref=p.ref))
        if p.kind == "RELEASE":
            self.queue = [(k, kind) for k, kind in self.queue if not (kind == "ENTER" and k[1] == p.sender)]
        self.queue.append((p.key, p.kind))
        self.max_queue = max(self.max_queue, sum(1 for _, k in self.queue if k == "ENTER"))
        if p.kind == "ENTER":
            ts = self._clock.tick_send()
            ack = Packet(sender=self.node_id, seq=self._next_seq(), ts=ts, kind="ACK", ref=p.key)
            out.direct.append((p.sender, ack))
            out.events.append(self._event("SEND", ack.key, "ACK", ref=p.key))
        self._try_enter(out)
        return out

    def _try_enter(self, out: Output) -> None:
        if self.in_cs or self.my_request is None or not self.coordinated:
            return
        mine = self.my_request
        requests = sorted(k for k, kind in self.queue if kind == "ENTER")
        if not requests or requests[0] != mine:
            return
        heard = {k[1] for k, _ in self.queue if k > mine and k[1] != self.node_id}
        if heard >= set(self.others):
            self._enter(out)

    def _enter(self, out: Output) -> None:
        assert self.my_request is not None
        self.in_cs = True
        self.entries.append(self.my_request)
        out.events.append(self._event("CS_ENTER", self.my_request, "ENTER"))

    def release(self) -> Output:
        """Leaves the critical section, clears stale ACKs and broadcasts RELEASE.

        Returns:
            The RELEASE to broadcast and a CS_EXIT event; empty if not in the critical section.
        """
        out = Output.empty()
        if not self.in_cs:
            return out
        self.in_cs = False
        out.events.append(self._event("CS_EXIT", self.my_request, "ENTER"))
        mine, self.my_request = self.my_request, None
        if not self.coordinated:
            return out
        # Fig. 5.10: drop our request and every non-request message (stale ACKs).
        self.queue = [(k, kind) for k, kind in self.queue if kind == "ENTER" and k != mine]
        ts = self._clock.tick_send()
        p = Packet(sender=self.node_id, seq=self._next_seq(), ts=ts, kind="RELEASE", ref=mine)
        out.send.append(p)
        out.events.append(self._event("SEND", p.key, "RELEASE", ref=mine))
        return out
