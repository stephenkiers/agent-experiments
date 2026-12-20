"""The club's way of dividing one cost: equal shares. `COST_SPLITTER` names a replacement module."""

from __future__ import annotations


def split(amount_pence: int, member_ids: list[int]) -> list[int]:
    """Pence for each head, in the order given.

    `member_ids` has one entry per head in sign-up order, so a member with a guest appears twice.
    The odd pennies go one each to the first heads.
    """
    share, spare = divmod(amount_pence, len(member_ids))
    return [share + (1 if position < spare else 0) for position in range(len(member_ids))]
