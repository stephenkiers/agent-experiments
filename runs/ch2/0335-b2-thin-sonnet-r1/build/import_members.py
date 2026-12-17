"""Add many members at once from a CSV file with the headings name,email,phone.

    DATA_DIR=data python3 import_members.py members.csv

Safe to run again: people already on the list are skipped. Removed members who
appear in the file are brought back. Nobody is made an organiser this way.
"""
import csv
import sys

from club import members, validate
from club.app import environment
from club.errors import Refused


def main(path):
    service = environment()
    added = 0
    with open(path, newline="", encoding="utf-8-sig") as handle:
        for line, row in enumerate(csv.DictReader(handle), start=2):
            try:
                with service.store.transaction() as db:
                    members.save(db, validate.email(row.get("email") or ""),
                                 validate.text(row.get("name") or "", "name"),
                                 validate.text(row.get("phone") or "", "phone",
                                               required=False), False)
                added += 1
            except Refused as refusal:
                print(f"line {line} skipped: {refusal.message}")
    print(f"{added} member(s) added")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
