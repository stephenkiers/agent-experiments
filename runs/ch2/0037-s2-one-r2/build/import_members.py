"""Add many members at once from a CSV file with the columns email, name, phone.

    DATA_DIR=... ORGANISER_EMAIL=... python3 import_members.py members.csv

Safe to run again: people already there are skipped, and so are people who have been
removed from the club (add those back one at a time if you mean to).
"""
import csv
import sys

from club import members
from club.errors import Refused
from club.http import open_store


def main(path):
    store = open_store()
    added = skipped = 0
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        reader.fieldnames = [name.strip().lower() for name in reader.fieldnames or []]
        if not {"email", "name"} <= set(reader.fieldnames):
            return "The first line must name the columns, including 'email' and 'name'."
        for row in reader:
            details = {key: row.get(key) or "" for key in ("email", "name", "phone")}
            try:
                with store.transaction() as tx:
                    members.add(tx, details, restore_removed=False)
                added += 1
            except Refused as refusal:
                skipped += 1
                print(f"line {reader.line_num}: skipped, {refusal.message}")
    print(f"{added} added, {skipped} skipped")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
