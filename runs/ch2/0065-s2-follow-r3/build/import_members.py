#!/usr/bin/env python3
"""Add many members at once from a CSV file with the columns email,name,phone.

    DATA_DIR=/path/to/data python3 import_members.py members.csv

Safe to run while the server is running, and to run again: people who are already
members are skipped, as are people who have been removed (add those one at a time).
"""

import csv
import os
import sys
from pathlib import Path

from club import members
from club.app import App
from club.config import load_config
from club.errors import Refused


def import_row(ctx, row):
    email = (row.get("email") or "").strip().lower()
    if ctx.db.execute("SELECT 1 FROM members WHERE email = ?", (email,)).fetchone():
        return False
    members.add(ctx, email, row.get("name"), row.get("phone"), False)
    return True


def main():
    if len(sys.argv) != 2 or not os.environ.get("DATA_DIR"):
        sys.exit(__doc__)
    data_dir = Path(os.environ["DATA_DIR"])
    data_dir.mkdir(parents=True, exist_ok=True)
    app = App(data_dir, load_config(Path(__file__).parent, data_dir, ""))

    added = skipped = failed = 0
    with open(sys.argv[1], newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if not {"email", "name"} <= set(reader.fieldnames or []):
            sys.exit("The first line must name the columns: email,name,phone")
        for row in reader:
            try:
                if app.run(lambda ctx: import_row(ctx, row)):
                    added += 1
                else:
                    skipped += 1
            except Refused as refusal:
                failed += 1
                print(f"Line {reader.line_num}: {refusal.message}", file=sys.stderr)
    print(f"Added {added}, already known {skipped}, not added {failed}.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
