"""The CSV for the accounts, matching the treasurer's spreadsheet."""

import csv
import io

from . import money

COLUMNS = ["number", "member", "category", "spent_on", "amount", "status", "paid_on", "reference"]


def _safe(text):
    """Stop a spreadsheet running typed text as a formula."""
    if text.startswith(("\t", "\r", "\n")) or text.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


def claims_csv(ctx):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(COLUMNS)
    rows = ctx.db.execute(
        "SELECT claims.*, COALESCE(members.name, members.email) AS member_name"
        " FROM claims JOIN members ON members.id = claims.member_id ORDER BY claims.id"
    )
    for row in rows:
        writer.writerow([
            row["id"],
            _safe(row["member_name"]),
            _safe(row["category"]),
            row["spent_on"],
            money.show(row["amount"]),
            row["status"],
            row["paid_on"] or "",
            _safe(row["reference"] or ""),
        ])
    return out.getvalue()
