"""Load existing members:  DATA_DIR=... python3 import_members.py members.csv

The first line must be name,email,phone. Addresses already on the books are
skipped and nobody is emailed.
"""
import csv
import os
import sys

from club import members
from club.app import App
from club.common import Refused
from club.config import ConfigError


def import_file(app, path):
    """Return (number added, number skipped, list of problem lines)."""
    added, skipped, problems = 0, 0, []
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        headings = [h.strip().lower() for h in reader.fieldnames or []]
        if not {"name", "email", "phone"} <= set(headings):
            raise ValueError("the first line must be: name,email,phone")
        reader.fieldnames = headings
        rows = [(reader.line_num, row) for row in reader]
    with app.work() as work:
        for line, row in rows:
            address = row.get("email") or ""
            if work.conn.execute("SELECT 1 FROM members WHERE email_key = ?",
                                 (members.email_key(address),)).fetchone():
                skipped += 1
                continue
            try:
                members.add(work, {"name": row.get("name"), "email": address,
                                   "phone": row.get("phone")}, welcome=False)
                added += 1
            except Refused as refusal:
                problems.append(f"line {line}: {refusal.message}")
    return added, skipped, problems


def main():
    if len(sys.argv) != 2 or not os.environ.get("DATA_DIR"):
        sys.exit(__doc__)
    try:
        added, skipped, problems = import_file(App(os.environ["DATA_DIR"]), sys.argv[1])
    except (OSError, ValueError, ConfigError, csv.Error) as error:
        sys.exit(f"Nothing was imported: {error}")
    print(f"Added {added}, skipped {skipped} already present, {len(problems)} not imported.")
    for problem in problems:
        print(" ", problem)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
