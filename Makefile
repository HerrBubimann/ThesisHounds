# Thin wrapper around infrastructure/scripts/run_ci.py (the single source of truth).
# Windows without make: .\.venv\Scripts\python.exe infrastructure/scripts/run_ci.py <target>

ifeq ($(OS),Windows_NT)
PYTHON ?= .venv/Scripts/python.exe
else
PYTHON ?= .venv/bin/python
endif
RUN_CI := $(PYTHON) infrastructure/scripts/run_ci.py

TARGETS := lint format-check test test-unit test-integration test-security coverage \
           security docker-check docker-smoke ci

.PHONY: help install format hpc-setup hpc-run hpc-infer $(TARGETS)

help:
	@echo "Targets: install format hpc-setup hpc-run hpc-infer $(TARGETS)"

install:
	$(PYTHON) -m pip install --require-hashes -r requirements-dev.lock

format:
	$(PYTHON) -m ruff check --fix .
	$(PYTHON) -m ruff format .

# DHBW HPC cluster (docs/setup_und_betrieb.md#dhbw-hpc-cluster-batch-workflow). Example:
#   make hpc-run GPU=a100 TIME=02:00:00 CMD="python my_benchmark.py"
GPU ?= none
TIME ?= 01:00:00
hpc-setup:
	$(PYTHON) infrastructure/scripts/hpc_run.py setup

hpc-run:
	$(PYTHON) infrastructure/scripts/hpc_run.py run --gpu $(GPU) --time $(TIME) -- "$(CMD)"

# Job-local inference. Native engines need MODELS and cluster paths via EXTRA.
ENGINE ?= ollama
MODELS ?=
EXTRA ?=
hpc-infer:
	$(PYTHON) infrastructure/scripts/hpc_run.py infer --engine $(ENGINE) $(if $(strip $(MODELS)),--models $(MODELS)) $(EXTRA)

$(TARGETS):
	$(RUN_CI) $@
