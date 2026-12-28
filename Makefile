SHELL := /bin/bash

VENV_BIN := .venv/bin

.PHONY: test lint fetch-deis ingest aggregate load-bigquery dbt-build forecast alerts spike app app-stop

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

PORT ?= 8502
URL := http://localhost:$(PORT)
PID_FILE := .streamlit.pid
LOG_FILE := .streamlit.log

app:
	@if [ -f $(PID_FILE) ] && kill -0 $$(cat $(PID_FILE)) 2>/dev/null; then \
		echo "Streamlit ya está corriendo en $(URL)"; \
	else \
		if [ ! -x $(VENV_BIN)/streamlit ]; then \
			echo "Instalando dependencias de la demo..."; \
			uv pip install --python $(VENV_BIN)/python -e ".[dev,demo,bigquery,gemini]"; \
		fi; \
		nohup $(VENV_BIN)/streamlit run app.py \
			--server.headless true \
			--server.port $(PORT) \
			--browser.gatherUsageStats false > $(LOG_FILE) 2>&1 & \
		echo $$! > $(PID_FILE); \
		echo "Levantando Streamlit en $(URL) ..."; \
		for i in {1..30}; do \
			if curl -s -o /dev/null "$(URL)"; then break; fi; \
			sleep 1; \
		done; \
		echo "Listo. URL: $(URL)"; \
	fi
	@open "$(URL)" 2>/dev/null || true

app-stop:
	@if [ -f $(PID_FILE) ]; then kill $$(cat $(PID_FILE)) 2>/dev/null || true; rm -f $(PID_FILE); fi
	@echo "Streamlit detenido."
