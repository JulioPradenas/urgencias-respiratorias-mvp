SHELL := /bin/bash

VENV_BIN := .venv/bin

.PHONY: test lint fetch-deis ingest aggregate load-bigquery dbt-build forecast alerts spike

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

dbt-build:
	set -a; . ./.env; set +a; $(VENV_BIN)/dbt build --project-dir dbt/resp --profiles-dir dbt/resp

forecast:
	set -a; . ./.env; set +a; $(VENV_BIN)/python -m resp_mvp.cli forecast

alerts:
	set -a; . ./.env; set +a; $(VENV_BIN)/python -m resp_mvp.cli alerts

spike:
	$(VENV_BIN)/python scripts/spike_validate.py --bq-project csa-obra-jp --out docs/spike-t0-t3-report.md
