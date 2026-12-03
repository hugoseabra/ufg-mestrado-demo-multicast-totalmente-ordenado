"""Mutex nodes over a SimNetwork (E2)."""

from __future__ import annotations

from collections.abc import Callable

from tom.app.mutex import Mutex
from tom.core.events import Event, Output
from tom.core.packet import Packet
from tom.net.shaper import LinkShaper
from tom.runner.metrics import NodeResult, RunResult
from tom.sim.network import SimNetwork


class MutexCluster:
    """Mutex processes over a simulated network (E2).

    Args:
        members: Node ids.
        coordinated: Fig. 5.10 algorithm (True) or the uncoordinated control (False).
        shaper: Link delays.
        cs_ms: Time each process stays in the critical section.
    """

    def __init__(self, members: list[int], coordinated: bool, shaper: LinkShaper, cs_ms: float = 50.0) -> None:
        self.members = sorted(members)
        self.cs_ms = cs_ms
        self.net = SimNetwork(shaper)
        self.requests = 0
        self.nodes = {m: Mutex(m, self.members, coordinated, wall=self._wall) for m in self.members}
        self.events: dict[int, list[Event]] = {m: [] for m in self.members}
        for m in self.members:
            self.net.register(m, self._receiver(m))

    def _wall(self) -> float:
        return self.net.now_ms / 1000.0

    def _receiver(self, node: int) -> Callable[[Packet], None]:
        def handle(p: Packet) -> None:
            self._apply(node, self.nodes[node].receive(p))

        return handle

    def _apply(self, node: int, out: Output) -> None:
        self.events[node] += out.events
        for p in out.send:
            for dst in self.members:
                if dst != node:
                    self.net.send(node, dst, p)
        for dst, p in out.direct:
            self.net.send(node, dst, p)
        if any(e.kind == "CS_ENTER" for e in out.events):
            # Stay in the critical section for cs_ms, then release.
            self.net.schedule(self.net.now_ms + self.cs_ms, lambda: self._apply(node, self.nodes[node].release()))

    def request(self, at_ms: float, node: int) -> None:
        """Schedules a critical-section request on a node at a virtual time."""

        def fire():
            self.requests += 1
            self._apply(node, self.nodes[node].request())

        self.net.schedule(at_ms, fire)

    def run(self, mode: str = "tom") -> RunResult:
        """Runs until idle and returns each process's entries and events."""
        self.net.run_until_idle()
        nodes = {
            m: NodeResult(
                node=m,
                arrivals=[],
                log=list(mx.entries),
                balance=None,
                log_hash="",
                events=list(self.events[m]),
                max_queue=mx.max_queue,
                fifo_held=0,
            )
            for m, mx in self.nodes.items()
        }
        return RunResult(nodes=nodes, packets=self.net.packets, mode=mode, multicasts=self.requests)


def run_mutex_sim(sc, mode: str, shaper: LinkShaper) -> RunResult:
    """Runs an E2-style scenario: ``tom`` = coordinated, ``naive`` = uncoordinated."""
    c = MutexCluster(sc.members, coordinated=(mode == "tom"), shaper=shaper)
    for op in sc.workload:
        c.request(op.at_ms, op.node)
    r = c.run(mode)
    r.meta.update({"scenario": sc.id})
    return r
