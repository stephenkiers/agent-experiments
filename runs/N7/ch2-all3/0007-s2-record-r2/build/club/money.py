"""Money on a trip: reading amounts, sharing a cost, and working out who pays whom.

Two parts can be swapped without touching the rest of the club:

- `split(amount_pence, member_ids)` shares one cost. `member_ids` has a member once per head (a
  host twice when they bring a guest) in sign-up order; it returns one amount per head, in order.
  Set `COST_SPLITTER` to the name of a module with a `split` function to replace it.
- `plan(balances)` says who pays whom. `balances` is a list of `{"member_id", "balance_pence"}`
  (positive means owed money); it returns `{"from", "to", "amount_pence"}` payments. Set
  `SETTLEMENT_PLANNER` to the name of a module with a `plan` function to replace it.
"""

from __future__ import annotations

import importlib
import itertools
import re
from dataclasses import dataclass
from typing import Callable

from .refusals import bad_request
from .settings import StartupProblem

# An amount as a person types it: an optional currency sign, whole pounds, an optional point or
# comma with one or two decimals, and an optional currency sign at the end. Nothing else.
AMOUNT = re.compile(r"^\s*([£€$])?\s*(\d+)(?:[.,](\d{1,2}))?\s*([£€$])?\s*$")


def read_amount(value: object) -> int:
    """An amount in pence, read the way a person types it. Anything else is refused."""
    if isinstance(value, bool):
        raise bad_request(_AMOUNT_MESSAGE, "amount_bad")
    if isinstance(value, int):
        text = str(value)
    elif isinstance(value, float):
        text = repr(value)
    elif isinstance(value, str):
        text = value
    else:
        raise bad_request(_AMOUNT_MESSAGE, "amount_bad")
    found = AMOUNT.match(text)
    if not found or (found.group(1) and found.group(4)):
        raise bad_request(_AMOUNT_MESSAGE, "amount_bad")
    pounds, decimals = found.group(2), found.group(3) or ""
    pence = int(pounds) * 100 + (int(decimals.ljust(2, "0")) if decimals else 0)
    if pence <= 0:
        raise bad_request("A cost must be more than nothing.", "amount_zero")
    return pence


_AMOUNT_MESSAGE = "The amount must be a sum of money such as 12.50 or £12.50."


def pence_text(pence: int, symbol: str) -> str:
    """How an amount is written in a mail: '£12.50'."""
    return f"{symbol}{pence // 100}.{pence % 100:02d}"


def split(amount_pence: int, member_ids: list[int]) -> list[int]:
    """Share equally. The odd pennies go one each to the first people in sign-up order."""
    count = len(member_ids)
    base, extra = divmod(amount_pence, count)
    return [base + (1 if index < extra else 0) for index in range(count)]


def plan(balances: list[dict]) -> list[dict]:
    """The payments that clear the balances, with as few as can be managed.

    The people are split into as many groups as possible whose balances cancel out among themselves
    (an exact search). Each group of k people then needs at most k - 1 payments. Anyone left over
    (only if the balances do not add to zero) is settled as one more group.
    """
    remaining = {item["member_id"]: item["balance_pence"] for item in balances if item["balance_pence"]}
    payments: list[dict] = []
    covered: set[int] = set()
    for group in _most_zero_sum_groups(remaining):
        payments.extend(_settle_group({member: remaining[member] for member in group}))
        covered.update(group)
    leftover = {member: amount for member, amount in remaining.items() if member not in covered}
    if leftover:
        payments.extend(_settle_group(leftover))
    return payments


def _most_zero_sum_groups(balances: dict[int, int]) -> tuple[tuple[int, ...], ...]:
    """The largest number of disjoint groups, each with balances summing to zero."""
    return _best_split(tuple(sorted(balances)), balances, {})


def _best_split(ids: tuple[int, ...], balances: dict[int, int],
                memo: dict[tuple[int, ...], tuple[tuple[int, ...], ...]]) -> tuple[tuple[int, ...], ...]:
    if ids in memo:
        return memo[ids]
    best: tuple[tuple[int, ...], ...] = ()
    if ids:
        first, rest = ids[0], ids[1:]
        best = _best_split(rest, balances, memo)  # the first person is in no group
        for size in range(1, len(rest) + 1):
            for chosen in itertools.combinations(rest, size):
                if balances[first] + sum(balances[member] for member in chosen) != 0:
                    continue
                left = tuple(member for member in rest if member not in chosen)
                candidate = ((first, *chosen),) + _best_split(left, balances, memo)
                if len(candidate) > len(best):
                    best = candidate
    memo[ids] = best
    return best


def _settle_group(balances: dict[int, int]) -> list[dict]:
    owed = sorted(([member, amount] for member, amount in balances.items() if amount > 0),
                  key=lambda item: -item[1])
    owing = sorted(([member, -amount] for member, amount in balances.items() if amount < 0),
                   key=lambda item: -item[1])
    payments = []
    i = j = 0
    while i < len(owed) and j < len(owing):
        amount = min(owed[i][1], owing[j][1])
        payments.append({"from": owing[j][0], "to": owed[i][0], "amount_pence": amount})
        owed[i][1] -= amount
        owing[j][1] -= amount
        if owed[i][1] == 0:
            i += 1
        if owing[j][1] == 0:
            j += 1
    return payments


@dataclass(frozen=True)
class MoneyRules:
    split: Callable[[int, list[int]], list[int]]
    plan: Callable[[list[dict]], list[dict]]


def load_money_rules(splitter: str | None, planner: str | None) -> MoneyRules:
    """The rules to use: this module's, unless a module is named in the environment."""
    return MoneyRules(
        split=_named_function(splitter, "split", "COST_SPLITTER", split),
        plan=_named_function(planner, "plan", "SETTLEMENT_PLANNER", plan),
    )


def _named_function(module_name: str | None, function_name: str, setting: str, default: Callable) -> Callable:
    if not module_name:
        return default
    try:
        module = importlib.import_module(module_name)
    except Exception:
        raise StartupProblem(f"The module {module_name} named in {setting} could not be loaded.")
    function = getattr(module, function_name, None)
    if not callable(function):
        raise StartupProblem(f"The module {module_name} named in {setting} has no {function_name} function.")
    return function
