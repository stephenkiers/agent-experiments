"""Who pays whom. The club can swap this: set `SETTLEMENT_PLANNER` to a module with `plan`.

`plan(balances)` gets `{member_id: pence}`, what each paid minus what they owe (adding up to zero),
and returns payments `{"from": id, "to": id, "amount_pence": n}` that bring every balance to zero.

This one pays directly between members in as few payments as possible: n people who are not square
need n - 1 payments, one fewer for every further group among them that cancels out by itself. Above
`EXACT_UP_TO` people the search for groups is too slow, so only matching pairs are looked for.
"""

from __future__ import annotations

EXACT_UP_TO = 16


def plan(balances: dict[int, int]) -> list[dict]:
    people = sorted((member_id, amount) for member_id, amount in balances.items() if amount)
    groups = _most_groups(people) if len(people) <= EXACT_UP_TO else _pairs_then_rest(people)
    return [payment for group in groups for payment in _settle_group(group)]


def _settle_group(group: list[tuple[int, int]]) -> list[dict]:
    """The biggest debtor pays the biggest creditor until everyone in the group is square."""
    left = dict(group)
    payments = []
    while any(left.values()):
        debtor = min(left, key=lambda m: (left[m], m))
        creditor = max(left, key=lambda m: (left[m], -m))
        amount = min(-left[debtor], left[creditor])
        payments.append({"from": debtor, "to": creditor, "amount_pence": amount})
        left[debtor] += amount
        left[creditor] -= amount
    return payments


def _most_groups(people: list[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    """Split people into as many groups as possible that each add up to zero."""
    size = 1 << len(people)
    totals = [0] * size
    best = [0] * size  # most zero-sum groups that can be closed while adding these people one by one
    for mask in range(1, size):
        low = mask & -mask
        totals[mask] = totals[mask ^ low] + people[low.bit_length() - 1][1]
        best[mask] = max(best[mask ^ (1 << i)] for i in range(len(people)) if mask >> i & 1)
        best[mask] += totals[mask] == 0
    groups: list[list[tuple[int, int]]] = []
    mask = size - 1
    while mask:
        if totals[mask] == 0:
            groups.append([])
        wanted = best[mask] - (totals[mask] == 0)
        i = next(i for i in range(len(people)) if mask >> i & 1 and best[mask ^ (1 << i)] == wanted)
        groups[-1].append(people[i])
        mask ^= 1 << i
    return groups


def _pairs_then_rest(people: list[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    left = dict(people)
    groups = []
    for member_id, amount in people:
        if member_id not in left:
            continue
        match = next((other for other, value in left.items() if value == -amount), None)
        if match is not None:
            groups.append([(member_id, left.pop(member_id)), (match, left.pop(match))])
    return groups + [list(left.items())]
