"""TCP transport: one persistent connection per ordered pair of nodes (node i opens
to j), one JSON packet per line. Multicast = reliable point-to-point sends over
TCP, as the book describes (§8.4, p. 527)."""
from __future__ import annotations

import asyncio
import logging
from typing import Callable

from tom.core.packet import Packet
from tom.net.shaper import LinkShaper
from tom.node.config import NodeConfig

log = logging.getLogger("tom.tcp")


class TcpTransport:
    def __init__(self, cfg: NodeConfig, on_packet: Callable[[Packet], None],
                 shaper: LinkShaper | None = None) -> None:
        self.cfg = cfg
        self.on_packet = on_packet
        self.shaper = shaper
        self.packets_sent = 0
        self._queues: dict[int, asyncio.Queue[str]] = {}
        self._tasks: list[asyncio.Task] = []
        self._delayed: set[asyncio.TimerHandle] = set()
        self._server: asyncio.base_events.Server | None = None

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._serve, self.cfg.listen_host, self.cfg.protocol_port)
        for peer in self.cfg.peers:
            self._queues[peer] = asyncio.Queue()
            self._tasks.append(asyncio.create_task(self._writer(peer)))

    async def stop(self) -> None:
        for t in self._tasks:
            t.cancel()
        if self._server:
            self._server.close()

    # -- incoming --------------------------------------------------------------
    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            while line := await reader.readline():
                try:
                    self.on_packet(Packet.from_json(line.decode()))
                except Exception:  # a malformed line must not kill the connection
                    log.exception("bad packet %r", line[:200])
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            writer.close()

    # -- outgoing ---------------------------------------------------------------
    def set_shaper(self, shaper: LinkShaper | None) -> None:
        self.shaper = shaper

    def send_to(self, peer: int, p: Packet) -> None:
        line = p.to_json() + "\n"
        self.packets_sent += 1
        q = self._queues[peer]
        delay = self.shaper.delay(self.cfg.node_id, peer) if self.shaper else 0.0
        if delay > 0:
            handle = None

            def release() -> None:
                self._delayed.discard(handle)
                q.put_nowait(line)

            handle = asyncio.get_running_loop().call_later(delay / 1000.0, release)
            self._delayed.add(handle)
        else:
            q.put_nowait(line)

    def clear(self) -> None:
        """Drops every line not yet written (queued or held by the shaper). Called on reset so a
        packet from the previous run never reaches a node whose FIFO counters restarted."""
        for h in self._delayed:
            h.cancel()
        self._delayed.clear()
        for q in self._queues.values():
            while not q.empty():
                q.get_nowait()

    def send_all(self, p: Packet) -> None:
        for peer in self.cfg.peers:
            self.send_to(peer, p)

    async def _writer(self, peer: int) -> None:
        """Connects with backoff (0.1 s .. 2 s) and never drops a queued line: a line whose
        write failed is resent after reconnecting (a duplicate is dropped by the receiver's FIFO)."""
        q = self._queues[peer]
        backoff = 0.1
        pending: str | None = None
        while True:
            try:
                host, port = self.cfg.peer_address(peer)
                _, writer = await asyncio.open_connection(host, port)
                backoff = 0.1
                while True:
                    if pending is None:
                        pending = await q.get()
                    writer.write(pending.encode())
                    await writer.drain()
                    pending = None
            except asyncio.CancelledError:
                raise
            except OSError:
                await asyncio.sleep(backoff)
                backoff = min(2.0, backoff * 2)
