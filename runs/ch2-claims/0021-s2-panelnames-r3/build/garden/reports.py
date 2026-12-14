"""The committee's three totals and the examiner's spreadsheet."""

import csv
import io

from .clock import financial_year, financial_year_of
from .errors import invalid
from .money import format_pounds

COLUMNS = ["number", "member", "category", "spent_on", "amount", "status", "paid_on", "reference"]


def summary(app):
    """Waiting and owed are everything outstanding; paid is this April-March year."""
    start, end = financial_year_of(app.clock.today())

    def total(where, *values):
        pence = app.db.one(f"SELECT COALESCE(SUM(amount), 0) FROM claims WHERE {where}", *values)[0]
        return format_pounds(pence)

    return {
        "waiting": total("status = 'submitted'"),
        "owed": total("status = 'approved'"),
        "paid": total("status = 'paid' AND paid_on BETWEEN ? AND ?",
                      start.isoformat(), end.isoformat()),
    }


def export_csv(app, year=None):
    """Every claim, oldest first; with `year`, those spent in the year starting that April."""
    sql = ("SELECT c.*, m.name AS member FROM claims c JOIN members m ON m.id = c.member_id")
    values = []
    if year is not None:
        if not (year.isascii() and year.isdigit() and 1 <= int(year) <= 9998):
            raise invalid("year", "Give the year the financial year starts in, for example 2026.")
        start, end = financial_year(int(year))
        sql += " WHERE c.spent_on BETWEEN ? AND ?"
        values = [start.isoformat(), end.isoformat()]
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(COLUMNS)
    for row in app.db.all(sql + " ORDER BY c.seq", *values):
        writer.writerow([
            row["id"], _safe(row["member"]), _safe(row["category"]), row["spent_on"],
            format_pounds(row["amount"]), row["status"], row["paid_on"] or "",
            _safe(row["reference"] or ""),
        ])
    return output.getvalue()


def _safe(text):
    """Stop a spreadsheet treating typed text as a formula."""
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text
