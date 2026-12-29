# Makefile - developer shortcuts for the call dashboard.
#
#   make dev      install dependencies and start everything (same as ./run.sh)
#   make test     run all backend (pytest) and UI (Vitest) tests
#   make openapi  export each service's OpenAPI spec and build the gateway spec
#   make typegen  generate UI TypeScript types from the gateway spec

SERVICES := ingestion analytics gateway

.PHONY: dev test openapi typegen

dev:
	./run.sh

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
