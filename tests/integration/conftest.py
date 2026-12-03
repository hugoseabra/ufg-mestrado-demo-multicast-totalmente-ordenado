"""Starts real node processes on localhost (distinct ports; allowed only in tests)."""

import subprocess
import sys
import time

import httpx
import pytest
import yaml

BASE_PROTO = 17000
BASE_CTRL = 17100


def node_config(i, members, tmp_path, **overrides):
    cfg = {
        "node_id": i,
        "region": "local",
        "zone": f"z{i}",
        "protocol_port": BASE_PROTO + i,
        "control_port": BASE_CTRL + i,
        "listen_host": "127.0.0.1",
        "peers": {j: f"127.0.0.1:{BASE_PROTO + j}" for j in members if j != i},
        "mode": "tom",
        "fifo": True,
        "implicit_ack": False,
        "initial_clock": 0,
        "app": "account",
    }
    cfg.update(overrides)
    path = tmp_path / f"node{i}.yaml"
    path.write_text(yaml.safe_dump(cfg))
    return path


class Fleet:
    def __init__(self, tmp_path, members=(1, 2, 3, 4)):
        self.tmp_path = tmp_path
        self.members = list(members)
        self.procs = {}

    def start(self, i, **overrides):
        path = node_config(i, self.members, self.tmp_path, **overrides)
        log = open(self.tmp_path / f"node{i}.log", "w")  # noqa: SIM115 — lives as long as the process
        self.procs[i] = subprocess.Popen(
            [sys.executable, "-m", "tom.node.server", "--config", str(path)], stdout=log, stderr=subprocess.STDOUT
        )
        deadline = time.time() + 15
        while time.time() < deadline:
            try:
                if httpx.get(self.url(i, "/health"), timeout=0.5).status_code == 200:
                    return
            except httpx.HTTPError:
                time.sleep(0.1)
        raise RuntimeError(f"node {i} did not start: {(self.tmp_path / f'node{i}.log').read_text()}")

    def url(self, i, path):
        return f"http://127.0.0.1:{BASE_CTRL + i}{path}"

    def inventory(self):
        return {i: f"127.0.0.1:{BASE_CTRL + i}" for i in self.members}

    def stop(self):
        for p in self.procs.values():
            p.terminate()
        for p in self.procs.values():
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()


@pytest.fixture
def fleet(tmp_path):
    f = Fleet(tmp_path)
    yield f
    f.stop()
