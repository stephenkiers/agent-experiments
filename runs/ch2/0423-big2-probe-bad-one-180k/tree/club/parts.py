"""Paying a payment in parts: what has been paid and what is left of a settled payment.

A payment line is `{"from", "to", "amount_pence", "paid", "parts": [{"amount_pence", "at"}]}`. `paid` is
true once nothing is left, or once a call without an amount marked the whole of what was left as paid.
Lines made before parts were kept have `paid` only, and no `parts`.
"""

from __future__ import annotations


def parts_of(line: dict) -> list[dict]:
    return list(line.get("parts") or [])


def paid_so_far(line: dict) -> int:
    if line.get("paid"):
        return line["amount_pence"]
    return min(sum(part["amount_pence"] for part in parts_of(line)), line["amount_pence"])


def left_of(line: dict) -> int:
    return line["amount_pence"] - paid_so_far(line)


def shown(line: dict) -> dict:
    """The line with what has been paid so far, what is left, and the parts."""
    return {**line, "paid": bool(line.get("paid", False)), "paid_so_far_pence": paid_so_far(line),
            "left_pence": left_of(line), "parts": [dict(part) for part in parts_of(line)]}


def text(pence: int, symbol: str) -> str:
    digits = str(pence).zfill(3)
    return symbol + digits[:-2] + "." + digits[-2:]
