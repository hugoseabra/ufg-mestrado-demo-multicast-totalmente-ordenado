import json
from pathlib import Path

from tom.core.events import Event
from tom.report.spacetime import EPS_S, layout
from tom.report.summary import summary_text, write_run
from tom.runner.metrics import NodeResult, RunResult
from tom.runner.scenario import load_scenario
from tom.runner.sim_target import run_sim

ROOT = Path(__file__).resolve().parents[2] / "scenarios"


def test_summary_fields():
    sc = load_scenario(ROOT / "x1.yaml")
    text = summary_text(run_sim(sc, "tom"), sc)
    for field in (
        "cenário: x1",
        "modo: ordem total",
        "convergiram",
        "latência",
        "p50",
        "p99",
        "pacotes por multicast: 56.0",
        "fila máxima",
        "retidos FIFO",
        "invariantes: ok",
    ):
        assert field in text, field
    naive = summary_text(run_sim(sc, "naive"), sc)
    assert "divergiram" in naive


def test_receive_never_drawn_before_send():
    # node 2's wall clock is behind: its RECV looks earlier than node 1's SEND
    send = Event("SEND", 1, 1, (1, 1), "MSG", 10.000)
    recv = Event("RECV", 2, 2, (1, 1), "MSG", 9.999, peer=1)
    r = RunResult(
        {1: NodeResult(1, [], [], None, "", [send], 0, 0), 2: NodeResult(2, [], [], None, "", [recv], 0, 0)}, 1, "tom"
    )
    _pts, arrows = layout(r)
    ((s, d, _kind),) = arrows
    assert d[0] >= s[0] + EPS_S


def test_png_written(tmp_path):
    sc = load_scenario(ROOT / "i4.yaml")
    out = write_run(run_sim(sc, "tom"), sc, tmp_path)
    assert out.parent == tmp_path / "i4"
    assert out.name.endswith("-tom")
    assert (out / "spacetime.png").stat().st_size > 1000
    lines = (out / "events.jsonl").read_text().splitlines()
    assert json.loads(lines[0])["kind"] == "SEND"
    assert "invariantes: ok" in (out / "summary.txt").read_text()


def test_mutex_summary_reports_mutual_exclusion_not_convergence():
    sc = load_scenario(ROOT / "e2.yaml")
    tom = summary_text(run_sim(sc, "tom"), sc)
    naive = summary_text(run_sim(sc, "naive"), sc)
    assert "resultado: exclusão mútua respeitada" in tom
    assert "resultado: exclusão mútua violada" in naive
    assert "convergiram" not in tom
    assert "divergiram" not in naive


def test_summary_mode_labels_are_plain_portuguese():
    sc = load_scenario(ROOT / "x1.yaml")
    assert "modo: sem ordenação" in summary_text(run_sim(sc, "naive"), sc)
    e1 = load_scenario(ROOT / "e1.yaml")
    assert "modo: ordem total (ACK implícito)" in summary_text(run_sim(e1, "tom", implicit_ack=True), e1)
