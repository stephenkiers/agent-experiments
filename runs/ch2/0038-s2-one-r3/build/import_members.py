#!/usr/bin/env python3
"""Add members from a CSV file with the columns email, name, phone.

    DATA_DIR=data python3 import_members.py members.csv

Rows that cannot be added (already a member, bad address) are reported and
skipped, so it is safe to run the same file twice. Nobody is emailed.
"""

import csv
import os
import sys
from pathlib import Path

from club import config, members, store
from club.errors import Refused


def main(path):
    data_dir = Path(os.environ.get("DATA_DIR") or "data")
    club_store = store.Store(data_dir, config.load(os.environ.get("ORGANISER_EMAIL", "")))
    added = skipped = 0
    with open(path, newline="", encoding="utf-8-sig") as file, club_store.work() as work:
        rows = csv.DictReader(file)
        rows.fieldnames = [name.strip().lower() for name in rows.fieldnames or []]
        if not {"email", "name"} <= set(rows.fieldnames):
            raise SystemExit("The first line must name the columns: email,name,phone")
        for row in rows:
            try:
                members.add(work, {key: row.get(key) or "" for key in ("email", "name", "phone")})
                added += 1
            except Refused as refusal:
                print(f"Line {rows.line_num}: {refusal.message}")
                skipped += 1
    print(f"Added {added}, skipped {skipped}.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
