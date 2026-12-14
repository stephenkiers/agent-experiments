"""Add members from a CSV file with the columns email,name,phone.

    DATA_DIR=data python3 import_members.py members.csv

Safe to run while the server is running, and to run again: rows that cannot be
added (such as existing members) are reported and skipped.
"""

import csv
import os
import sys

from club import members, validate
from club.db import Database
from club.errors import Refused


def import_csv(database, path):
    added, problems = 0, []
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = csv.DictReader(f)
        if not {"email", "name"} <= set(rows.fieldnames or []):
            raise ValueError("The first line must name the columns: email,name,phone")
        with database.transaction() as db:
            for row in rows:
                try:
                    # Never switch a removed member back on from an old list.
                    if members.by_email(db, validate.email(row["email"])):
                        raise Refused(409, "Already known (a member, or a removed one).")
                    members.add(db, {"email": row["email"], "name": row["name"],
                                     "phone": row.get("phone") or ""})
                    added += 1
                except Refused as refusal:
                    problems.append(f"line {rows.line_num}: {refusal.message}")
    return added, problems


def main():
    if len(sys.argv) != 2 or "DATA_DIR" not in os.environ:
        sys.exit(__doc__)
    database = Database(os.environ["DATA_DIR"])
    added, problems = import_csv(database, sys.argv[1])
    database.close()
    print("\n".join(problems + [f"Added {added} members."]))


if __name__ == "__main__":
    main()
