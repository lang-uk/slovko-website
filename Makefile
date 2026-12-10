SLOVKO_ROOT ?= $(abspath ../slovko)
NOUN_COHORT := accepted4000-astra-20261203/cohorts/015
COHORT_EXPORTS := $(CURDIR)/.qa/noun-exports/$(NOUN_COHORT)/exports
SLOVKO_EXPORTS ?= $(SLOVKO_ROOT)/experiments/expansion/campaigns/accepted4000-astra-20261203/exports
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
		--receipt-sha256 e61f116cc1d6693f8a308f6ada65519614c9f8a19fde213a06d6c2e8b967d225 \
		--freeze-sha256 4f59d5b165dfd32a5afd8d4b115e748617fe86b418fdb5ccd11e24de814a6486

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
