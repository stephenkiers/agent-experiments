"""Money: whole pence as integers everywhere inside the club, pounds and pence only at the edge.

A member types an amount as people do: an optional currency sign, a point or a comma before the
pence, at most two figures of pence. Anything finer is refused, never rounded.
"""

from __future__ import annotations

import re
from decimal import ROUND_HALF_DOWN, Decimal, InvalidOperation, localcontext


_TYPED = re.compile(r"(?:[£€$]\s*)?(\d+)(?:[.,](\d{1,2}))?")


class BadAmount(ValueError):
    """The text is not an amount; the message says what is wanted, in plain words."""


def parse_amount(value: object) -> int:
    """Pence for what a member typed: '12.50', '£12.50', '12,5', '12' or a plain number."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise BadAmount("Please give the amount as pounds and pence, such as 12.50.")
    text = str(value).strip()
    found = _TYPED.fullmatch(text)
    if not found:
        raise BadAmount("The amount must be pounds and pence such as 12.50, with at most two figures "
                        "after the point.")
    pounds, pence = found.group(1), (found.group(2) or "").ljust(2, "0")
    return int(pounds) * 100 + int(pence or 0)


def show_amount(pence: int, symbol: str) -> str:
    """12.50 with the club's currency sign in front, for people to read."""
    sign = "-" if pence < 0 else ""
    return f"{sign}{symbol}{abs(pence) // 100}.{abs(pence) % 100:02d}"


def format_foreign(hundredths: int) -> str:
    """1500.00: an amount in another currency, always two figures after the point."""
    return f"{hundredths // 100}.{hundredths % 100:02d}"


def parse_rate(value: object) -> tuple[str, Decimal]:
    """(text as given, number) for a rate above 0, given as a number or as text such as '0.0091'."""
    wanted = "The rate must be a number above 0, such as 0.0091."
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise BadAmount(wanted)
    text = value.strip() if isinstance(value, str) else str(value)
    try:
        number = Decimal(text)
    except InvalidOperation:
        raise BadAmount(wanted)
    if not number.is_finite() or number <= 0 or number > Decimal("1e9"):
        raise BadAmount(wanted)
    return text, number


def parse_currency(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z]{3}", value.strip()):
        raise BadAmount("The currency must be three letters, such as KGS or HNL.")
    return value.strip().upper()


def convert(hundredths: int, rate: Decimal) -> int:
    """Pence for an amount (in hundredths of a unit) at a rate: to the nearest penny, an exact half
    penny rounded down."""
    with localcontext() as context:
        context.prec = 60
        pence = Decimal(hundredths) * rate
        return int(pence.quantize(Decimal(1), rounding=ROUND_HALF_DOWN))
