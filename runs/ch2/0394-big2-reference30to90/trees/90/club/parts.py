"""Paying in parts: what has been paid of one settled payment, and what is left.

A payment is a dict of the frozen settlement: `amount_pence`, `paid`, and `parts`, the list of
`{"amount_pence", "at"}` paid so far, oldest first. `closed` is set when a call without an amount
marked the rest as paid; that adds no part. Older figures have neither key.
"""

from __future__ import annotations


def paid_so_far(payment: dict) -> int:
    if payment.get("paid"):
        return payment["amount_pence"]
    return sum(part["amount_pence"] for part in payment.get("parts", []))


def left(payment: dict) -> int:
    return payment["amount_pence"] - paid_so_far(payment)


def with_parts(payment: dict) -> dict:
    """The payment as shown, with what is paid, what is left, and the parts."""
    return {**payment, "paid_so_far_pence": paid_so_far(payment), "left_pence": left(payment),
            "parts": [dict(part) for part in payment.get("parts", [])]}
