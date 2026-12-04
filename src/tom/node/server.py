"""Node process: middleware + application + TCP transport + HTTP control API (PRD RF-11).

Run: python -m tom.node.server --config /etc/tom/node.yaml
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import time
from typing import Literal, cast

import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from tom.app.account import Account, log_hash
from tom.app.mutex import Mutex
from tom.core.events import Output
from tom.core.middleware import Middleware, Mode
from tom.core.packet import Packet
from tom.net.shaper import LinkShaper
from tom.net.tcp import TcpTransport
from tom.node.config import NodeConfig, ShaperConfig

MIN_LEAD_S = 0.05


class ScheduleBody(BaseModel):
    """Body of ``POST /schedule``: an operation and the exact wall-clock time to fire it."""

    at_wall: float
    payload: dict


class HaltBody(BaseModel):
    """Body of ``POST /halt``: crash-stop now (empty) or at an exact wall-clock instant."""

    at_wall: float | None = None


class ResetBody(BaseModel):
    """Body of ``POST /reset``: settings to change; omitted fields keep their value."""

    mode: Literal["naive", "tom"] | None = None
    fifo: bool | None = None
    implicit_ack: bool | None = None
    initial_clock: int | None = None
    app: Literal["account", "mutex"] | None = None
    shaper: dict | None = None
    members: list[int] | None = None


def make_shaper(sc: ShaperConfig) -> LinkShaper | None:
    """Builds the node's link shaper; on EC2 the real network is the base delay."""
    if not sc.enabled:
        return None
    # On EC2 the real network is the base; the shaper only adds injected delay.
    return LinkShaper(
        seed=sc.seed,
        base_ms={},
        jitter_ms=sc.jitter_ms,
        reorder=sc.reorder,
        overrides=sc.overrides,
        first_packet_delay=sc.first_packet_delay,
    )


class NodeRuntime:
    """State of one replica process: protocol, application, transport and timers.

    Args:
        cfg: Node configuration.
    """

    def __init__(self, cfg: NodeConfig) -> None:
        self.cfg = cfg
        self.transport = TcpTransport(cfg, self.on_packet, make_shaper(cfg.shaper))
        self._timers: list[asyncio.TimerHandle] = []
        self._pending_ops: list[float] = []
        self.halted = False
        self.members = cfg.members
        self._build()

    def _build(self) -> None:
        c = self.cfg
        self.events: list[dict] = []
        self.account = Account()
        self.mw: Middleware | None = None
        self.mutex: Mutex | None = None
        if c.app == "mutex":
            self.mutex = Mutex(c.node_id, self.members, coordinated=(c.mode == "tom"), initial_clock=c.initial_clock)
        else:
            self.mw = Middleware(
                c.node_id,
                self.members,
                cast(Mode, c.mode),
                fifo=c.fifo,
                initial_clock=c.initial_clock,
                implicit_ack=c.implicit_ack,
            )
        self.packets_at_reset = self.transport.packets_sent

    # -- protocol ---------------------------------------------------------------
    def _will_multicast(self) -> bool:
        now = time.time()
        return any(now <= t <= now + 0.001 for t in self._pending_ops)

    def on_packet(self, p: Packet) -> None:
        """Feeds a packet from the network into the protocol (ignored while halted)."""
        if self.halted:  # crash-stop: a halted node neither processes nor answers (X5)
            return
        if self.mutex is not None:
            self._apply(self.mutex.receive(p))
        else:
            assert self.mw is not None
            self._apply(self.mw.receive(p, will_multicast=self._will_multicast()))

    def _apply(self, out: Output) -> None:
        if self.halted:
            return
        self.events += [e.to_dict() for e in out.events]
        for p in out.deliver:
            self.account.apply(p)
        for p in out.send:
            for peer in self.members:  # only the run's group, not every configured peer
                if peer != self.cfg.node_id:
                    self.transport.send_to(peer, p)
        for dst, p in out.direct:
            self.transport.send_to(dst, p)
        if self.mutex is not None and any(e.kind == "CS_ENTER" for e in out.events):
            mutex = self.mutex
            loop = asyncio.get_running_loop()
            self._timers.append(loop.call_later(self.cfg.cs_ms / 1000.0, lambda: self._apply(mutex.release())))

    def fire(self, at_wall: float, payload: dict) -> None:
        """Runs a scheduled operation: multicast for the account, request for the mutex."""
        if at_wall in self._pending_ops:
            self._pending_ops.remove(at_wall)
        if self.mutex is not None:
            self._apply(self.mutex.request())
        else:
            assert self.mw is not None
            self._apply(self.mw.multicast(payload))

    def schedule(self, at_wall: float, payload: dict) -> None:
        """Schedules an operation for an exact wall-clock instant.

        Raises:
            HTTPException: 409 if the node is halted or the instant is in the past (or under 50 ms away),
                instead of firing late in silence.
        """
        now = time.time()
        if self.halted:
            raise HTTPException(409, "node is halted")
        if at_wall < now + MIN_LEAD_S:
            late = now - at_wall
            raise HTTPException(409, f"at_wall is {late:.3f} s in the past (or too close); refusing to fire late")
        self._pending_ops.append(at_wall)
        loop = asyncio.get_running_loop()
        self._timers.append(loop.call_later(at_wall - now, self.fire, at_wall, payload))

    def reset(self, body: ResetBody) -> None:
        """Cancels timers, drops untransmitted packets, applies new settings and rebuilds the state."""
        for t in self._timers:
            t.cancel()
        self._timers.clear()
        self._pending_ops.clear()
        self.transport.clear()
        self.halted = False
        for name in ("mode", "fifo", "implicit_ack", "initial_clock", "app"):
            v = getattr(body, name)
            if v is not None:
                setattr(self.cfg, name, v)
        if body.members is not None:
            if self.cfg.node_id not in body.members or not set(body.members) <= set(self.cfg.members):
                raise HTTPException(400, f"members {body.members} must include this node and be configured peers")
            self.members = sorted(body.members)
        if body.shaper is not None:
            self.cfg.shaper = ShaperConfig.from_dict(body.shaper)
        self.transport.set_shaper(make_shaper(self.cfg.shaper))
        self._build()

    def halt(self) -> None:
        """Crash-stop (X5): the node stops processing and sending until the next reset."""
        for t in self._timers:
            t.cancel()
        self._timers.clear()
        self._pending_ops.clear()
        self.halted = True

    def schedule_halt(self, at_wall: float) -> None:
        """Schedules the crash-stop for an exact wall-clock instant, like an operation (X5).

        Raises:
            HTTPException: 409 if the instant is in the past or under 50 ms away.
        """
        now = time.time()
        if at_wall < now + MIN_LEAD_S:
            raise HTTPException(409, f"halt at_wall is {now - at_wall:.3f} s in the past (or too close)")
        loop = asyncio.get_running_loop()
        self._timers.append(loop.call_later(at_wall - now, self.halt))

    def state(self) -> dict:
        """Snapshot for the runner and the panel (clock, queue, logs, balance, counters)."""
        c = self.cfg
        if self.mutex is not None:
            m = self.mutex
            return {
                "node": c.node_id,
                "region": c.region,
                "zone": c.zone,
                "mode": c.mode,
                "app": c.app,
                "clock": m.clock,
                "balance": None,
                "queue": [[*list(k), kind] for k, kind in m.queue],
                "log": [list(k) for k in m.entries],
                "log_hash": log_hash(m.entries),
                "arrivals": [],
                "in_cs": m.in_cs,
                "fifo_held": 0,
                "held": 0,
                "max_queue": m.max_queue,
                "packets": self.transport.packets_sent - self.packets_at_reset,
                "halted": self.halted,
            }
        mw = self.mw
        assert mw is not None
        return {
            "node": c.node_id,
            "region": c.region,
            "zone": c.zone,
            "mode": c.mode,
            "app": c.app,
            "clock": mw.clock,
            "balance": str(self.account.balance),
            "queue": mw.queue.snapshot(),
            "log": [list(k) for k in mw.log],
            "log_hash": log_hash(mw.log),
            "arrivals": [list(k) for k in mw.arrivals],
            "fifo_held": mw.fifo_held,
            "held": mw.fifo.held_count(),
            "max_queue": mw.max_queue,
            "packets": self.transport.packets_sent - self.packets_at_reset,
            "fifo": c.fifo,
            "implicit_ack": c.implicit_ack,
            "shaper": c.shaper.to_dict(),
            "halted": self.halted,
        }


def build_app(rt: NodeRuntime) -> FastAPI:
    """Creates the FastAPI control API of a node."""
    app = FastAPI(title=f"tom node {rt.cfg.node_id}")

    @app.get("/health")
    async def health():
        return {"ok": True, "node": rt.cfg.node_id}

    @app.post("/schedule", status_code=202)
    async def schedule(body: ScheduleBody):
        rt.schedule(body.at_wall, body.payload)
        return {"scheduled": body.at_wall}

    @app.get("/state")
    async def state():
        return rt.state()

    @app.get("/events")
    async def events(since: int = 0):
        return rt.events[since:]

    @app.post("/reset")
    async def reset(body: ResetBody):
        rt.reset(body)
        return rt.state()

    @app.post("/halt")
    async def halt(body: HaltBody | None = None):
        if body is None or body.at_wall is None:
            rt.halt()
            return {"halted": True}
        rt.schedule_halt(body.at_wall)
        return {"halt_at": body.at_wall}

    @app.post("/mutex/request", status_code=202)
    async def mutex_request():
        if rt.mutex is None:
            raise HTTPException(400, "node is not running the mutex app")
        rt.fire(time.time(), {})
        return {"ok": True}

    return app


async def serve(cfg: NodeConfig) -> None:
    """Runs the transport and the control API on one asyncio loop."""
    rt = NodeRuntime(cfg)
    await rt.transport.start()
    server = uvicorn.Server(
        uvicorn.Config(build_app(rt), host=cfg.listen_host, port=cfg.control_port, log_level="warning", loop="asyncio")
    )
    await server.serve()
    await rt.transport.stop()


def main() -> None:
    """Command line entry point: ``python -m tom.node.server --config <path>``."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    asyncio.run(serve(NodeConfig.load(args.config)))


if __name__ == "__main__":
    main()
