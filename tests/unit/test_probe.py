import json

from tom.net.probe import build_matrix, write_matrix
from tom.net.shaper import load_matrix


def test_matrix_format_roundtrip(tmp_path):
    rtts = {(1, 5): [70.0, 72.0, 71.0], (5, 1): [70.4, 70.6, 70.5], (1, 2): [1.0, 1.2, 0.8]}
    m = build_matrix(rtts)
    assert m["one_way_ms"]["1->5"] == 35.5
    assert m["one_way_ms"]["1->2"] == 0.5
    assert m["samples"] == 3
    assert m["method"].startswith("p50")
    path = tmp_path / "latency-matrix.json"
    write_matrix(m, path)
    assert load_matrix(path)[(5, 1)] == 35.25
    assert json.loads(path.read_text())["one_way_ms"]["1->5"] == 35.5
