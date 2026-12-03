"""PRD §8: 200 seeds, 3 to 8 nodes, up to 50 operations per node, random delays and
reordering, FIFO on — the six invariants hold in every run."""

import random

import pytest

from tom.net.shaper import INTER_MS, LinkShaper
from tom.runner import invariants as inv
from tom.sim.cluster import SimCluster

OPS = [{"op": "deposit", "amount": "10.00"}, {"op": "interest", "percent": "1"}]


def random_run(seed):
    rng = random.Random(seed)
    n = rng.randint(3, 8)
    members = list(range(1, n + 1))
    shaper = LinkShaper(seed=seed, base_ms=INTER_MS, jitter_ms=rng.uniform(0, 20), reorder=rng.random() < 0.5)
    initial = {m: rng.randint(0, 10) for m in members}
    c = SimCluster(members, "tom", True, initial, rng.random() < 0.3, "account", shaper)
    for m in members:
        for _ in range(rng.randint(1, 50)):
            c.op(rng.uniform(0, 500), m, rng.choice(OPS))
    return c.run()


@pytest.mark.slow
@pytest.mark.parametrize("seed", range(200))
def test_invariants_hold(seed):
    assert inv.check_tom(random_run(seed)) == []
