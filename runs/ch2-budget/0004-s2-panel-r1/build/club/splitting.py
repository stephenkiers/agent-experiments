"""How one cost is divided. The club can swap this: set `COST_SPLITTER` to a module with `split`.

`split(amount_pence, heads)` gets one head per person sharing, in sign-up order, each
`{"member_id": ..., "guest": True or False}` (a guest follows the member who pays for them). It
returns one whole number of pence, zero or more, for each head, adding up to the amount.
"""

from __future__ import annotations


def split(amount_pence: int, heads: list[dict]) -> list[int]:
    """Equal shares; the odd pennies go one each to the first in sign-up order."""
    share, odd = divmod(amount_pence, len(heads))
    return [share + 1 if index < odd else share for index in range(len(heads))]
