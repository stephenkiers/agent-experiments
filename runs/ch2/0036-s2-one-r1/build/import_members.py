#!/usr/bin/env python3
"""Add many members at once from a CSV file with the columns email, name, phone.

    ORGANISER_EMAIL=you@example.org DATA_DIR=data python3 import_members.py members.csv

Safe to run while the server is up, and to run twice: rows that cannot be added
(already a member, bad email, ...) are listed and skipped. Removed members who
appear in the file are added back.
"""

import csv
import os
import sys

from club import members
from club.api import open_store
from club.errors import Refused


def main(path):
    app_store = open_store(os.environ)
    added = 0
    with open(path, newline="", encoding="utf-8-sig") as file:
        rows = csv.DictReader(file)
        if not {"email", "name"} <= set(rows.fieldnames or []):
            sys.exit("The first line must name the columns: email,name,phone")
        for row in rows:
            try:
                with app_store.unit() as unit:
                    members.add(unit, {key: row.get(key) for key in ("email", "name", "phone")})
                added += 1
            except Refused as refusal:
                print(f"Line {rows.line_num} skipped: {refusal}")
    print(f"Added {added} members.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
