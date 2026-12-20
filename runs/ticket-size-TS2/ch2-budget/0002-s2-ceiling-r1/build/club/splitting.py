"""How one cost is divided. Replaceable with `COST_SPLITTER`, a module with the same `split`."""

from __future__ import annotations


def split(amount_pence: int, member_ids: list[int]) -> list[int]:
    """Equal shares, one per head; `member_ids` has a member once per head, in sign-up order.

    The odd pennies go one each to the first heads.
    """
    share, odd = divmod(amount_pence, len(member_ids))
    return [share + (1 if head < odd else 0) for head in range(len(member_ids))]
