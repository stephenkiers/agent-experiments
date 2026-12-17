"""Tests. Expected warnings from deliberately failing parts are kept quiet."""

import logging

logging.getLogger().addHandler(logging.NullHandler())
