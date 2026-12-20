"""Who pays whom, in as few payments as possible. `SETTLEMENT_PLANNER` names a replacement module.

A group of people whose balances add up to nothing can be squared with one payment fewer than
there are people in it. So the fewest payments come from cutting everyone into as many such groups
as possible. Finding that takes time that doubles with each person, so for very large trips the
cutting is skipped: the result is still correct, with at most one payment fewer than people.
"""

from __future__ import annotations

EXACT_LIMIT = 16


def plan(balances: list[dict]) -> list[dict]:
    """`balances` is a list of {member_id, balance_pence} adding up to zero; a member who is owed
    money has a positive balance. Returns a list of {from, to, amount_pence}."""
    owing = [(b["member_id"], b["balance_pence"]) for b in balances if b["balance_pence"]]
    payments = []
    for group in _zero_groups(owing):
        payments.extend(_square(group))
    return payments


def _zero_groups(people: list[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    """Cut into as many groups summing to zero as can be found."""
    groups, rest = _exact_pairs(people)
    if not rest or len(rest) > EXACT_LIMIT:
        return groups + ([rest] if rest else [])
    size = 1 << len(rest)
    totals = [0] * size
    best = [0] * size  # most zero groups that can be closed while adding people one at a time
    for mask in range(1, size):
        lowest = mask & -mask
        totals[mask] = totals[mask ^ lowest] + rest[lowest.bit_length() - 1][1]
        best[mask] = max(best[mask ^ (1 << i)] for i in range(len(rest)) if mask >> i & 1)
        best[mask] += totals[mask] == 0
    # Walk back from everyone; each time the people left add up to zero, a new group begins.
    mask, group = size - 1, []
    while mask:
        wanted = best[mask] - (totals[mask] == 0)
        i = next(i for i in range(len(rest)) if mask >> i & 1 and best[mask ^ (1 << i)] == wanted)
        group.append(rest[i])
        mask ^= 1 << i
        if totals[mask] == 0:
            groups.append(group)
            group = []
    return groups


def _exact_pairs(people: list[tuple[int, int]]):
    """Two people who cancel each other out always make a group of their own."""
    pairs, unmatched = [], {}
    for person in people:
        partners = unmatched.get(-person[1])
        if partners:
            pairs.append([partners.pop(0), person])
        else:
            unmatched.setdefault(person[1], []).append(person)
    waiting = {person for group in unmatched.values() for person in group}
    return pairs, [person for person in people if person in waiting]


def _square(group: list[tuple[int, int]]) -> list[dict]:
    """The largest debtor pays the largest creditor, until everyone in the group is square."""
    debtors = sorted(([-pence, member] for member, pence in group if pence < 0), key=lambda d: (-d[0], d[1]))
    creditors = sorted(([pence, member] for member, pence in group if pence > 0), key=lambda c: (-c[0], c[1]))
    payments = []
    while debtors and creditors:
        debtor, creditor = debtors[0], creditors[0]
        amount = min(debtor[0], creditor[0])
        payments.append({"from": debtor[1], "to": creditor[1], "amount_pence": amount})
        debtor[0] -= amount
        creditor[0] -= amount
        if not debtor[0]:
            debtors.pop(0)
        if not creditor[0]:
            creditors.pop(0)
    return payments
