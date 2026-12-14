"""Load a member list in one go: python3 tools/import_members.py DATA_DIR members.csv

The CSV needs a header row with the columns email, name and (optionally) phone.
Addresses that are already members are skipped. Safe to run while the server is up.
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from club import members  # noqa: E402
from club.app import App  # noqa: E402
from club.errors import Refused  # noqa: E402


def main(data_dir, path):
    app = App(data_dir)
    added = 0
    with open(path, newline="", encoding="utf-8-sig") as handle:
        for line, row in enumerate(csv.DictReader(handle), start=2):
            try:
                with app.unit() as unit:
                    members.add(unit, {key: row.get(key) for key in ("email", "name", "phone")})
                added += 1
            except Refused as refusal:
                print(f"line {line} skipped: {refusal}")
    print(f"{added} member(s) added")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
