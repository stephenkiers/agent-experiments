"""Money: whole pence as integers everywhere inside the club, pounds and pence only at the edge.

A member types an amount as people do: an optional currency sign, a point or a comma before the
pence, at most two figures of pence. Anything finer is refused, never rounded.
"""

from __future__ import annotations

import re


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


def pence_of(value) -> int:
    """Whole pence for an exact amount (a Fraction, Decimal or number of pence): the nearest penny,
    an exact half penny rounded down."""
    from fractions import Fraction
    value = Fraction(value)
    whole = value.numerator // value.denominator
    return whole + 1 if value - whole > Fraction(1, 2) else whole


def whole_or_tenth_percent(value: object):
    """The exact percent (a Fraction) for a number above 0 and up to 100 with at most one figure after
    the point; None for anything else."""
    from fractions import Fraction
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, float) and (value != value or value in (float("inf"), float("-inf"))):
        return None
    exact = Fraction(repr(value))
    if not 0 < exact <= 100 or (exact * 10).denominator != 1:
        return None
    return exact


_RATE = re.compile(r"\d+(?:\.\d+)?")


def parse_rate(value: object) -> tuple[object, str]:
    """A rate above 0, as a number or as text such as '0.0091': (exact Fraction, text as given)."""
    from fractions import Fraction
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise BadAmount("The rate must be a number above 0.")
    text = value.strip() if isinstance(value, str) else repr(value)
    if not _RATE.fullmatch(text):
        raise BadAmount("The rate must be a number above 0, such as 0.0091.")
    rate = Fraction(text)
    if rate <= 0:
        raise BadAmount("The rate must be a number above 0.")
    return rate, text


def show_minor(minor: int) -> str:
    """1500 hundredths as '15.00': two figures after the point."""
    return f"{minor // 100}.{minor % 100:02d}"
