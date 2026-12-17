"""Money is kept in whole pence: reading an amount as a person types it, and writing one out."""

from __future__ import annotations

import re

from .refusals import bad_request

CURRENCY_SIGNS = ("£", "€", "$")


def read_amount(value: object, currency_symbol: str) -> int:
    """'£12', '12,5 €', ' 12.50 ' or 12.5 as pence. Anything doubtful is refused, never guessed."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise _unreadable()
    try:
        text = str(value).strip()
    except ValueError:  # a whole number too long for Python to write out
        raise _unreadable()
    signs = {*CURRENCY_SIGNS, currency_symbol.strip()} - {""}
    sign = "|".join(re.escape(s) for s in sorted(signs, key=len, reverse=True))
    found = re.fullmatch(rf"(?P<before>(?:{sign})\s*)?(?P<whole>[0-9]{{1,12}})(?:[.,](?P<part>[0-9]{{1,2}}))?"
                         rf"(?P<after>\s*(?:{sign}))?", text)
    if not found or (found["before"] and found["after"]):
        raise _unreadable()
    pence = int(found["whole"]) * 100 + int((found["part"] or "").ljust(2, "0"))
    if pence <= 0:
        raise bad_request("The amount must be more than zero.", "amount_not_positive")
    return pence


def write_amount(pence: int, currency_symbol: str) -> str:
    return f"{currency_symbol}{pence // 100}.{pence % 100:02d}"


def _unreadable():
    return bad_request("Please write the amount as a number such as 12 or 12.50, "
                       "with no more than two decimals.", "amount_bad")
