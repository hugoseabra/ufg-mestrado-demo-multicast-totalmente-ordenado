"""A group of middleware instances wired to a SimNetwork (tests and demos in simulation)."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal, cast

from tom.app.account import Account, log_hash
from tom.core.events import Output
from tom.core.middleware import Middleware, Mode
from tom.net.shaper import LinkShaper
from tom.runner.metrics import NodeResult, RunResult
from tom.sim.network import SimNetwork


class SimCluster:
    """A group of middleware instances and accounts wired to a simulated network.

    Args:
        members: Node ids.
        mode: ``naive`` or ``tom``.
        fifo: Per-sender FIFO on or off.
        initial_clocks: Starting clock per node (0 when missing).
        implicit_ack: Implicit ACK option (E1).
        app: ``account`` (mutex runs use :class:`MutexCluster`).
        shaper: Link delays.
        initial_balance: Starting balance of every account.
    """

    def __init__(
        self,
        members: list[int],
        mode: str,
        fifo: bool,
        initial_clocks: dict[int, int],
        implicit_ack: bool,
        app: Literal["account", "mutex"],
        shaper: LinkShaper,
        initial_balance: Decimal = Decimal("1000.00"),
    ) -> None:
        self.members = sorted(members)
        self.mode = mode
        self.app = app
        self.net = SimNetwork(shaper)
        self.stopped_at: dict[int, float] = {}
        self.multicasts = 0
        self._op_times: dict[int, list[float]] = {m: [] for m in self.members}

        wall = lambda: self.net.now_ms / 1000.0  # noqa: E731

        self.nodes = {
            m: Middleware(
                m,
                self.members,
                cast(Mode, mode),
                fifo=fifo,
                initial_clock=initial_clocks.get(m, 0),
                implicit_ack=implicit_ack,
                wall=wall,
            )
            for m in self.members
        }
        self.accounts = {m: Account(initial_balance) for m in self.members}
        self.events: dict[int, list] = {m: [] for m in self.members}
        for m in self.members:
            self.net.register(m, self._receiver(m))

    # -- wiring --------------------------------------------------------------
    def _alive(self, node: int) -> bool:
        at = self.stopped_at.get(node)
        return at is None or self.net.now_ms < at

    def _will_multicast(self, node: int) -> bool:
        now = self.net.now_ms
        return any(now <= t <= now + 1.0 for t in self._op_times[node])

    def _receiver(self, node: int):
        def handle(packet):
            if not self._alive(node):
                return
            out = self.nodes[node].receive(packet, will_multicast=self._will_multicast(node))
            self._apply(node, out)

        return handle

    def _apply(self, node: int, out: Output) -> None:
        self.events[node] += out.events
        if self.app == "account":
            for p in out.deliver:
                self.accounts[node].apply(p)
        for p in out.send:
            for dst in self.members:
                if dst != node:
                    self.net.send(node, dst, p)

    # -- scenario API -------------------------------------------------------------
    def op(self, at_ms: float, node: int, payload: dict) -> None:
        """Schedules an operation on a node at a virtual time."""
        self._op_times[node].append(at_ms)

        def fire():
            self._op_times[node].remove(at_ms)
            if not self._alive(node):
                return
            self.multicasts += 1
            self._apply(node, self.nodes[node].multicast(payload))

        self.net.schedule(at_ms, fire)

    def stop(self, at_ms: float, node: int) -> None:
        """Stops a node at a virtual time: from then on it neither sends nor receives."""
        self.stopped_at[node] = at_ms

    def run(self) -> RunResult:
        """Runs until no event is left and returns every replica's result."""
        self.net.run_until_idle()
        nodes = {}
        for m, mw in self.nodes.items():
            acc = self.accounts[m] if self.app == "account" else None
            nodes[m] = NodeResult(
                node=m,
                arrivals=list(mw.arrivals),
                log=list(mw.log),
                balance=acc.balance if acc else None,
                log_hash=log_hash(mw.log),
                events=list(self.events[m]),
                max_queue=mw.max_queue,
                fifo_held=mw.fifo_held,
                stopped=m in self.stopped_at,
                queue=mw.queue.snapshot(),
            )
        return RunResult(nodes=nodes, packets=self.net.packets, mode=self.mode, multicasts=self.multicasts)
