"""Who pays whom. Another module with the same `plan` can be named in `SETTLEMENT_PLANNER`.

The fewest payments come from cutting the people into as many groups as possible whose balances
cancel out on their own: a group of n people needs at most n - 1 payments.
"""

from __future__ import annotations

from collections import Counter

# The exact search grows quickly with the number of different balances. This many steps takes a
# few seconds at most (about twenty people who all differ); beyond it the plan is still correct
# but may use a few more payments than necessary.
SEARCH_LIMIT = 1 << 20


def plan(balances: list[dict]) -> list[dict]:
    """`balances` are `{"member_id", "balance_pence"}`, positive meaning owed money, summing to zero.

    Returns `{"from", "to", "amount_pence"}` payments.
    """
    people = sorted((entry["member_id"], entry["balance_pence"]) for entry in balances if entry["balance_pence"])
    groups, rest = _opposite_pairs(people)
    groups += _cancelling_groups(rest)
    return [payment for group in groups for payment in _settle(group)]


def _opposite_pairs(people: list[tuple[int, int]]) -> tuple[list, list]:
    """Two people who cancel each other are always a group of their own in a best answer."""
    pairs, rest, unmatched = [], [], {}
    for person in people:
        partners = unmatched.get(-person[1])
        if partners:
            pairs.append([partners.pop(0), person])
        else:
            unmatched.setdefault(person[1], []).append(person)
    for waiting in unmatched.values():
        rest.extend(waiting)
    return pairs, sorted(rest)


def _cancelling_groups(people: list[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    """Cut people into the most groups that each sum to zero.

    People with the same balance are interchangeable, so the search runs over how many of each
    balance are taken, not over which people.
    """
    if not people:
        return []
    owed = sum(1 for _, balance in people if balance > 0)
    if min(owed, len(people) - owed) <= 1:
        return [people]  # every group needs someone on each side
    counts = Counter(balance for _, balance in people)
    values = list(counts)
    strides, states = [], 1
    for value in values:
        strides.append(states)
        states *= counts[value] + 1
        if states > SEARCH_LIMIT:
            return [people]

    # best[s]: the most zero-sum points on a way of adding people one at a time up to selection s
    total, best = [0] * states, [0] * states
    taken = [0] * len(values)
    for state in range(1, states):
        position = 0
        while taken[position] == counts[values[position]]:
            taken[position] = 0
            position += 1
        taken[position] += 1
        total[state] = total[state - strides[position]] + values[position]
        best[state] = max(best[state - strides[k]] for k, n in enumerate(taken) if n) + (total[state] == 0)

    # walk back from everyone; each time the sum is zero a group is complete
    by_balance: dict[int, list] = {}
    for person in people:
        by_balance.setdefault(person[1], []).append(person)
    groups: list[list[tuple[int, int]]] = []
    taken = [counts[value] for value in values]
    state = states - 1
    while state:
        if total[state] == 0:
            groups.append([])
        wanted = best[state] - (total[state] == 0)
        k = next(k for k, n in enumerate(taken) if n and best[state - strides[k]] == wanted)
        groups[-1].append(by_balance[values[k]].pop())
        taken[k] -= 1
        state -= strides[k]
    return groups


def _settle(group: list[tuple[int, int]]) -> list[dict]:
    """Largest debtor pays largest creditor, until the group is square."""
    owing = sorted(([-balance, member] for member, balance in group if balance < 0), key=lambda x: (-x[0], x[1]))
    owed = sorted(([balance, member] for member, balance in group if balance > 0), key=lambda x: (-x[0], x[1]))
    payments = []
    while owing and owed:
        amount = min(owing[0][0], owed[0][0])
        payments.append({"from": owing[0][1], "to": owed[0][1], "amount_pence": amount})
        for side in (owing, owed):
            side[0][0] -= amount
            if not side[0][0]:
                side.pop(0)
    return payments
