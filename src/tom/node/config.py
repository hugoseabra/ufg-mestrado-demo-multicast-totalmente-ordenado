"""Node configuration (/etc/tom/node.yaml), validated with pydantic."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from tom.linkmap import LinkMap


class ShaperConfig(BaseModel):
    """Link-injection settings of a node (off by default on EC2)."""

    model_config = ConfigDict(extra="ignore")

    enabled: bool = False
    seed: int = 0
    jitter_ms: float = 0.0
    reorder: bool = False
    overrides: LinkMap = Field(default_factory=dict)
    first_packet_delay: LinkMap = Field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict | None) -> ShaperConfig:
        """Builds the settings from a YAML/JSON mapping (None means injection off)."""
        return cls.model_validate(d or {})

    def to_dict(self) -> dict:
        """Serializes for the control API (link maps as ``{"src->dst": ms}``)."""
        return self.model_dump()


class NodeConfig(BaseModel):
    """Configuration of one replica, read from ``/etc/tom/node.yaml``.

    Assignments are validated too, so ``POST /reset`` cannot set an unknown mode or app.
    """

    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    node_id: int
    region: str = ""
    zone: str = ""
    protocol_port: int = 7000
    control_port: int = 7100
    listen_host: str = "0.0.0.0"
    peers: dict[int, str] = Field(default_factory=dict)  # id -> "host" or "host:port"
    mode: Literal["naive", "tom"] = "tom"
    fifo: bool = True
    implicit_ack: bool = False
    initial_clock: int = 0
    app: Literal["account", "mutex"] = "account"
    cs_ms: float = 50.0
    shaper: ShaperConfig = Field(default_factory=ShaperConfig)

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
        return cls.model_validate({**d, "peers": d.get("peers") or {}})

    @classmethod
    def load(cls, path: str | Path) -> NodeConfig:
        """Reads and validates a config file."""
        return cls.from_dict(yaml.safe_load(Path(path).read_text()))
