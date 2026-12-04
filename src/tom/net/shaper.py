"""Link shaper: per-link one-way delay, jitter and optional reordering.

Used by the simulator and, on EC2, by the node transport to inject delays
deterministically (fixed seed) for the scenarios marked "Teste" in the PRD.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

Matrix = dict[tuple[int, int], float]

VIRGINIA = (1, 2, 3, 4)
OREGON = (5, 6, 7, 8)


def _matrix(nodes, same_region_ms: float, cross_region_ms: float) -> Matrix:
    def region(n):
        return 0 if n in VIRGINIA else 1

    return {
        (a, b): same_region_ms if region(a) == region(b) else cross_region_ms for a in nodes for b in nodes if a != b
    }


# PRD §7: one-way latencies used until the measured matrix replaces them.
INTRA_MS: Matrix = _matrix(VIRGINIA, 1.0, 1.0)
INTER_MS: Matrix = _matrix(VIRGINIA + OREGON, 1.0, 35.0)


def load_matrix(path: str | Path) -> Matrix:
    """Reads docs/resultados/latency-matrix.json: {"src->dst": one_way_ms, ...}."""
    data = json.loads(Path(path).read_text())
    out: Matrix = {}
    for k, v in data["one_way_ms"].items():
        a, b = k.split("->")
        out[(int(a), int(b))] = float(v)
    return out


class LinkShaper:
    """Per-link delay model with a fixed seed.

    Args:
        seed: Seed of the random generator; same seed, same delays.
        base_ms: One-way base delay per ordered pair; missing pairs count as 0 ms.
        jitter_ms: Extra uniform delay in ``[0, jitter_ms]``.
        reorder: Extra per-packet delay (up to 3x the base) that breaks order inside a link.
        overrides: Base delays that replace ``base_ms`` for given pairs (I4, X4).
        first_packet_delay: Extra delay for the first packet only of given links (X3a/X3b): the
            next packet on that link (e.g. an ACK) overtakes it, deterministically.
    """

    def __init__(
        self,
        seed: int,
        base_ms: Matrix,
        jitter_ms: float = 0.0,
        reorder: bool = False,
        overrides: Matrix | None = None,
        first_packet_delay: Matrix | None = None,
    ) -> None:
        self.seed = seed
        self.base_ms = dict(base_ms)
        self.jitter_ms = jitter_ms
        self.reorder = reorder
        self.overrides = dict(overrides or {})
        self.first_packet_delay = dict(first_packet_delay or {})
        self._sent: dict[tuple[int, int], int] = {}
        self._rng = random.Random(seed)

    def base(self, src: int, dst: int) -> float:
        """Returns the base one-way delay of a link in ms."""
        if (src, dst) in self.overrides:
            return self.overrides[(src, dst)]
        return self.base_ms.get((src, dst), 0.0)

    def delay(self, src: int, dst: int) -> float:
        """Draws the delay of the next packet on a link, in ms."""
        d = self.base(src, dst)
        n = self._sent.get((src, dst), 0)
        self._sent[(src, dst)] = n + 1
        if n == 0:
            d += self.first_packet_delay.get((src, dst), 0.0)
        if self.jitter_ms:
            d += self._rng.uniform(0.0, self.jitter_ms)
        if self.reorder:
            # Extra per-packet delay (total up to 3x the base) breaks order inside the link.
            d += self._rng.uniform(0.0, 2.0 * max(d, 1.0))
        return d
