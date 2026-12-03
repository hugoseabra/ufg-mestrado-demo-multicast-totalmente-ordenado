"""Wire packet. Messages are totally ordered by (ts, sender) (§5.2, p. 262-263)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Literal

MsgKey = tuple[int, int]  # (timestamp, sender id)
PacketKind = Literal["MSG", "ACK", "ENTER", "RELEASE"]


@dataclass(frozen=True)
class Packet:
    sender: int
    seq: int
    ts: int
    kind: PacketKind
    ref: MsgKey | None = None
    payload: dict = field(default_factory=dict)

    @property
    def key(self) -> MsgKey:
        return (self.ts, self.sender)

    def to_json(self) -> str:
        return json.dumps(
            {
                "sender": self.sender,
                "seq": self.seq,
                "ts": self.ts,
                "kind": self.kind,
                "ref": list(self.ref) if self.ref is not None else None,
                "payload": self.payload,
            },
            separators=(",", ":"),
            sort_keys=True,
        )

    @classmethod
    def from_json(cls, s: str) -> Packet:
        d = json.loads(s)
        ref = d.get("ref")
        return cls(
            sender=int(d["sender"]),
            seq=int(d["seq"]),
            ts=int(d["ts"]),
            kind=d["kind"],
            ref=(int(ref[0]), int(ref[1])) if ref is not None else None,
            payload=d.get("payload") or {},
        )
