# Totally ordered multicast demo — how to run it end to end: docs/como-rodar.md.
#
# AWS targets read the Learner Lab credentials from the AWS CLI profile $(AWS_LAB_PROFILE)
# through scripts/with-aws.sh; nothing is stored in the repository.
PYTHON          ?= python3
AWS_LAB_PROFILE ?= aws-lab-ufg
REF             ?= v0.1.6
TOPOLOGY        ?= inter
SCENARIO        ?=
RUNS            ?= 20
SSH_KEY         ?= ~/.ssh/tom-demo
SIM_OUT         ?= resultados-sim
# Video order (same as the slides): claims 1-2 (I1, X1, I2, X6), claim 3 (X2, X4), claim 4 (I4, I3, X3a, X3b, X5), extras (E1, E2).
SCENARIOS       ?= i1 x1 i2 x6 x2 x4 i4 i3 x3a x3b x5 e1 e2

export AWS_LAB_PROFILE
# One variable for the key everywhere: Terraform imports $(SSH_KEY).pub and writes $(SSH_KEY) into the inventory.
export TF_VAR_public_key_path  := $(SSH_KEY).pub
export TF_VAR_private_key_path := $(SSH_KEY)
WITH_AWS  := ./scripts/with-aws.sh
TF        := $(WITH_AWS) terraform -chdir=infra/terraform
PLAYBOOK  := cd infra/ansible && ansible-playbook
INVENTORY := infra/ansible/inventory.yml
VA_A       = $$($(PYTHON) -c "import yaml;print(yaml.safe_load(open('$(INVENTORY)'))['all']['children']['nodes']['hosts']['va-a']['ansible_host'])")
SSH        = ssh -i $(SSH_KEY) -o StrictHostKeyChecking=no -o LogLevel=ERROR ec2-user@$(VA_A)
IDS        = $(TF) output -json instance_ids | $(PYTHON) -c "import json,sys;print(' '.join(json.load(sys.stdin)['$(1)']))"

.PHONY: help test lint format need-scenario demo-sim demo-sim-all check keys deploy wake update runner health measure demo demo-all divergence stop destroy

help:  ## list the targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | sed 's/:.*## /\t/'

# -- local --------------------------------------------------------------------------------
test:  ## unit, scenario, property and local integration tests
	$(PYTHON) -m pytest -q

lint:  ## ruff (lint + format check) and mypy
	$(PYTHON) -m ruff check src tests
	$(PYTHON) -m ruff format --check src tests
	$(PYTHON) -m mypy

format:  ## apply ruff fixes and formatting
	$(PYTHON) -m ruff check --fix src tests
	$(PYTHON) -m ruff format src tests

# demo, demo-sim and divergence run ONE scenario; without SCENARIO they explain how to choose.
need-scenario:
	@test -n "$(SCENARIO)" || { \
	  echo "Falta dizer qual cenário. Exemplos:"; \
	  echo "  make $(firstword $(MAKECMDGOALS)) SCENARIO=x1    # um cenário"; \
	  echo "  make demo-all                # os 13 na AWS, em sequência"; \
	  echo "  make demo-sim-all            # os 13 no simulador, em sequência"; \
	  echo "Cenários: $(SCENARIOS)"; \
	  echo "O que cada um mostra: docs/roteiro-video.md"; \
	  exit 1; }

demo-sim: need-scenario  ## run ONE scenario in the simulator, same panel as on AWS (writes to $(SIM_OUT)/): make demo-sim SCENARIO=x1
	$(PYTHON) -m tom.runner.cli demo $(SCENARIO) --target sim --panel --record --out $(SIM_OUT)

demo-sim-all:  ## run the 13 scenarios in the simulator, in video order
	@for s in $(SCENARIOS); do echo "=== $$s ==="; $(MAKE) --no-print-directory demo-sim SCENARIO=$$s || exit 1; done

# -- AWS (Learner Lab) --------------------------------------------------------------------
check:  ## tools, SSH key and lab credentials
	@for t in terraform ansible-playbook aws rsync ssh; do command -v $$t >/dev/null || { echo "missing: $$t"; exit 1; }; done
	@$(PYTHON) -c "import yaml" || { echo "missing: PyYAML for $(PYTHON) (pip3 install pyyaml)"; exit 1; }
	@test -f $(SSH_KEY) || { echo "missing SSH key $(SSH_KEY): run make keys"; exit 1; }
	@$(WITH_AWS) aws sts get-caller-identity --query Arn --output text
	@git ls-remote --exit-code --tags origin $(REF) >/dev/null || { echo "tag $(REF) is not on GitHub: git tag $(REF) && git push origin $(REF)"; exit 1; }
	@echo "ok: tools, key, credentials for profile $(AWS_LAB_PROFILE) and tag $(REF) on GitHub"

keys:  ## create the SSH key pair $(SSH_KEY) and $(SSH_KEY).pub on this computer, if missing (once)
	@mkdir -p $(dir $(SSH_KEY)) && chmod 700 $(dir $(SSH_KEY))
	@test -f $(SSH_KEY) && echo "ja existe: $(SSH_KEY) (nada foi alterado)" || { ssh-keygen -q -t ed25519 -f $(SSH_KEY) -N "" -C tom-demo && echo "criadas: $(SSH_KEY) (privada) e $(SSH_KEY).pub (publica)"; }

deploy: check  ## create the 8 instances and configure them (tag $(REF))
	$(TF) init -input=false
	$(TF) apply -auto-approve
	$(PLAYBOOK) site.yml -e repo_ref=$(REF) -e topology=$(TOPOLOGY)
	$(PLAYBOOK) panel.yml -e repo_ref=$(REF)
	$(MAKE) health

wake: check  ## after a lab restart: start the instances, re-read IPs, rewrite inventory and peers
	$(WITH_AWS) aws ec2 start-instances --region us-east-1 --instance-ids $$($(call IDS,us-east-1)) >/dev/null
	$(WITH_AWS) aws ec2 start-instances --region us-west-2 --instance-ids $$($(call IDS,us-west-2)) >/dev/null
	$(WITH_AWS) aws ec2 wait instance-running --region us-east-1 --instance-ids $$($(call IDS,us-east-1))
	$(WITH_AWS) aws ec2 wait instance-running --region us-west-2 --instance-ids $$($(call IDS,us-west-2))
	$(TF) apply -refresh-only -auto-approve
	$(TF) apply -auto-approve
	$(PLAYBOOK) site.yml -e repo_ref=$(REF) -e topology=$(TOPOLOGY)
	$(PLAYBOOK) panel.yml -e repo_ref=$(REF)
	$(MAKE) health

update: check  ## install a new tag on the running fleet: git push origin v0.1.x && make update REF=v0.1.x
	$(PLAYBOOK) site.yml -e repo_ref=$(REF) -e topology=$(TOPOLOGY) -e rebuild=true
	$(PLAYBOOK) panel.yml -e repo_ref=$(REF)
	$(MAKE) health

runner:  ## reinstall only the runner and panel on va-a, from this computer (also repairs the results folder permissions)
	$(PLAYBOOK) panel.yml -e repo_ref=$(REF)

health:  ## GET /health on every node, from va-a
	$(SSH) "cd /opt/tom && /opt/tom-venv/bin/python -c \"import httpx; from tom.runner.aws_target import load_inventory, _base; [print(n, httpx.get(_base(h)+'/health', timeout=3).status_code) for n, h in sorted(load_inventory('infra/ansible/inventory.yml').items())]\""

measure:  ## latency matrix -> docs/resultados/latency-matrix.json
	$(PLAYBOOK) measure.yml

demo: need-scenario  ## run ONE scenario on the 8 AWS nodes (fired from va-a), show the panel here and bring the new result folders back: make demo SCENARIO=x1
	$(SSH) -t "cd /opt/tom && /opt/tom-venv/bin/python -m tom.runner.cli demo $(SCENARIO) --target aws --panel --record --inventory infra/ansible/inventory.yml --out docs/resultados"
	rsync -az --ignore-existing -e "ssh -i $(SSH_KEY) -o StrictHostKeyChecking=no -o LogLevel=ERROR" ec2-user@$(VA_A):/opt/tom/docs/resultados/ docs/resultados/

demo-all:  ## run the 13 scenarios on AWS, in video order (or a few: make demo-all SCENARIOS="x3a x3b")
	@for s in $(SCENARIOS); do echo "=== $$s ==="; $(MAKE) --no-print-directory demo SCENARIO=$$s || exit 1; done

divergence: need-scenario  ## naive divergence rate over RUNS runs (hypothesis 1): make divergence SCENARIO=x1 RUNS=20
	$(SSH) "cd /opt/tom && /opt/tom-venv/bin/python -m tom.runner.cli divergence $(SCENARIO) --target aws --runs $(RUNS) --inventory infra/ansible/inventory.yml --out docs/resultados"
	rsync -az --ignore-existing -e "ssh -i $(SSH_KEY) -o StrictHostKeyChecking=no -o LogLevel=ERROR" ec2-user@$(VA_A):/opt/tom/docs/resultados/ docs/resultados/

stop:  ## stop the instances (no Elastic IP: nothing billed for addresses while stopped)
	$(WITH_AWS) aws ec2 stop-instances --region us-east-1 --instance-ids $$($(call IDS,us-east-1)) >/dev/null
	$(WITH_AWS) aws ec2 stop-instances --region us-west-2 --instance-ids $$($(call IDS,us-west-2)) >/dev/null

destroy:  ## delete everything
	$(TF) destroy -auto-approve
