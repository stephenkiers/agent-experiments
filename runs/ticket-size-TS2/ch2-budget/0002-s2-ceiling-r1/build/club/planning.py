"""Who pays whom. Replaceable with `SETTLEMENT_PLANNER`, a module with the same `plan`.

A group of people whose balances cancel out needs one payment fewer than it has people, so the
fewest payments come from splitting everyone into as many such groups as possible.
"""

from __future__ import annotations

from collections import Counter
from functools import lru_cache
from itertools import combinations
from math import prod

Person = tuple[int, int]  # member id, balance in pence (positive: is owed money)

SEARCH_LIMIT = 300_000  # the most combinations the exact search will look through


def plan(balances: list[dict]) -> list[dict]:
    people = [(line["member_id"], line["balance_pence"]) for line in balances if line["balance_pence"]]
    groups: list[list[Person]] = []
    # Small cancelling groups are cheap to find. Pairs are always worth taking; threes are only
    # taken when there are too many different balances to search them all.
    while _take_group(people, groups, 2):
        pass
    while _search_size(people) > SEARCH_LIMIT and _take_group(people, groups, 3):
        pass
    if people:
        groups += _most_groups(people) if _search_size(people) <= SEARCH_LIMIT else [people]
    return [payment for group in groups for payment in _settle_group(group)]


def _take_group(people: list[Person], groups: list[list[Person]], size: int) -> bool:
    for group in combinations(people, size):
        if sum(balance for _, balance in group) == 0:
            groups.append(list(group))
            for person in group:
                people.remove(person)
            return True
    return False


def _search_size(people: list[Person]) -> int:
    return prod(count + 1 for count in Counter(balance for _, balance in people).values())


def _most_groups(people: list[Person]) -> list[list[Person]]:
    """Split into the largest number of cancelling groups.

    People with the same balance are interchangeable, so the search counts how many of each
    balance are left, which stays small when shares are alike.
    """
    amounts = sorted({balance for _, balance in people})
    waiting = {amount: [person for person in people if person[1] == amount] for amount in amounts}

    def without(counts: tuple[int, ...], index: int) -> tuple[int, ...]:
        return counts[:index] + (counts[index] - 1,) + counts[index + 1:]

    @lru_cache(maxsize=None)
    def best(counts: tuple[int, ...]) -> int:
        if not any(counts):
            return 0
        cancels = sum(amount * count for amount, count in zip(amounts, counts)) == 0
        return cancels + max(best(without(counts, i)) for i, count in enumerate(counts) if count)

    counts = tuple(len(waiting[amount]) for amount in amounts)
    groups: list[list[Person]] = []
    group: list[Person] = []
    while any(counts):
        index = max((i for i, count in enumerate(counts) if count), key=lambda i: best(without(counts, i)))
        counts = without(counts, index)
        group.append(waiting[amounts[index]].pop())
        if sum(balance for _, balance in group) == 0:
            groups.append(group)
            group = []
    return groups


def _settle_group(group: list[Person]) -> list[dict]:
    """Largest debtor pays largest creditor until everyone is square."""
    owed = sorted(([balance, member] for member, balance in group if balance > 0), reverse=True)
    owing = sorted(([-balance, member] for member, balance in group if balance < 0), reverse=True)
    payments = []
    while owed and owing:
        amount = min(owed[0][0], owing[0][0])
        payments.append({"from": owing[0][1], "to": owed[0][1], "amount_pence": amount})
        for side in (owed, owing):
            side[0][0] -= amount
            if not side[0][0]:
                side.pop(0)
    return payments
