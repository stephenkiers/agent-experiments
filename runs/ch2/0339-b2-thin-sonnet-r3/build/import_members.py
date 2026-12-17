"""Add many members at once from a CSV file with the columns email, name, phone.

    DATA_DIR=data python3 import_members.py members.csv

Addresses that are already members are skipped, so it is safe to run again.
Nobody is emailed. Removed members who appear in the file are switched back on.
"""

import csv
import os
import sys

from club import members
from club.db import Database
from club.errors import Refused


def run(path, data_dir):
    database = Database(data_dir)
    added, skipped = 0, []
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = csv.DictReader(f)
        missing = {"email", "name"} - set(rows.fieldnames or [])
        if missing:
            sys.exit(f"The file needs a header row with: {', '.join(sorted(missing))}")
        for row in rows:
            try:
                with database.transaction() as conn:
                    members.add(conn, {
                        "email": row["email"], "name": row["name"],
                        "phone": row.get("phone") or "",
                    })
                added += 1
            except Refused as refusal:
                skipped.append(f"line {rows.line_num}: {refusal}")
    database.close()
    return added, skipped


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    added, skipped = run(sys.argv[1], os.environ.get("DATA_DIR", "data"))
    print(f"Added {added}, skipped {len(skipped)}.")
    for line in skipped:
        print(" ", line)
