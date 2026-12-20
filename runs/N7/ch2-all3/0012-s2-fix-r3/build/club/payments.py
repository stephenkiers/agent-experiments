"""Working out who pays whom (B7): given each person's balance, return the payments.

`plan(balances)` takes a list of `{"member_id", "balance_pence"}` (positive: they are owed money) and
returns a list of `{"from", "to", "amount_pence"}`.

It makes as few payments as it can: never more than the number of people with a balance, less the
number of groups among them whose balances cancel out on their own. Groups are found exactly for
small trips, and by a quicker sweep for large ones. A different planner can be named with
`SETTLEMENT_PLANNER`.
"""

from __future__ import annotations

from itertools import combinations

EXACT_LIMIT = 18  # up to this many people (pairs aside), the best grouping is searched for exactly
SWEEP_SIZE = 5    # above that, cancelling groups up to this size are taken out first


def plan(balances: list[dict]) -> list[dict]:
    people = sorted(
        ((item["member_id"], item["balance_pence"]) for item in balances if item["balance_pence"] != 0),
        key=lambda person: person[0],
    )
    payments: list[dict] = []
    for group in _zero_sum_groups(people):
        payments.extend(_pay_within(group))
    return payments


def _zero_sum_groups(people: list[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    """Split the people into as many groups as possible, each whose balances add up to nothing."""
    groups: list[list[tuple[int, int]]] = []
    left = list(people)
    # two who cancel out can always be a group of their own without losing any other group
    waiting: dict[int, list[tuple[int, int]]] = {}
    for person in left:
        partners = waiting.get(-person[1])
        if partners:
            groups.append([partners.pop(), person])
        else:
            waiting.setdefault(person[1], []).append(person)
    left = sorted((person for same in waiting.values() for person in same), key=lambda person: person[0])
    # too many to search exactly: take small cancelling groups first
    size = 3
    while len(left) > EXACT_LIMIT and size <= SWEEP_SIZE:
        found = next((group for group in combinations(left, size) if sum(person[1] for person in group) == 0), None)
        if found is None:
            size += 1
            continue
        groups.append(list(found))
        left = [person for person in left if person not in found]
    if not left:
        return groups
    if len(left) <= EXACT_LIMIT:
        return groups + _exact_groups(left)
    return groups + [left]


def _exact_groups(people: list[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    """Best partition into zero-sum groups, found by dynamic programming over sets of people.

    `best[mask]` is the most times the running total can come back to zero while adding the people
    of `mask` one at a time."""
    count = len(people)
    full = (1 << count) - 1
    total = [0] * (full + 1)
    best = [0] * (full + 1)
    last = [0] * (full + 1)  # the person added last on the best way to this set
    for mask in range(1, full + 1):
        low = mask & -mask
        total[mask] = total[mask ^ low] + people[low.bit_length() - 1][1]
        most, chosen, rest = -1, 0, mask
        while rest:
            bit = rest & -rest
            if best[mask ^ bit] > most:
                most, chosen = best[mask ^ bit], bit
            rest ^= bit
        best[mask] = most + (total[mask] == 0)
        last[mask] = chosen
    groups: list[list[tuple[int, int]]] = []
    mask = full
    while mask:
        if total[mask] == 0 or not groups:
            groups.append([])
        groups[-1].append(people[last[mask].bit_length() - 1])
        mask ^= last[mask]
    return groups


def _pay_within(group: list[tuple[int, int]]) -> list[dict]:
    """Pay off one zero-sum group: each payment clears at least one person, so the group needs k-1 at most."""
    owed = [[member_id, balance] for member_id, balance in group if balance > 0]
    owing = [[member_id, -balance] for member_id, balance in group if balance < 0]
    payments = []
    first = second = 0
    while first < len(owing) and second < len(owed):
        amount = min(owing[first][1], owed[second][1])
        payments.append({"from": owing[first][0], "to": owed[second][0], "amount_pence": amount})
        owing[first][1] -= amount
        owed[second][1] -= amount
        if owing[first][1] == 0:
            first += 1
        if owed[second][1] == 0:
            second += 1
    return payments
