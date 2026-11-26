SLOVKO_ROOT ?= $(abspath ../slovko)
SLOVKO_EXPORTS ?= $(SLOVKO_ROOT)/experiments/expansion/campaigns/accepted3500-astra-20261125/exports
PORT ?= 8765
export SLOVKO_ROOT SLOVKO_EXPORTS

.PHONY: setup backend frontend import preview test test-api test-browser

setup: backend import frontend

backend:
	uv sync --frozen

frontend:
	npm --prefix frontend ci --no-audit --no-fund
	npm --prefix frontend run build

import:
	uv run --frozen manage.py migrate
	uv run --frozen manage.py import_slovko "$(SLOVKO_EXPORTS)" --resources-root "$(SLOVKO_ROOT)" --pilots-root "$(SLOVKO_ROOT)/experiments"

preview:
	uv run --frozen manage.py runserver 127.0.0.1:$(PORT) --noreload

test: test-api test-browser

test-api:
	uv run --frozen manage.py check
	uv run --frozen manage.py makemigrations --check --dry-run
	uv run --frozen manage.py test -v 2

test-browser:
	npm --prefix frontend run build
	npm --prefix frontend run test:e2e
