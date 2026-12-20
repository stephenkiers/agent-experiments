"""Who pays whom. Swap it by naming another module in `SETTLEMENT_PLANNER`.

A planner module has `plan(balances) -> list[(from_id, to_id, amount_pence)]`. `balances` maps a
member id to what they paid minus what they owe, adds up to zero and has no zeros.

This one pays back the people who fronted the money in as few payments as possible: it splits the
members into as many groups that cancel out among themselves as it can, since a group of k people
needs only k - 1 payments. Beyond `EXACT_LIMIT` people that search is too slow, so it settles
exact opposites first and then the largest amounts.
"""

from __future__ import annotations

EXACT_LIMIT = 16


def plan(balances: dict[int, int]) -> list[tuple[int, int, int]]:
    people = sorted(balances.items())
    groups = _most_groups(people) if len(people) <= EXACT_LIMIT else _opposites_then_rest(people)
    payments = []
    for group in groups:
        payments.extend(_settle(group))
    return payments


def _most_groups(people: list[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    size = 1 << len(people)
    total = [0] * size
    best = [0] * size      # most zero-sum groups that can be closed within this set of people
    without = [0] * size   # which person to take out to get back to the best smaller set
    for chosen in range(1, size):
        lowest = chosen & -chosen
        total[chosen] = total[chosen ^ lowest] + people[lowest.bit_length() - 1][1]
        best[chosen] = -1
        rest = chosen
        while rest:
            one = rest & -rest
            rest ^= one
            if best[chosen ^ one] > best[chosen]:
                best[chosen], without[chosen] = best[chosen ^ one], one
        best[chosen] += total[chosen] == 0
    groups: list[list[tuple[int, int]]] = []
    chosen = size - 1
    while chosen:
        if total[chosen] == 0:
            groups.append([])
        one = without[chosen]
        groups[-1].append(people[one.bit_length() - 1])
        chosen ^= one
    return groups


def _opposites_then_rest(people: list[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    unmatched: dict[int, list[tuple[int, int]]] = {}
    groups = []
    for person in people:
        partners = unmatched.get(-person[1])
        if partners:
            groups.append([partners.pop(), person])
        else:
            unmatched.setdefault(person[1], []).append(person)
    rest = [person for waiting in unmatched.values() for person in waiting]
    return groups + [rest]


def _settle(group: list[tuple[int, int]]) -> list[tuple[int, int, int]]:
    """Largest debtor pays largest creditor until the group is square."""
    owing = sorted([[-balance, member] for member, balance in group if balance < 0], reverse=True)
    owed = sorted([[balance, member] for member, balance in group if balance > 0], reverse=True)
    payments = []
    while owing and owed:
        amount = min(owing[0][0], owed[0][0])
        payments.append((owing[0][1], owed[0][1], amount))
        for side in (owing, owed):
            side[0][0] -= amount
            if not side[0][0]:
                side.pop(0)
            else:
                side.sort(reverse=True)
    return payments
