# `make check` is the one command to run before committing.
# Install the tools first: pip install -r requirements-dev.txt

.PHONY: check lint typecheck test

check: lint typecheck test

lint:
	ruff check .

typecheck:
	python3 -m mypy

test:
	python3 -m unittest discover tests
