#!/bin/sh
# Lint, type check and all tests. Everything must pass before anything ships.
# Set up once: python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt
set -eu
cd "$(dirname "$0")"
ruff check .
ruff format --check .
python3 -m mypy
python3 -m unittest discover -s tests -t .
