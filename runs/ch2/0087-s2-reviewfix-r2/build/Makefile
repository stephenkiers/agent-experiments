# `make check` is the one command to run before committing.
# It needs the tools in requirements-dev.txt.

PYTHON ?= python3

.PHONY: check lint types test

check: lint types test

lint:
	ruff check .

types:
	$(PYTHON) -m mypy

test:
	$(PYTHON) -m unittest discover -t . -s tests
