"""Load an existing member list:  DATA_DIR=data python3 import_members.py members.csv

The CSV needs a header row with `name` and `email`, and may have `phone`. Addresses
that are already members are skipped, so it is safe to run again. No emails are sent.
It can be run while the server is running.
"""

import csv
import os
import sys

from club import members
from club.errors import Refused
from club.store import Store


def import_csv(store, path):
    """Returns (number added, list of problems)."""
    added, problems = 0, []
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        reader.fieldnames = [name.strip().lower() for name in reader.fieldnames or []]
        if not {"name", "email"} <= set(reader.fieldnames):
            raise SystemExit("The first row must name the columns, including name and email")
        for row in reader:
            try:
                with store.transaction() as ctx:
                    members.add(ctx, {key: row.get(key) or "" for key in ("name", "email", "phone")})
                added += 1
            except Refused as refusal:
                problems.append(f"line {reader.line_num}: {refusal.message}")
    return added, problems


if __name__ == "__main__":
    if len(sys.argv) != 2 or not os.environ.get("DATA_DIR"):
        sys.exit(__doc__)
    count, skipped = import_csv(Store(os.environ["DATA_DIR"]), sys.argv[1])
    print(f"Added {count} member(s).")
    for line in skipped:
        print("Skipped", line)
