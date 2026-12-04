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
    return subprocess.run([str(SCRIPT), *cmd], env=env, capture_output=True, text=True)


def test_exports_profile_credentials_and_drops_aws_profile(tmp_path):
    r = run(tmp_path, {"AWS_LAB_PROFILE": "lab-x", "AWS_PROFILE": "sso-thing", "TF_VAR_operator_cidr": "1.2.3.4/32"},
            ["env"])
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
    assert "nope" in r.stderr and "secretfake" not in r.stderr + r.stdout
