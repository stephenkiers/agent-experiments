"""Dividing one cost between heads. Another module with the same `split` can be named in
`COST_SPLITTER`.
"""

from __future__ import annotations


def split(amount_pence: int, member_ids: list[int]) -> list[int]:
    """Equal shares, one per head, in the order given.

    `member_ids` has a member's id once per head (twice when they bring a guest), in sign-up order.
    Odd pennies go one each to the first heads.
    """
    share, spare = divmod(amount_pence, len(member_ids))
    return [share + 1 if position < spare else share for position in range(len(member_ids))]
