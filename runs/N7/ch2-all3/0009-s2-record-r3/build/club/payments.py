"""Working out who pays whom (B7): given each person's balance, return the payments.

`plan(balances)` takes a list of `{"member_id", "balance_pence"}` (positive: they are owed money) and
returns a list of `{"from", "to", "amount_pence"}`.

It makes as few payments as it can: never more than the number of people with a balance, less the
number of groups among them whose balances cancel out on their own. Groups are found exactly for
small trips, and by a quicker sweep for large ones. A different planner can be named with
`SETTLEMENT_PLANNER`.
"""

from __future__ import annotations

EXACT_LIMIT = 12  # up to this many people with a balance, the best grouping is searched for exactly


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
    if not people:
        return []
    if len(people) <= EXACT_LIMIT:
        return _exact_groups(people)
    # large trips: first pair off balances that cancel exactly, then sort the rest by balance and cut
    # wherever the running total comes back to zero
    groups, rest = _pair_off(people)
    ordered = sorted(rest, key=lambda person: person[1])
    current, running = [], 0
    for person in ordered:
        current.append(person)
        running += person[1]
        if running == 0:
            groups.append(current)
            current = []
    if current:
        groups.append(current)  # only reached if the balances do not add to zero
    return groups


def _pair_off(people: list[tuple[int, int]]) -> tuple[list[list[tuple[int, int]]], list[tuple[int, int]]]:
    """Pairs of people whose balances are exact opposites (one payment each); and everyone else."""
    pairs: list[list[tuple[int, int]]] = []
    waiting: dict[int, list[tuple[int, int]]] = {}
    for person in people:
        partners = waiting.get(-person[1])
        if partners:
            pairs.append([partners.pop(0), person])
        else:
            waiting.setdefault(person[1], []).append(person)
    rest = sorted(person for persons in waiting.values() for person in persons)
    return pairs, rest


def _exact_groups(people: list[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    """Best partition into zero-sum groups, found by dynamic programming over sets of people."""
    count = len(people)
    full = (1 << count) - 1
    total = [0] * (full + 1)
    for mask in range(1, full + 1):
        low = mask & -mask
        total[mask] = total[mask ^ low] + people[low.bit_length() - 1][1]
    best: dict[int, int] = {0: 0}
    choice: dict[int, int] = {}
    for mask in range(1, full + 1):
        if total[mask] != 0:
            continue
        low = mask & -mask
        rest = mask ^ low
        best_count, best_part = -1, 0
        part = rest
        while True:
            group = part | low            # a zero-sum group that holds the lowest person of this set
            remainder = mask ^ group      # what is left, already worked out (smaller than mask)
            if total[group] == 0 and remainder in best:
                count_here = best[remainder] + 1
                if count_here > best_count:
                    best_count, best_part = count_here, group
            if part == 0:
                break
            part = (part - 1) & rest
        if best_count >= 0:
            best[mask] = best_count
            choice[mask] = best_part
    if full not in choice:
        return [people]  # the balances do not add to zero; deal with them as one group
    groups, mask = [], full
    while mask:
        group = choice[mask]
        groups.append([people[index] for index in range(count) if group >> index & 1])
        mask ^= group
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
