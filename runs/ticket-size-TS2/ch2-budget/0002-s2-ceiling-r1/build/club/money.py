"""Amounts of money: kept as whole pence, read the way a person types them."""

from __future__ import annotations

import math
import re
from decimal import Decimal

from .refusals import Refusal, bad_request

SIGNS = ("£", "€", "$")
_NUMBER = re.compile(r"([0-9]{1,9})(?:[.,]([0-9]{1,2}))?")


def read_amount(value: object, currency_symbol: str) -> int:
    """Pence from "£12.50", "12,5", 12 and the like. Anything unclear is refused, never guessed."""
    if isinstance(value, str):
        text = _without_sign(value.strip(), currency_symbol)
    elif isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        # The shortest way of writing the number, never in scientific notation.
        text = format(Decimal(repr(value)), "f").removesuffix(".0")
    else:
        raise _unreadable()
    found = _NUMBER.fullmatch(text)
    if not found:
        raise _unreadable()
    pounds, pennies = found.groups()
    pence = int(pounds) * 100 + int((pennies or "").ljust(2, "0"))
    if pence <= 0:
        raise bad_request("The amount must be more than nothing.", "amount_bad")
    return pence


def write_amount(pence: int, currency_symbol: str) -> str:
    return f"{currency_symbol}{pence // 100}.{pence % 100:02d}"


def _without_sign(text: str, currency_symbol: str) -> str:
    """Take off one currency sign, written before or after the figures."""
    for sign in (currency_symbol, *SIGNS):
        if not sign:
            continue
        if text.startswith(sign):
            return text[len(sign):].strip()
        if text.endswith(sign):
            return text[:-len(sign)].strip()
    return text


def _unreadable() -> Refusal:
    return bad_request("Please write the amount as a plain figure such as 12 or 12.50.", "amount_bad")
