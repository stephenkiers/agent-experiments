"""The claims spreadsheet for the treasurers and the examiner."""

import csv
import io

from .claims import all_rows
from .money import format_pounds

COLUMNS = ["number", "member", "category", "spent_on", "amount", "status", "paid_on", "reference"]


def _safe(text):
    """Stop a spreadsheet from running typed text as a formula."""
    risky = text.startswith(("\t", "\r", "\n")) or text.lstrip().startswith(("=", "+", "-", "@"))
    return "'" + text if risky else text


def claims_csv(conn):
    names = dict(conn.execute("SELECT id, name FROM members").fetchall())
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(COLUMNS)
    for row in all_rows(conn):
        writer.writerow([
            row["id"],
            _safe(names[row["member_id"]]),
            _safe(row["category"]),
            row["spent_on"],
            format_pounds(row["amount_pence"]),
            row["status"],
            row["paid_on"] or "",
            _safe(row["reference"] or ""),
        ])
    return output.getvalue()
