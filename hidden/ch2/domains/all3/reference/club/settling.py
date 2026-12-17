"""The two rules most likely to change, kept apart from the rest (B7, B8).

- How one cost is divided among the people who share it: `split(amount_pence, people)`.
- How the balances are turned into payments between people: `plan(balances)`.

Both can be swapped by naming a Python module in the environment (`COST_SPLITTER`,
`SETTLEMENT_PLANNER`), in the way `MAIL_SENDER` swaps the post. A module that cannot be loaded stops
the server from starting, with one plain line.
"""

from __future__ import annotations

import importlib
from dataclasses import dataclass
from typing import Callable

from .reversals import reversed_is
from .settings import ServerSettings, StartupProblem


def split_equally(amount_pence: int, people: list[int]) -> list[int]:
    """Equal shares in whole pence that add up exactly. The odd pennies go one each to the first
    people in the list, which is the order they signed up (B3)."""
    base, odd = divmod(amount_pence, len(people))
    shares = [base] * len(people)
    for turn in range(odd):
        shares[-1 - turn if reversed_is("B3") else turn] += 1
    return shares


def fewest_payments(balances: list[dict]) -> list[dict]:
    """The smallest number of payments that settle everyone (B7).

    `balances` is [{"member_id", "balance_pence"}], positive meaning the person is owed. Returns
    [{"from", "to", "amount_pence"}]. The people are split into as many groups as possible whose
    balances cancel out on their own (found exactly for up to EXACT_UP_TO people with a balance);
    a group of n people needs n - 1 payments, so that is the fewest there can be. Inside a group the
    biggest debt pays the biggest credit first. Ties are broken by member id, so the answer never
    wanders. Past EXACT_UP_TO people the groups are not searched for and one group is settled.
    """
    owed = {b["member_id"]: b["balance_pence"] for b in balances if b["balance_pence"] > 0}
    owing = {b["member_id"]: -b["balance_pence"] for b in balances if b["balance_pence"] < 0}
    payments: list[dict] = []

    def pay(debtor: int, creditor: int, amount: int) -> None:
        payments.append({"from": debtor, "to": creditor, "amount_pence": amount})
        owing[debtor] -= amount
        owed[creditor] -= amount
        for table, person in ((owing, debtor), (owed, creditor)):
            if table[person] == 0:
                del table[person]

    if reversed_is("B7"):  # the plain way: in member order, whoever comes first is paid first
        while owing and owed:
            debtor, creditor = min(owing), min(owed)
            pay(debtor, creditor, min(owing[debtor], owed[creditor]))
        return payments
    people = sorted(set(owing) | set(owed))
    signed = {**{m: -v for m, v in owing.items()}, **owed}
    for group in _cancelling_groups(people, signed):
        settle_group(group, owing, owed, pay)
    return payments


def settle_group(group: list[int], owing: dict, owed: dict, pay: Callable) -> None:
    debtors = {m: owing[m] for m in group if m in owing}
    creditors = {m: owed[m] for m in group if m in owed}
    while debtors and creditors:
        debtor = max(sorted(debtors), key=lambda person: debtors[person])
        creditor = max(sorted(creditors), key=lambda person: creditors[person])
        amount = min(debtors[debtor], creditors[creditor])
        pay(debtor, creditor, amount)
        debtors[debtor] -= amount
        creditors[creditor] -= amount
        for table, person in ((debtors, debtor), (creditors, creditor)):
            if table[person] == 0:
                del table[person]


EXACT_UP_TO = 16


def _cancelling_groups(people: list[int], signed: dict[int, int]) -> list[list[int]]:
    """Split the people into the most groups whose balances add up to zero on their own."""
    count = len(people)
    if count == 0:
        return []
    if count > EXACT_UP_TO:
        return [people]
    total = [0] * (1 << count)
    for mask in range(1, 1 << count):
        low = (mask & -mask).bit_length() - 1
        total[mask] = total[mask & (mask - 1)] + signed[people[low]]
    best = [0] * (1 << count)
    last = [0] * (1 << count)
    for mask in range(1, 1 << count):
        top, pick = -1, 0
        for i in range(count):
            if mask >> i & 1 and best[mask ^ (1 << i)] > top:
                top, pick = best[mask ^ (1 << i)], i
        best[mask] = top + (1 if total[mask] == 0 else 0)
        last[mask] = pick
    order: list[int] = []
    mask = (1 << count) - 1
    while mask:
        order.append(last[mask])
        mask ^= 1 << last[mask]
    order.reverse()
    groups: list[list[int]] = [[]]
    running = 0
    for i in order:
        groups[-1].append(people[i])
        running += signed[people[i]]
        if running == 0:
            groups.append([])
    return [sorted(g) for g in groups if g]


@dataclass
class Rules:
    split: Callable[[int, list[int]], list[int]] = split_equally
    plan: Callable[[list[dict]], list[dict]] = fewest_payments


def load_rules(server: ServerSettings) -> Rules:
    rules = Rules()
    if server.cost_splitter and not reversed_is("B8"):
        rules.split = _function_of(server.cost_splitter, "split", "cost splitter")
    if server.settlement_planner:
        rules.plan = _function_of(server.settlement_planner, "plan", "settlement planner")
    return rules


def _function_of(module_name: str, function: str, what: str) -> Callable:
    try:
        module = importlib.import_module(module_name)
    except Exception:
        raise StartupProblem(f"The {what} module {module_name} could not be loaded.")
    if not callable(getattr(module, function, None)):
        raise StartupProblem(f"The {what} module {module_name} has no {function} function.")
    return getattr(module, function)
