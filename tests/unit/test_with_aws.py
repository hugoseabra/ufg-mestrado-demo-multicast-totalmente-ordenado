"""scripts/with-aws.sh: credentials come from the lab profile, never from SSO, and are not printed."""

import os
import stat
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "with-aws.sh"

FAKE_AWS = """#!/usr/bin/env bash
# fake `aws configure get <key> --profile <p>`
[ "$1 $2" = "configure get" ] || exit 9
[ "$5" = "lab-x" ] || exit 1
case "$3" in
  aws_access_key_id) echo AKIAFAKE ;;
  aws_secret_access_key) echo secretfake ;;
  aws_session_token) echo tokenfake ;;
esac
"""


def run(tmp_path, env_extra, cmd):
    fake = tmp_path / "aws"
    fake.write_text(FAKE_AWS)
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    env = {"PATH": f"{tmp_path}:{os.environ['PATH']}", "HOME": str(tmp_path), **env_extra}
    return subprocess.run([str(SCRIPT), *cmd], env=env, capture_output=True, text=True, check=False)


def test_exports_profile_credentials_and_drops_aws_profile(tmp_path):
    r = run(
        tmp_path,
        {"AWS_LAB_PROFILE": "lab-x", "AWS_PROFILE": "sso-thing", "TF_VAR_operator_cidr": "1.2.3.4/32"},
        ["env"],
    )
    assert r.returncode == 0, r.stderr
    env = dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)
    assert env["AWS_ACCESS_KEY_ID"] == "AKIAFAKE"
    assert env["AWS_SECRET_ACCESS_KEY"] == "secretfake"
    assert env["AWS_SESSION_TOKEN"] == "tokenfake"
    assert "AWS_PROFILE" not in env
    assert env["AWS_REGION"] == "us-east-1"
    assert env["TF_VAR_operator_cidr"] == "1.2.3.4/32"


def test_missing_profile_fails_without_leaking(tmp_path):
    r = run(tmp_path, {"AWS_LAB_PROFILE": "nope", "TF_VAR_operator_cidr": "1.2.3.4/32"}, ["true"])
    assert r.returncode != 0
    assert "nope" in r.stderr
    assert "secretfake" not in r.stderr + r.stdout


def test_profile_wins_over_stale_exported_keys(tmp_path):
    """Keys exported in the shell during an earlier lab session must not shadow the renewed profile."""
    stale = {"AWS_ACCESS_KEY_ID": "OLD", "AWS_SECRET_ACCESS_KEY": "old", "AWS_SESSION_TOKEN": "old"}
    r = run(tmp_path, {"AWS_LAB_PROFILE": "lab-x", "TF_VAR_operator_cidr": "1.2.3.4/32", **stale}, ["env"])
    env = dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)
    assert env["AWS_ACCESS_KEY_ID"] == "AKIAFAKE"
    assert env["AWS_SESSION_TOKEN"] == "tokenfake"


def test_exported_keys_used_when_profile_missing(tmp_path):
    keys = {"AWS_ACCESS_KEY_ID": "ENVKEY", "AWS_SECRET_ACCESS_KEY": "s", "AWS_SESSION_TOKEN": "t"}
    r = run(tmp_path, {"AWS_LAB_PROFILE": "nope", "TF_VAR_operator_cidr": "1.2.3.4/32", **keys}, ["env"])
    assert r.returncode == 0, r.stderr
    assert "AWS_ACCESS_KEY_ID=ENVKEY" in r.stdout
