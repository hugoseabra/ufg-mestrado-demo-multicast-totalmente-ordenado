"""Observable events emitted by the middleware (used by reports and the panel)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Literal

from tom.core.packet import MsgKey, Packet

EventKind = Literal["SEND", "RECV", "FIFO_HELD", "QUEUED", "DELIVERED", "DROPPED", "CS_ENTER", "CS_EXIT"]


@dataclass
class Event:
    """Something a node observed, with its Lamport clock and wall-clock time (PRD RF-10).

    Attributes:
        kind: SEND, RECV, FIFO_HELD, QUEUED, DELIVERED, DROPPED, CS_ENTER or CS_EXIT.
        node: Node where it happened.
        clock: Lamport clock right after the event.
        key: Key ``(ts, sender)`` of the packet involved.
        packet_kind: MSG, ACK, ENTER or RELEASE.
        wall: Wall-clock seconds (virtual in the simulator).
        peer: Sender of a received packet.
        ref: Message acknowledged by an ACK.
    """

    kind: EventKind
    node: int
    clock: int
    key: MsgKey | None
    packet_kind: str | None
    wall: float
    peer: int | None = None  # sender of the packet for RECV/FIFO_HELD/DROPPED
    ref: MsgKey | None = None  # acknowledged message for ACK packets

    def to_dict(self) -> dict:
        """Serializes to a JSON-friendly dict (tuples become lists)."""
        d = asdict(self)
        for k in ("key", "ref"):
            if d[k] is not None:
                d[k] = list(d[k])
        return d

    @classmethod
    def from_dict(cls, d: dict) -> Event:
        """Rebuilds an event serialized by :meth:`to_dict`."""
        d = dict(d)
        for k in ("key", "ref"):
            if d.get(k) is not None:
                d[k] = tuple(d[k])
        return cls(**d)


@dataclass
class Output:
    """Result of one middleware step. Every packet in `send` goes to all other members."""

    send: list[Packet]
    deliver: list[Packet]
    events: list[Event]
    direct: list[tuple[int, Packet]] = field(default_factory=list)  # (destination, packet)

    @classmethod
    def empty(cls) -> Output:
        """Returns an output with nothing to send, deliver or report."""
        return cls([], [], [])

    def extend(self, other: Output) -> None:
        """Appends everything from another output to this one."""
        self.send += other.send
        self.deliver += other.deliver
        self.events += other.events
        self.direct += other.direct
