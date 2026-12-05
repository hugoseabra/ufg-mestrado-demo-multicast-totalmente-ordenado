from pathlib import Path

from rich.console import Console

from tom.panel.dashboard import render, render_side_by_side, replay_states, states_from_result
from tom.report.summary import write_run
from tom.runner.scenario import load_scenario
from tom.runner.sim_target import run_sim

ROOT = Path(__file__).resolve().parents[2] / "scenarios"


def text(renderable, width=200):
    c = Console(record=True, width=width)
    c.print(renderable)
    return c.export_text()


def test_eight_compact_columns_fit_200():
    sc = load_scenario(ROOT / "x1.yaml")
    out = text(render(states_from_result(run_sim(sc, "tom")), "convergiram", compact=True))
    for name in ("va-a", "va-d", "or-a", "or-d"):
        assert name in out
    assert max(len(line) for line in out.splitlines()) <= 200
    assert "convergiram" in out


def test_verdict_divergiram():
    sc = load_scenario(ROOT / "x1.yaml")
    r = run_sim(sc, "naive")
    assert "divergiram" in text(render(states_from_result(r), None, compact=True))


def test_side_by_side_balances():
    sc = load_scenario(ROOT / "x1.yaml")
    out = text(render_side_by_side(run_sim(sc, "naive"), run_sim(sc, "tom"), compact=True), width=220)
    assert "1111.00" in out
    assert "1110.00" in out
    assert "sem ordenação" in out
    assert "ordem total" in out
    assert "naive" not in out  # code names stay out of what the audience sees


def test_columns_show_queue_and_missing_acks():
    states = {
        1: {
            "node": 1,
            "region": "us-east-1",
            "clock": 9,
            "arrivals": [[6, 1]],
            "log": [],
            "queue": [{"key": [6, 1], "missing_acks": [3, 4]}],
            "held": 2,
            "balance": "1000.00",
        }
    }
    out = text(render(states, None, compact=False))
    assert "faltam 3,4" in out
    assert "9" in out
    assert "2" in out


def test_replay_reconstructs_final_logs(tmp_path):
    sc = load_scenario(ROOT / "i4.yaml")
    r = run_sim(sc, "tom")
    run_dir = write_run(r, sc, tmp_path)
    frames = list(replay_states(run_dir / "events.jsonl"))
    last = frames[-1]
    assert all(last[n]["log"] == [list(k) for k in r.nodes[n].log] for n in r.nodes)


def test_final_panel_shows_fifo_held_and_stuck_queue():
    """X3b shows the held ACK; X5 shows the messages stuck after the failure."""
    held = states_from_result(run_sim(load_scenario(ROOT / "x3b.yaml"), "tom"))
    assert held[1]["held"] == 1
    stuck = states_from_result(run_sim(load_scenario(ROOT / "x5.yaml"), "tom"))
    assert len(stuck[1]["queue"]) == 2
    assert stuck[1]["queue"][0]["missing_acks"] == [6]
    out = text(render(stuck, None, compact=True))
    assert "faltam 6" in out
