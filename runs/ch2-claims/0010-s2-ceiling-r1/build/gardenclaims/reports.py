"""Totals for committee meetings and the CSV for the year-end spreadsheet."""
import csv
import io

from .claims import in_order
from .clock import financial_year_start, uk_date
from .money import format_money

COLUMNS = ["number", "member", "category", "spent_on", "amount", "status", "paid_on", "reference"]


def summary(state, now):
    year_start = financial_year_start(uk_date(now)).isoformat()
    year_end = f"{int(year_start[:4]) + 1}-03-31"
    totals = {"waiting": 0, "owed": 0, "paid": 0}
    for claim in state["claims"].values():
        if claim["status"] == "submitted":
            totals["waiting"] += claim["pence"]
        elif claim["status"] == "approved":
            totals["owed"] += claim["pence"]
        elif claim["status"] == "paid" and year_start <= claim["paid_on"] <= year_end:
            totals["paid"] += claim["pence"]
    return {name: format_money(pence) for name, pence in totals.items()}


def _safe_cell(text):
    """Stop a spreadsheet treating typed text as a formula."""
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def claims_csv(state):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(COLUMNS)
    for claim in in_order(state):
        writer.writerow([
            claim["id"], _safe_cell(state["members"][str(claim["member_id"])]["name"]),
            _safe_cell(claim["category"]), claim["spent_on"], format_money(claim["pence"]),
            claim["status"], claim["paid_on"] or "", _safe_cell(claim["reference"] or ""),
        ])
    return out.getvalue()
