"""Task 17: the simulator with the latency matrix measured on AWS predicts what AWS showed."""

from pathlib import Path

import pytest

from tom.net.shaper import OREGON, VIRGINIA, load_matrix
from tom.runner.metrics import latency_ms
from tom.runner.scenario import load_scenario
from tom.runner.sim_target import run_sim

ROOT = Path(__file__).resolve().parents[2]
MATRIX = ROOT / "docs" / "resultados" / "latency-matrix.json"

pytestmark = pytest.mark.skipif(not MATRIX.exists(), reason="run `make measure` on AWS first")


def cross_mean(m):
    v = [m[(a, b)] for a in VIRGINIA for b in OREGON] + [m[(b, a)] for a in VIRGINIA for b in OREGON]
    return sum(v) / len(v)


def test_x2_with_measured_matrix():
    m = load_matrix(MATRIX)
    sc = load_scenario(ROOT / "scenarios" / "x2.yaml")
    r = run_sim(sc, "tom", matrix=m)
    key = r.nodes[1].log[0]
    cross = cross_mean(m)
    # Neighbor at <1 ms still waits for a round trip to Oregon (hypothesis 2, PRD §7).
    assert abs(latency_ms(r, key, 2) - 2 * cross) <= 5
    assert abs(latency_ms(r, key, 1) - 2 * cross) <= 5
    assert abs(latency_ms(r, key, 5) - cross) <= 5


def test_x1_with_measured_matrix_still_diverges_and_converges():
    m = load_matrix(MATRIX)
    sc = load_scenario(ROOT / "scenarios" / "x1.yaml")
    naive, tom = run_sim(sc, "naive", matrix=m), run_sim(sc, "tom", matrix=m)
    assert {str(n.balance) for n in naive.nodes.values()} == {"1111.00", "1110.00"}
    assert len({n.log_hash for n in tom.nodes.values()}) == 1
