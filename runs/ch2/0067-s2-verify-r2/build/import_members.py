"""Add many members at once from a CSV file with the headings name,email,phone.

    DATA_DIR=... ORGANISER_EMAIL=... python3 import_members.py members.csv

Safe to run again: anyone already a member is skipped. Removed members are
NOT brought back by an import; an organiser has to re-add them one at a time.
"""
import csv
import os
import sys

from club import members
from club.api import open_store
from club.errors import Refused


def import_file(store, path):
    added, problems = 0, []
    with open(path, newline="", encoding="utf-8-sig") as file:
        for line, row in enumerate(csv.DictReader(file), start=2):
            row = {(key or "").strip().lower(): value for key, value in row.items()}
            data = {key: row.get(key) or "" for key in ("name", "email", "phone")}
            try:
                with store.transaction() as tx:
                    old = tx.one("SELECT active FROM members WHERE email = ?",
                                 data["email"].strip())
                    if old is not None and not old["active"]:
                        raise Refused(409, "this member was removed; not brought back")
                    members.add(tx, data)
                added += 1
            except Refused as refusal:
                problems.append(f"line {line} ({data['email']}): {refusal.message}")
    return added, problems


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    added, problems = import_file(open_store(os.environ), sys.argv[1])
    print(*problems, f"Added {added} member(s); skipped {len(problems)}.", sep="\n")
