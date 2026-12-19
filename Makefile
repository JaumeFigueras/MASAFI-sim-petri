# Development tasks for MASAFI Sim Petri.
#
# Uses the project virtualenv when one is present, so the targets work whether
# or not it is activated. Override with e.g. `make test PYTHON=python3.13`.

PYTHON        ?= $(if $(wildcard .venv/bin/python),$(abspath .venv/bin/python),python3)
DOCS_DIR      := docs
COVERAGE_DIR  := test/coverage_reports
PACKAGE       := masafi_sim_petri

.PHONY: help docs docs-full doctest test test-cov build clean

help:  ## Show this help
	@grep -E '^[a-z-]+:.*?## ' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

docs:  ## Build the Sphinx documentation into docs/build/html, only what changed
	$(MAKE) -C $(DOCS_DIR) html SPHINXBUILD="$(PYTHON) -m sphinx"

# -E makes Sphinx read every page again instead of reusing docs/build/doctrees,
# which `make doctest` shares: after it has read a changed docstring, an
# incremental build takes the page as up to date and does not write it again.
docs-full:  ## Build the Sphinx documentation from scratch, every page again
	$(MAKE) -C $(DOCS_DIR) html SPHINXBUILD="$(PYTHON) -m sphinx" SPHINXOPTS="-E"

doctest:  ## Run the examples embedded in the documentation
	$(MAKE) -C $(DOCS_DIR) doctest SPHINXBUILD="$(PYTHON) -m sphinx"

test:  ## Run the test suite
	$(PYTHON) -m pytest

test-cov:  ## Run the test suite with coverage; HTML report in test/coverage_reports
	$(PYTHON) -m pytest \
		--cov=$(PACKAGE) \
		--cov-report=term-missing \
		--cov-report=html:$(COVERAGE_DIR)
	@echo "Coverage report: $(COVERAGE_DIR)/index.html"

build:  ## Build the source distribution and wheel into dist/
	$(PYTHON) -m build

clean:  ## Remove build, docs and coverage artefacts
	rm -rf dist build $(DOCS_DIR)/build $(DOCS_DIR)/source/api $(COVERAGE_DIR) .coverage
	find src test -name '__pycache__' -type d -exec rm -rf {} +
