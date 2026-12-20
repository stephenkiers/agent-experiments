"""Money: reading an amount as a person types it, dividing a cost, and working out who pays whom.

`split_evenly` and `plan_payments` are the defaults. The server can use other ones through the
`COST_SPLITTER` and `SETTLEMENT_PLANNER` settings (see `startup.py`).
"""

from __future__ import annotations

import re
from itertools import combinations

from .refusals import bad_request

# Pounds, then an optional point or comma and one or two digits of pence; one currency sign before or after.
_AMOUNT = re.compile(r"(?:[£€$]\s*(\d+)(?:[.,](\d{1,2}))?|(\d+)(?:[.,](\d{1,2}))?(?:\s*[£€$])?)")
AMOUNT_HELP = "Please write the amount as a number such as 12.50, with or without the currency sign."


def parse_amount(value: object) -> int:
    """An amount in whole pence. Raises a refusal for anything a person would not type as money."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise bad_request(AMOUNT_HELP, "amount_bad")
    match = _AMOUNT.fullmatch(str(value).strip())
    if match is None:
        raise bad_request(AMOUNT_HELP, "amount_bad")
    pounds, pence = match.group(1) or match.group(3), match.group(2) or match.group(4) or ""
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


def plan_payments(balances: list[dict]) -> list[dict]:
    """Who pays whom, from balances (positive: is owed money), in as few payments as can be: the people
    are split into as many groups whose balances cancel out as possible, and each group settles itself.
    """
    people = [(b["member_id"], b["balance_pence"]) for b in balances if b["balance_pence"] != 0]
    return [payment for group in _cancelling_groups(people) for payment in _settle(group)]


# The most combinations searched exactly. Above this, small cancelling groups are taken out first.
_SEARCH_LIMIT = 500_000


def _cancelling_groups(people: list[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    """The people split into the most groups that each add up to nothing."""
    by_amount: dict[int, list] = {}
    for person in sorted(people):
        by_amount.setdefault(person[1], []).append(person)
    groups = []
    # two opposite balances are always a group of their own
    for amount in sorted(by_amount):
        while amount > 0 and by_amount[amount] and by_amount.get(-amount):
            groups.append([by_amount[amount].pop(0), by_amount[-amount].pop(0)])
    left = {amount: found for amount, found in by_amount.items() if found}
    size = 1
    for found in left.values():
        size *= len(found) + 1
    for width in (3, 4):  # only for very large, very mixed trips
        if size <= _SEARCH_LIMIT:
            break
        rest = [person for found in left.values() for person in found]
        while len(rest) >= width:
            group = _small_group(rest, width)
            if group is None:
                break
            groups.append(group)
            rest = [person for person in rest if person not in group]
        left = {}
        for person in rest:
            left.setdefault(person[1], []).append(person)
        size = 1
        for found in left.values():
            size *= len(found) + 1
    if not left:
        return groups
    if size > _SEARCH_LIMIT:
        return groups + [[person for found in left.values() for person in found]]

    # A state is how many of each amount are still to be placed, written as one number.
    amounts = sorted(left)
    steps, step = [], 1
    for amount in amounts:
        steps.append(step)
        step *= len(left[amount]) + 1
    best = [0] * size     # the most groups that can be closed among these people
    total = [0] * size
    took = [0] * size     # which amount was taken to reach the best
    for state in range(1, size):
        chosen = -1
        for index, amount in enumerate(amounts):
            if state // steps[index] % (len(left[amount]) + 1):
                smaller = state - steps[index]
                total[state] = total[smaller] + amount
                if chosen < 0 or best[smaller] > best[state - steps[chosen]]:
                    chosen = index
        took[state] = chosen
        best[state] = best[state - steps[chosen]] + (total[state] == 0)
    state, group = size - 1, []
    while state:
        index = took[state]
        group.append(left[amounts[index]].pop())
        state -= steps[index]
        if total[state] == 0:
            groups.append(group)
            group = []
    return groups


def _small_group(people: list[tuple[int, int]], width: int) -> list[tuple[int, int]] | None:
    """`width` people whose balances cancel out, if there are any."""
    last = {}
    for position, person in enumerate(people):
        last.setdefault(person[1], []).append(position)
    for chosen in combinations(range(len(people)), width - 1):
        wanted = -sum(people[position][1] for position in chosen)
        for position in last.get(wanted, []):
            if position > chosen[-1]:
                return [people[i] for i in (*chosen, position)]
    return None


def _settle(group: list[tuple[int, int]]) -> list[dict]:
    """Largest debts to largest credits: at most one payment fewer than the people in the group."""
    owed = sorted(([m, amount] for m, amount in group if amount > 0), key=lambda item: (-item[1], item[0]))
    owing = sorted(([m, -amount] for m, amount in group if amount < 0), key=lambda item: (-item[1], item[0]))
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
