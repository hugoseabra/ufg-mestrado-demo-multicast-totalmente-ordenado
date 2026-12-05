from pathlib import Path

from tom.runner.cli import main

ROOT = Path(__file__).resolve().parents[2]


def test_demo_sim_writes_both_modes(tmp_path, capsys):
    code = main(["demo", "x1", "--target", "sim", "--out", str(tmp_path), "--scenarios", str(ROOT / "scenarios")])
    assert code == 0
    runs = sorted(p.name for p in (tmp_path / "x1").iterdir())
    assert len(runs) == 2
    assert runs[0].endswith("naive")
    assert runs[1].endswith("tom")
    out = capsys.readouterr().out
    assert "divergiram" in out
    assert "convergiram" in out


def test_demo_unknown_scenario(tmp_path):
    assert main(["demo", "zz", "--target", "sim", "--out", str(tmp_path), "--scenarios", str(ROOT / "scenarios")]) == 2


def test_defaults_are_relative_to_working_directory(tmp_path, monkeypatch):
    import shutil

    shutil.copytree(ROOT / "scenarios", tmp_path / "scenarios")
    monkeypatch.chdir(tmp_path)
    assert main(["demo", "i3", "--target", "sim"]) == 0
    assert any((tmp_path / "docs" / "resultados" / "i3").iterdir())


def test_http_client_logs_are_quiet(tmp_path):
    """The video shows the panel, not one 'HTTP Request: GET ...' line per poll."""
    import logging

    logging.getLogger().setLevel(logging.INFO)  # as on va-a, where basicConfig sets INFO
    main(["demo", "i3", "--target", "sim", "--out", str(tmp_path), "--scenarios", str(ROOT / "scenarios")])
    assert logging.getLogger("httpx").getEffectiveLevel() >= logging.WARNING
    assert logging.getLogger("httpcore").getEffectiveLevel() >= logging.WARNING


def test_divergence_runs_naive_n_times_and_writes_json(tmp_path, capsys):
    import json

    code = main(
        [
            "divergence",
            "x1",
            "--target",
            "sim",
            "--runs",
            "4",
            "--out",
            str(tmp_path),
            "--scenarios",
            str(ROOT / "scenarios"),
        ]
    )
    assert code == 0
    (f,) = (tmp_path / "x1").glob("divergencia-*.json")
    data = json.loads(f.read_text())
    assert data["runs"] == 4
    assert data["divergence"] == 1.0  # X1 always diverges in the simulator
    assert len(data["per_run"]) == 4
    assert "divergência" in capsys.readouterr().out
