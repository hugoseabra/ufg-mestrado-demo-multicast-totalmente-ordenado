# Totally ordered multicast demo. AWS targets need Learner Lab credentials exported in the shell
# (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_SESSION_TOKEN) — never stored in the repo.
PYTHON    ?= python
TF        := terraform -chdir=infra/terraform
ANSIBLE   := cd infra/ansible && ansible-playbook
INVENTORY := infra/ansible/inventory.yml
TOPOLOGY  ?= inter
SCENARIO  ?= i1
REF       ?= v0.1.0
SSH_KEY   ?= ~/.ssh/tom-demo
VA_A       = $$($(PYTHON) -c "import yaml;print(yaml.safe_load(open('$(INVENTORY)'))['all']['children']['nodes']['hosts']['va-a']['ansible_host'])")
SSH        = ssh -i $(SSH_KEY) -o StrictHostKeyChecking=no ec2-user@$(VA_A)
IDS        = $(TF) output -json instance_ids | $(PYTHON) -c "import json,sys;print(' '.join(json.load(sys.stdin)['$(1)']))"

.PHONY: test lint format deploy wake measure demo demo-sim stop destroy health

test:
	$(PYTHON) -m pytest -q

lint:  ## ruff (lint + format check) and mypy
	$(PYTHON) -m ruff check src tests
	$(PYTHON) -m ruff format --check src tests
	$(PYTHON) -m mypy

format:
	$(PYTHON) -m ruff check --fix src tests
	$(PYTHON) -m ruff format src tests

demo-sim:  ## run a scenario in the simulator: make demo-sim SCENARIO=x1
	$(PYTHON) -m tom.runner.cli demo $(SCENARIO) --target sim --panel

deploy:  ## create the 8 instances and configure them
	$(TF) init -upgrade
	$(TF) apply -auto-approve
	sleep 30
	$(ANSIBLE) site.yml -e repo_ref=$(REF) -e topology=$(TOPOLOGY)
	$(ANSIBLE) panel.yml -e repo_ref=$(REF)
	$(MAKE) health

wake:  ## start stopped instances, re-read the IPs, rewrite inventory and peers
	aws ec2 start-instances --region us-east-1 --instance-ids $$($(call IDS,us-east-1)) >/dev/null
	aws ec2 start-instances --region us-west-2 --instance-ids $$($(call IDS,us-west-2)) >/dev/null
	aws ec2 wait instance-running --region us-east-1 --instance-ids $$($(call IDS,us-east-1))
	aws ec2 wait instance-running --region us-west-2 --instance-ids $$($(call IDS,us-west-2))
	$(TF) apply -refresh-only -auto-approve
	$(TF) apply -auto-approve
	sleep 20
	$(ANSIBLE) site.yml -e repo_ref=$(REF) -e topology=$(TOPOLOGY)
	$(ANSIBLE) topology.yml -e topology=$(TOPOLOGY)
	$(ANSIBLE) panel.yml -e repo_ref=$(REF)
	$(MAKE) health

health:  ## GET /health on every running node, from va-a
	$(SSH) "cd /opt/tom && /opt/tom-venv/bin/python -c \"import httpx; from tom.runner.aws_target import load_inventory, _base; [print(n, httpx.get(_base(h)+'/health', timeout=3).status_code) for n, h in sorted(load_inventory('infra/ansible/inventory.yml').items())]\"" || true

measure:  ## latency matrix -> docs/resultados/latency-matrix.json
	$(ANSIBLE) measure.yml

demo:  ## make demo SCENARIO=x1 — runs on va-a with the panel, brings the results back
	$(SSH) -t "cd /opt/tom && /opt/tom-venv/bin/python -m tom.runner.cli demo $(SCENARIO) --target aws --panel --record --inventory infra/ansible/inventory.yml --out docs/resultados"
	rsync -az -e "ssh -i $(SSH_KEY) -o StrictHostKeyChecking=no" ec2-user@$(VA_A):/opt/tom/docs/resultados/ docs/resultados/

stop:  ## stop the instances (keeps them; no Elastic IP to pay for)
	aws ec2 stop-instances --region us-east-1 --instance-ids $$($(call IDS,us-east-1)) >/dev/null
	aws ec2 stop-instances --region us-west-2 --instance-ids $$($(call IDS,us-west-2)) >/dev/null

destroy:
	$(TF) destroy -auto-approve
