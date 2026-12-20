"""Dividing one cost between the people it is shared by (B8, BD2, B3).

`split(amount_pence, member_ids)` returns one amount in pence per entry of `member_ids`, in the same
order, adding up to the whole amount. A member who brings a guest appears twice in `member_ids`.
Each cost is divided on its own: the odd pennies go one each to the first people in the list, so
the earliest to sign up carry them. A different splitter can be named with `COST_SPLITTER`.
"""

from __future__ import annotations


def split(amount_pence: int, member_ids: list[int]) -> list[int]:
    count = len(member_ids)
    base, extra = divmod(amount_pence, count)
    return [base + (1 if position < extra else 0) for position in range(count)]
