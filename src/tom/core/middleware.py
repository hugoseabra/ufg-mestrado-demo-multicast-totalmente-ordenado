"""Totally ordered multicast middleware (Distributed Systems, 4th ed., §5.2, p. 262-264).

Pure and synchronous: a call takes one input (an application multicast or a
received packet) and returns the packets to send, the messages to deliver and
the events observed. The same object runs in the simulator and on EC2.

mode="naive": deliver on receipt (no ordering beyond FIFO) — the uncoordinated
baseline of Fig. 5.9 (p. 262).
mode="tom": hold-back queue ordered by (ts, sender) + ACK to every member;
deliver the head once every other process has acknowledged it (p. 263).
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Literal

from tom.core.clock import LamportClock
from tom.core.events import Event, EventKind, Output
from tom.core.fifo import FifoBuffer
from tom.core.holdback import HoldBackQueue
from tom.core.packet import MsgKey, Packet, PacketKind

Mode = Literal["naive", "tom"]


class Middleware:
    """Totally ordered multicast for one process, as a pure state machine.

    Args:
        node_id: This process's id.
        members: Ids of every process in the group, including this one.
        mode: ``naive`` (deliver on receipt) or ``tom`` (total order).
        fifo: Enforce per-sender FIFO (on by default, also in naive).
        initial_clock: Starting Lamport clock.
        implicit_ack: Accept any later message as an ACK and skip ACKs before an own multicast (E1).
        wall: Wall-clock source for events.
    """

    def __init__(
        self,
        node_id: int,
        members: list[int],
        mode: Mode,
        fifo: bool = True,
        initial_clock: int = 0,
        implicit_ack: bool = False,
        wall: Callable[[], float] = time.time,
    ) -> None:
        if node_id not in members:
            raise ValueError(f"node {node_id} is not a member of {members}")
        if mode not in ("naive", "tom"):
            raise ValueError(f"unknown mode {mode!r}")
        self.node_id = node_id
        self.members = sorted(members)
        self.mode = mode
        self.fifo_enabled = fifo
        self.initial_clock = initial_clock
        self.implicit_ack = implicit_ack
        self.wall = wall
        self._skip_ack = False
        self.reset()

    # -- state -------------------------------------------------------------
    def reset(self) -> None:
        """Returns to the initial state (clock, FIFO counters, queue, logs)."""
        self._clock = LamportClock(self.initial_clock)
        peers = [m for m in self.members if m != self.node_id]
        self.fifo = FifoBuffer(self.node_id, peers, enabled=self.fifo_enabled)
        everyone = set(self.members)
        self.queue = HoldBackQueue(lambda sender: everyone - {sender})
        self.arrivals: list[MsgKey] = []
        self.log: list[MsgKey] = []
        self.max_queue = 0
        self.fifo_held = 0
        # Highest timestamp received from each peer (implicit ACK, exercise on p. 264).
        self.max_ts_from: dict[int, int] = {}

    @property
    def clock(self) -> int:
        """Current Lamport clock value."""
        return self._clock.value

    def _event(
        self,
        kind: EventKind,
        key: MsgKey | None = None,
        packet_kind: str | None = None,
        peer: int | None = None,
        ref: MsgKey | None = None,
    ) -> Event:
        return Event(kind, self.node_id, self.clock, key, packet_kind, self.wall(), peer, ref)

    # -- application side ----------------------------------------------------
    def multicast(self, payload: dict, kind: PacketKind = "MSG") -> Output:
        """Multicasts an application message (§5.2, p. 263).

        The sender timestamps it, keeps it in its own queue (tom) or delivers it at once (naive).

        Args:
            payload: Application operation.
            kind: Packet kind, MSG for application messages.

        Returns:
            The packet to send to every other member, deliveries and events.
        """
        ts = self._clock.tick_send()  # p. 263: timestamp with the current (incremented) clock
        p = Packet(sender=self.node_id, seq=self.fifo.next_out_seq(), ts=ts, kind=kind, payload=payload)
        out = Output([p], [], [self._event("SEND", p.key, kind)])
        self.arrivals.append(p.key)  # the sender's own replica sees its message first
        if self.mode == "naive":
            self._deliver(p, out)
        else:
            self._enqueue(p, out)  # the sender also queues its own message (p. 263)
            self._deliver_ready(out)
        return out

    # -- network side ------------------------------------------------------------
    def receive(self, p: Packet, will_multicast: bool = False) -> Output:
        # will_multicast: with implicit_ack, the node is about to multicast; that message
        # (higher ts) will acknowledge everything queued so far, so no explicit ACK is sent.
        """Handles a packet from the network.

        The packet passes the FIFO buffer; each released MSG is queued and acknowledged to everyone
        (tom) or delivered (naive); each ACK is recorded. Then the head is delivered while it can be.

        Args:
            p: Packet received.
            will_multicast: With implicit ACKs, this node multicasts next, so no explicit ACK is sent.

        Returns:
            ACKs to send, deliveries and events.
        """
        self._skip_ack = self.implicit_ack and will_multicast
        out = Output.empty()
        released, held = self.fifo.accept(p)
        if held:
            self.fifo_held += 1
            out.events.append(self._event("FIFO_HELD", p.key, p.kind, peer=p.sender, ref=p.ref))
        elif not released:
            out.events.append(self._event("DROPPED", p.key, p.kind, peer=p.sender, ref=p.ref))
        for q in released:
            self._on_packet(q, out)
        if self.mode == "tom":
            self._deliver_ready(out)
        return out

    def _on_packet(self, q: Packet, out: Output) -> None:
        self._clock.tick_receive(q.ts)  # p. 260: C <- max(C, ts) + 1
        out.events.append(self._event("RECV", q.key, q.kind, peer=q.sender, ref=q.ref))
        self.max_ts_from[q.sender] = max(self.max_ts_from.get(q.sender, 0), q.ts)
        if q.kind == "MSG":
            self.arrivals.append(q.key)
            if self.mode == "naive":
                self._deliver(q, out)
                return
            self._enqueue(q, out)
            self.queue.ack(q.key, by=self.node_id)  # our own acknowledgement counts locally
            if self._skip_ack:
                return
            ack_ts = self._clock.tick_send()
            ack = Packet(sender=self.node_id, seq=self.fifo.next_out_seq(), ts=ack_ts, kind="ACK", ref=q.key)
            out.send.append(ack)
            out.events.append(self._event("SEND", ack.key, "ACK", ref=q.key))
        elif q.kind == "ACK" and q.ref is not None:
            self.queue.ack(q.ref, by=q.sender)

    def _enqueue(self, p: Packet, out: Output) -> None:
        self.queue.add(p)
        self.max_queue = max(self.max_queue, len(self.queue))
        out.events.append(self._event("QUEUED", p.key, p.kind))

    def _deliver(self, p: Packet, out: Output) -> None:
        # Delivery is not a clock event in the book's algorithm: the clock does not tick.
        self.log.append(p.key)
        out.deliver.append(p)
        out.events.append(self._event("DELIVERED", p.key, p.kind))

    def _deliver_ready(self, out: Output) -> None:
        """P. 263: deliver the head once it has been acknowledged by every other process."""
        while (head := self.queue.head()) is not None and not self._missing(head):
            self._deliver(self.queue.pop_head(), out)

    def _missing(self, head: Packet) -> list[int]:
        missing = self.queue.missing_acks(head)
        if self.implicit_ack:
            # Slide 13: any message from Pk with a larger timestamp counts as Pk's ACK,
            # because FIFO guarantees nothing older from Pk is still in transit.
            missing = [k for k in missing if self.max_ts_from.get(k, -1) <= head.ts]
        return missing
