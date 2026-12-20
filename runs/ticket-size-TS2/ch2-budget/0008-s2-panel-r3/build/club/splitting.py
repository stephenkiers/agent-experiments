"""How one cost is divided. Swap it by naming another module in `COST_SPLITTER`.

A splitter module has `split(amount_pence, heads) -> list[int]`: one share for each head, in the
same order, adding up to the amount. `heads` is in sign-up order, a guest right after the member who
brought them (and carrying that member's id, because that member pays).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Head:
    member_id: int
    is_guest: bool = False


def split(amount_pence: int, heads: list[Head]) -> list[int]:
    """Equal shares; the odd pennies go one each to the first heads."""
    each, odd = divmod(amount_pence, len(heads))
    return [each + 1 if position < odd else each for position in range(len(heads))]
