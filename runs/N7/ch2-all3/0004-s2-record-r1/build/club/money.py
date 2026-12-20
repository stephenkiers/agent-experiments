"""Money: reading an amount as a person types it, dividing a cost, and working out who pays whom.

`split_evenly` and `plan_payments` are the defaults. The server can use other ones through the
`COST_SPLITTER` and `SETTLEMENT_PLANNER` settings (see `startup.py`).
"""

from __future__ import annotations

import re
from itertools import combinations

from .refusals import bad_request

# An optional currency sign, pounds, then an optional point or comma and one or two digits of pence.
_AMOUNT = re.compile(r"[£€$]?\s*(\d+)(?:[.,](\d{1,2}))?")
AMOUNT_HELP = "Please write the amount as a number such as 12.50, with or without the currency sign."


def parse_amount(value: object) -> int:
    """An amount in whole pence. Raises a refusal for anything a person would not type as money."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise bad_request(AMOUNT_HELP, "amount_bad")
    match = _AMOUNT.fullmatch(str(value).strip())
    if match is None:
        raise bad_request(AMOUNT_HELP, "amount_bad")
    pounds, pence = match.group(1), match.group(2) or ""
    return int(pounds) * 100 + int(pence.ljust(2, "0"))


def money_text(pence: int, symbol: str) -> str:
    sign = "-" if pence < 0 else ""
    pence = abs(pence)
    return f"{sign}{symbol}{pence // 100}.{pence % 100:02d}"


def split_evenly(amount_pence: int, member_ids: list[int]) -> list[int]:
    """One share per head, in the same order. The odd pennies go one each to the first heads."""
    if not member_ids:
        return []
    share, extra = divmod(amount_pence, len(member_ids))
    return [share + (1 if index < extra else 0) for index in range(len(member_ids))]


EXACT_LIMIT = 12   # up to this many people with a balance, the fewest payments are found exactly
SMALL_GROUP = 4    # beyond that, zero-sum groups of up to this size are looked for


def plan_payments(balances: list[dict]) -> list[dict]:
    """Who pays whom, from balances (positive: is owed money).

    Balances that cancel out in groups (+10, -6, -4 is one group) are settled group by group, so the
    payments never number more than the people with a balance minus the groups. Exact for up to
    EXACT_LIMIT people; beyond that the groups are found greedily, which is still never worse than
    settling everyone in one lump.
    """
    people = [(b["member_id"], b["balance_pence"]) for b in balances if b["balance_pence"] != 0]
    if not people:
        return []
    values = [balance for _member_id, balance in people]
    if len(values) <= EXACT_LIMIT:
        groups = _zero_sum_groups_exact(values)
    else:
        groups = _zero_sum_groups_greedy(values)
    payments: list[dict] = []
    for group in groups:
        payments.extend(_settle_group([[people[index][0], people[index][1]] for index in group]))
    return payments


def _zero_sum_groups_exact(values: list[int]) -> list[list[int]]:
    """The partition of the indexes into zero-sum groups that has the most groups."""
    n = len(values)
    full = (1 << n) - 1
    sums = [0] * (full + 1)
    for mask in range(1, full + 1):
        low = mask & -mask
        sums[mask] = sums[mask ^ low] + values[low.bit_length() - 1]
    impossible = -(10 ** 9)
    best = [impossible] * (full + 1)
    pick = [0] * (full + 1)
    best[0] = 0
    for mask in range(1, full + 1):
        if sums[mask] != 0:
            continue
        low = mask & -mask
        rest = mask ^ low
        sub = rest
        while True:
            group = sub | low
            if sums[group] == 0 and best[mask ^ group] > impossible and 1 + best[mask ^ group] > best[mask]:
                best[mask] = 1 + best[mask ^ group]
                pick[mask] = group
            if sub == 0:
                break
            sub = (sub - 1) & rest
    groups: list[list[int]] = []
    mask = full
    while mask:
        group = pick[mask] or mask   # balances always sum to nothing, so pick is never empty; guard anyway
        groups.append([index for index in range(n) if group >> index & 1])
        mask ^= group
    return groups


def _zero_sum_groups_greedy(values: list[int]) -> list[list[int]]:
    """Take out small zero-sum groups while there are any; what is left is one group."""
    remaining = list(range(len(values)))
    groups: list[list[int]] = []
    while remaining:
        found = None
        for size in range(2, min(SMALL_GROUP, len(remaining)) + 1):
            found = next((list(combo) for combo in combinations(remaining, size)
                          if sum(values[index] for index in combo) == 0), None)
            if found is not None:
                break
        if found is None:
            groups.append(remaining)
            break
        groups.append(found)
        remaining = [index for index in remaining if index not in found]
    return groups


def _settle_group(group: list[list[int]]) -> list[dict]:
    """Pay within one zero-sum group: largest debts to largest credits. Never more than people - 1."""
    owed = sorted(([member_id, balance] for member_id, balance in group if balance > 0),
                  key=lambda item: (-item[1], item[0]))
    owing = sorted(([member_id, -balance] for member_id, balance in group if balance < 0),
                   key=lambda item: (-item[1], item[0]))
    payments: list[dict] = []
    index = 0
    for debtor in owing:
        while debtor[1] > 0 and index < len(owed):
            creditor = owed[index]
            amount = min(debtor[1], creditor[1])
            payments.append({"from": debtor[0], "to": creditor[0], "amount_pence": amount})
            debtor[1] -= amount
            creditor[1] -= amount
            if creditor[1] == 0:
                index += 1
    return payments
