#!/bin/sh
# Lint, type check and test. From a clean checkout: ./check.sh
# The first run installs the tools into .venv, which needs the internet.
set -eu
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -m pip install --quiet -r requirements-dev.txt
.venv/bin/ruff check .
.venv/bin/mypy
.venv/bin/python -m unittest discover tests
