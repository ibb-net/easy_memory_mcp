.PHONY: install install-dev install-docs install-all test lint fmt docs serve deploy help

# Detect externally-managed Python env (Debian/Ubuntu PEP 668)
PIP_FLAGS := $(shell python3 -c \
	"import sysconfig, os; \
	p = sysconfig.get_path('stdlib') + '/EXTERNALLY-MANAGED'; \
	print('--break-system-packages' if os.path.exists(p) else '')" 2>/dev/null)

PYTHON ?= python3
PIP     = $(PYTHON) -m pip install --quiet $(PIP_FLAGS)

help:
	@echo "Usage: make <target>"
	@echo ""
	@echo "  install       Install runtime dependencies"
	@echo "  install-dev   Install runtime + dev dependencies"
	@echo "  install-docs  Install documentation dependencies"
	@echo "  install-all   Install all dependencies"
	@echo "  test          Run test suite"
	@echo "  lint          Run ruff linter"
	@echo "  fmt           Auto-format with ruff"
	@echo "  docs          Build documentation site"
	@echo "  serve         Serve documentation locally (http://127.0.0.1:8000)"
	@echo "  deploy        Deploy documentation to GitHub Pages"
	@echo "  setup         One-click install + register MCP (runs install.sh)"

install:
	$(PIP) -r requirements.txt

install-dev:
	$(PIP) -r requirements-dev.txt

install-docs:
	$(PIP) -r requirements-docs.txt

install-all:
	$(PIP) -r requirements.txt -r requirements-dev.txt -r requirements-docs.txt

setup:
	bash install.sh

test:
	$(PYTHON) -m pytest -v

lint:
	$(PYTHON) -m ruff check .

fmt:
	$(PYTHON) -m ruff format .

docs:
	$(PYTHON) -m mkdocs build

serve:
	$(PYTHON) -m mkdocs serve

deploy:
	$(PYTHON) -m mkdocs gh-deploy
