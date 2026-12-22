SLOVKO_ROOT ?= $(abspath ../slovko)
NOUN_COHORT := accepted5000-astra-20261215/cohorts/007
COHORT_EXPORTS := $(CURDIR)/.qa/noun-exports/$(NOUN_COHORT)/exports
SLOVKO_EXPORTS ?= $(SLOVKO_ROOT)/experiments/expansion/campaigns/accepted5000-astra-20261215/exports
PORT ?= 8765
export SLOVKO_ROOT SLOVKO_EXPORTS

.PHONY: setup backend frontend import preview test test-api test-browser

setup: backend import frontend

backend:
	uv sync --frozen

frontend:
	npm --prefix frontend ci --no-audit --no-fund
	npm --prefix frontend run build

$(COHORT_EXPORTS)/manifest.json:
	python3 -I -B scripts/export_noun_cohort.py "$(SLOVKO_ROOT)/experiments/expansion/campaigns/$(NOUN_COHORT)" "$(COHORT_EXPORTS)" \
		--receipt-sha256 82124e1e82dfe9cd92f56d5f5de9e229884750970bad9462bf25432f40fc689e \
		--freeze-sha256 74969ef8120d717795628bb249c03618dce3ed481874302c65a07dfb9ee2cd8e

import: $(SLOVKO_EXPORTS)/manifest.json
	uv run --frozen manage.py migrate
	uv run --frozen manage.py import_slovko "$(SLOVKO_EXPORTS)" --resources-root "$(SLOVKO_ROOT)" --pilots-root "$(SLOVKO_ROOT)/experiments"

preview:
	uv run --frozen manage.py runserver 127.0.0.1:$(PORT) --noreload

test: test-api test-browser

test-api: $(SLOVKO_EXPORTS)/manifest.json
	uv run --frozen manage.py check
	uv run --frozen manage.py makemigrations --check --dry-run
	uv run --frozen manage.py test -v 2

test-browser:
	npm --prefix frontend run build
	npm --prefix frontend run test:e2e
