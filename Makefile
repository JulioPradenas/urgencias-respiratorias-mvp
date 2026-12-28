SHELL := /bin/bash

VENV_BIN := .venv/bin

.PHONY: test lint fetch-deis ingest aggregate load-bigquery spike

test:
	$(VENV_BIN)/python -m pytest -q

lint:
	$(VENV_BIN)/ruff check src tests scripts

fetch-deis:
	$(VENV_BIN)/python -m resp_mvp.cli fetch-deis

ingest:
	$(VENV_BIN)/python -m resp_mvp.cli ingest

aggregate:
	$(VENV_BIN)/python -m resp_mvp.cli aggregate

load-bigquery:
	$(VENV_BIN)/python -m resp_mvp.cli load-bigquery

spike:
	$(VENV_BIN)/python scripts/spike_validate.py --bq-project csa-obra-jp --out docs/spike-t0-t3-report.md
