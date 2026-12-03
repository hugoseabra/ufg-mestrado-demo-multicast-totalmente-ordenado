"""Node configuration (/etc/tom/node.yaml)."""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from pathlib import Path

import yaml


@dataclass
class ShaperConfig:
    """Link-injection settings of a node (off by default on EC2)."""

    enabled: bool = False
    seed: int = 0
    jitter_ms: float = 0.0
    reorder: bool = False
    overrides: dict[tuple[int, int], float] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict | None) -> ShaperConfig:
        """Reads overrides given as a list of ``{src, dst, ms}`` or a ``{"src->dst": ms}`` map."""
        d = dict(d or {})
        ov = d.pop("overrides", {}) or {}
        if isinstance(ov, list):
            ov = {(int(o["src"]), int(o["dst"])): float(o["ms"]) for o in ov}
        else:
            ov = {tuple(int(x) for x in str(k).split("->")): float(v) for k, v in ov.items()}
        return cls(overrides=ov, **{k: v for k, v in d.items() if k in {"enabled", "seed", "jitter_ms", "reorder"}})

    def to_dict(self) -> dict:
        """Serializes for the control API."""
        return {
            "enabled": self.enabled,
            "seed": self.seed,
            "jitter_ms": self.jitter_ms,
            "reorder": self.reorder,
            "overrides": {f"{a}->{b}": ms for (a, b), ms in self.overrides.items()},
        }


@dataclass
class NodeConfig:
    """Configuration of one replica, read from ``/etc/tom/node.yaml``."""

    node_id: int
    region: str = ""
    zone: str = ""
    protocol_port: int = 7000
    control_port: int = 7100
    listen_host: str = "0.0.0.0"
    peers: dict[int, str] = field(default_factory=dict)  # id -> "host" or "host:port"
    mode: str = "tom"
    fifo: bool = True
    implicit_ack: bool = False
    initial_clock: int = 0
    app: str = "account"
    cs_ms: float = 50.0
    shaper: ShaperConfig = field(default_factory=ShaperConfig)

    @property
    def members(self) -> list[int]:
        """Every member id, this node included, sorted."""
        return sorted([self.node_id, *self.peers])

    def peer_address(self, peer: int) -> tuple[str, int]:
        """Returns ``(host, port)`` of a peer; the port defaults to this node's protocol port."""
        host = self.peers[peer]
        if ":" in host:
            h, p = host.rsplit(":", 1)
            return h, int(p)
        return host, self.protocol_port

    @classmethod
    def from_dict(cls, d: dict) -> NodeConfig:
        """Builds a config from a parsed YAML/JSON mapping, ignoring unknown keys."""
        d = dict(d)
        d["peers"] = {int(k): str(v) for k, v in (d.get("peers") or {}).items()}
        d["shaper"] = ShaperConfig.from_dict(d.get("shaper"))
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in known})

    @classmethod
    def load(cls, path: str | Path) -> NodeConfig:
        """Reads a config file."""
        return cls.from_dict(yaml.safe_load(Path(path).read_text()))
