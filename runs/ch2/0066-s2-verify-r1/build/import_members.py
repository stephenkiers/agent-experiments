#!/usr/bin/env python3
"""Add members in bulk from a CSV file with the columns email,name,phone.

    DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 import_members.py members.csv

Safe to run again: anyone already a member is skipped. Removed members who
appear in the file are NOT switched back on; add them one at a time if wanted.
Imported people are ordinary members, and are not emailed.
"""

import csv
import sys

from club import members
from club.api import open_database
from club.errors import Refused


def main(path):
    database = open_database()
    added = skipped = 0
    with open(path, newline="", encoding="utf-8-sig") as file:
        for line, row in enumerate(csv.DictReader(file), start=2):
            try:
                with database.transaction() as ctx:
                    email = members.clean_email(row.get("email"))
                    if ctx.one("SELECT 1 FROM members WHERE email = ?", email):
                        raise Refused(409, "already on record")
                    members.add(ctx, {"email": email, "name": row.get("name"),
                                      "phone": row.get("phone")})
                added += 1
            except Refused as refusal:
                skipped += 1
                print(f"Line {line} skipped: {refusal.message}")
    print(f"Added {added}, skipped {skipped}.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
