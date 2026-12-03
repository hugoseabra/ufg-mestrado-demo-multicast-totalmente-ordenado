"""Link shaper: per-link one-way delay, jitter and optional reordering.

Used by the simulator and, on EC2, by the node transport to inject delays
deterministically (fixed seed) for the scenarios marked "Teste" in the PRD."""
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
        (a, b): same_region_ms if region(a) == region(b) else cross_region_ms
        for a in nodes
        for b in nodes
        if a != b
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
    def __init__(
        self,
        seed: int,
        base_ms: Matrix,
        jitter_ms: float = 0.0,
        reorder: bool = False,
        overrides: Matrix | None = None,
    ) -> None:
        self.seed = seed
        self.base_ms = dict(base_ms)
        self.jitter_ms = jitter_ms
        self.reorder = reorder
        self.overrides = dict(overrides or {})
        self._rng = random.Random(seed)

    def base(self, src: int, dst: int) -> float:
        if (src, dst) in self.overrides:
            return self.overrides[(src, dst)]
        return self.base_ms.get((src, dst), 0.0)

    def delay(self, src: int, dst: int) -> float:
        d = self.base(src, dst)
        if self.jitter_ms:
            d += self._rng.uniform(0.0, self.jitter_ms)
        if self.reorder:
            # Extra per-packet delay (total up to 3x the base) breaks order inside the link.
            d += self._rng.uniform(0.0, 2.0 * max(d, 1.0))
        return d
