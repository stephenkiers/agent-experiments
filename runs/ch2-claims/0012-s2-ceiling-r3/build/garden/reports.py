"""Totals, and the CSV for the treasurer's spreadsheet."""

import csv
import io

from . import claim_store, money
from .clock import financial_year_start

COLUMNS = ["number", "member", "category", "spent_on", "amount", "status", "paid_on", "reference"]


def summary(app, request):
    year_start = financial_year_start(app.clock.today())
    year_end = year_start.replace(year=year_start.year + 1)
    totals = {"waiting": 0, "owed": 0, "paid": 0}
    for claim in claim_store.select(app.db):
        if claim["status"] == "submitted":
            totals["waiting"] += claim["amount"]
        elif claim["status"] == "approved":
            totals["owed"] += claim["amount"]
        elif claim["status"] == "paid":
            if year_start.isoformat() <= claim["paid_on"] < year_end.isoformat():
                totals["paid"] += claim["amount"]
    return 200, {name: money.show(pence) for name, pence in totals.items()}


def _cell(text):
    """Stop a spreadsheet treating typed text as a formula."""
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def export_csv(app, request):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(COLUMNS)
    for claim in claim_store.select(app.db):
        writer.writerow([
            claim["id"],
            _cell(claim["member_name"]),
            _cell(claim["category"]),
            claim["spent_on"],
            money.show(claim["amount"]),
            claim["status"],
            claim["paid_on"] or "",
            _cell(claim["reference"] or ""),
        ])
    return 200, out.getvalue()
