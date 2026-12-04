#!/usr/bin/env bash
# Runs a command with AWS Academy Learner Lab credentials.
#
# Usage: scripts/with-aws.sh <command> [args...]
#
# The temporary keys are read from an AWS CLI profile (default: aws-lab-ufg; override with
# AWS_LAB_PROFILE) in ~/.aws/credentials and exported as AWS_ACCESS_KEY_ID,
# AWS_SECRET_ACCESS_KEY and AWS_SESSION_TOKEN. AWS_PROFILE is unset so a stale SSO session
# configured for the same profile name in ~/.aws/config is never used. Keys already present
# in the environment win. Nothing is printed and nothing is written to disk.
#
# It also sets AWS_REGION (us-east-1 unless set) and TF_VAR_operator_cidr (this machine's
# public IP /32, the only address allowed to SSH into the nodes) unless already set.
set -euo pipefail

profile="${AWS_LAB_PROFILE:-aws-lab-ufg}"

if [ -z "${AWS_ACCESS_KEY_ID:-}" ]; then
  for key in aws_access_key_id aws_secret_access_key aws_session_token; do
    if ! value="$(aws configure get "$key" --profile "$profile" 2>/dev/null)" || [ -z "$value" ]; then
      echo "with-aws: profile '$profile' has no $key in ~/.aws/credentials." >&2
      echo "with-aws: paste the Learner Lab 'AWS CLI' block under [$profile] (see infra/README.md)." >&2
      exit 1
    fi
    export "$(printf '%s' "$key" | tr '[:lower:]' '[:upper:]')=$value"
  done
fi

unset AWS_PROFILE
export AWS_REGION="${AWS_REGION:-us-east-1}"

if [ -z "${TF_VAR_operator_cidr:-}" ]; then
  ip="$(curl -fsS --max-time 10 https://checkip.amazonaws.com | tr -d '[:space:]')"
  export TF_VAR_operator_cidr="${ip}/32"
fi

exec "$@"
