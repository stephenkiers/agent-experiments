#!/usr/bin/env python3
"""Load existing members from a CSV file, once, into DATA_DIR.

    DATA_DIR=./data python3 import_members.py members.csv

The file must have the header row:  name,email,phone

Rows whose address is already on file are skipped. No welcome emails are sent.
Rows that can't be loaded are listed with their line numbers; the others are
still loaded, and running the command again skips what is already there.
The service must have started at least once, so the club has its first organiser.
"""

import csv
import os
import sys
from pathlib import Path

from club.app import App
from club.config import ConfigError
from club.members import import_members

BASE_DIR = Path(__file__).resolve().parent
REQUIRED_COLUMNS = {"name", "email"}


def main(argv):
    if len(argv) != 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    csv_path = Path(argv[1])
    data_dir = Path(os.environ.get("DATA_DIR") or BASE_DIR / "data")

    try:
        with open(csv_path, newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            columns = {c.strip().lower() for c in (reader.fieldnames or [])}
            missing = REQUIRED_COLUMNS - columns
            if missing:
                print(f"The CSV file needs the header name,email,phone; it is missing: {', '.join(sorted(missing))}.", file=sys.stderr)
                return 1
            rows = [
                (line, {k.strip().lower(): (v or "") for k, v in row.items() if k})
                for line, row in enumerate(reader, start=2)
            ]
    except OSError as exc:
        print(f"Can't read {csv_path}: {exc}", file=sys.stderr)
        return 1

    app = App(BASE_DIR, data_dir, os.environ)
    try:
        ctx = app.context()
    except ConfigError as exc:
        print(f"Can't load the members: {exc}", file=sys.stderr)
        return 1
    with app.store.transaction() as state:
        if not state["initialised"]:
            print(
                "The service hasn't been started for this DATA_DIR yet. Start it once "
                "(with ORGANISER_EMAIL set) so the club has its first organiser, then run this again.",
                file=sys.stderr,
            )
            return 1
        added, skipped, errors = import_members(ctx, state, rows)

    print(f"Added {added} members. Skipped {skipped} already on file.")
    for line, message in errors:
        print(f"Line {line} was not loaded: {message}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
