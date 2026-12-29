# Makefile - developer shortcuts for the call dashboard.
#
#   make dev      install dependencies and start everything (same as ./run.sh)
#   make stop     stop everything and free the ports (same as ./stop.sh)
#   make test     run all backend (pytest) and UI (Vitest) tests
#   make openapi  export each service's OpenAPI spec and build the gateway spec
#   make typegen  generate UI TypeScript types from the gateway spec
#   make ai-spend write the AI spend report to docs/ai-spend.md (app must be running)

SERVICES := ingestion analytics gateway ai

.PHONY: dev stop test openapi typegen ai-spend

dev:
	./run.sh

stop:
	./stop.sh

test:
	@set -e; for svc in $(SERVICES); do \
		echo "== $$svc =="; \
		(cd services/$$svc && uv run pytest -q); \
	done
	@echo "== frontend =="
	cd frontend && npm test

openapi:
	python3 scripts/export_openapi.py

typegen:
	cd frontend && npm run typegen

ai-spend:
	python3 scripts/export_ai_spend.py
