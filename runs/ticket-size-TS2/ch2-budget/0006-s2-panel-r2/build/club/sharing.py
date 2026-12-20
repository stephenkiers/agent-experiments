"""The two parts clubs argue about, each of which can be swapped.

*Dividing one cost.* `split(cost, people)` is given the cost (`description`, `amount_pence`,
`paid_by`) and the people sharing it, in sign-up order, each `{"member_id", "name", "email",
"heads"}` (a member with a guest has 2 heads). It returns `{member_id: pence}`, adding up to the
cost exactly. Set `COST_SPLITTER` to the name of a module with a `split` function to replace it.

*Who pays whom.* `plan(balances, people)` is given `{member_id: pence}` (above zero: is owed
money; below: owes it; together zero) and `{member_id: {"name", "email", "organiser"}}` for those
members and every organiser. It returns `[{"from", "to", "amount_pence"}, ...]` which clears every
balance. Set `SETTLEMENT_PLANNER` to the name of a module with a `plan` function to replace it.
"""

from __future__ import annotations

import importlib
from typing import Callable

from .settings import StartupProblem

# Up to this many balances the fewest payments are found exactly; the work doubles with each more.
EXACT_UP_TO = 16
# The most sums tried when looking for debtors who add up to one payment, so a reply stays quick.
MOST_SUMS = 50_000


def split_equally(cost: dict, people: list[dict]) -> dict[int, int]:
    """An equal share per head; the odd pennies go one each to the first heads in sign-up order."""
    heads = [person["member_id"] for person in people for _ in range(person["heads"])]
    share, odd = divmod(cost["amount_pence"], len(heads))
    shares = {person["member_id"]: 0 for person in people}
    for position, member_id in enumerate(heads):
        shares[member_id] += share + (1 if position < odd else 0)
    return shares


def fewest_payments(balances: dict[int, int], people: dict[int, dict]) -> list[dict]:
    """Pay those owed directly, in as few payments as can be.

    A group of n people whose balances add to zero needs n - 1 payments, so the more such groups
    the balances can be cut into, the fewer payments there are.
    """
    owing = sorted((member_id, pence) for member_id, pence in balances.items() if pence)
    groups = _most_groups(owing) if len(owing) <= EXACT_UP_TO else _peel_groups(owing)
    return [payment for group in groups for payment in _pay_off(group)]


def _most_groups(owing: list[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    """Cut the balances into as many zero-sum groups as possible, trying every subset."""
    size = 1 << len(owing)
    total, best, dropped = [0] * size, [0] * size, [0] * size
    for mask in range(1, size):
        low = mask & -mask
        total[mask] = total[mask ^ low] + owing[low.bit_length() - 1][1]
        rest = mask
        while rest:
            bit = rest & -rest
            rest ^= bit
            if best[mask ^ bit] >= best[mask] or not dropped[mask]:
                best[mask], dropped[mask] = best[mask ^ bit], bit
        if total[mask] == 0:
            best[mask] += 1
    groups: list[list[tuple[int, int]]] = []
    mask = size - 1
    while mask:
        if total[mask] == 0:
            groups.append([])
        groups[-1].append(owing[dropped[mask].bit_length() - 1])
        mask ^= dropped[mask]
    return groups


def _peel_groups(owing: list[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    """For a big party: give each person owed money a set of debtors adding to exactly that, if any."""
    debtors = [item for item in owing if item[1] < 0]
    creditors = sorted((item for item in owing if item[1] > 0), key=lambda item: (item[1], item[0]))
    groups, unmatched = [], []
    for creditor in creditors:
        found = _adding_to(debtors, creditor[1])
        if found is None:
            unmatched.append(creditor)
        else:
            groups.append([creditor, *found])
            debtors = [item for item in debtors if item not in found]
    return groups + ([unmatched + debtors] if unmatched or debtors else [])


def _adding_to(debtors: list[tuple[int, int]], wanted: int) -> list[tuple[int, int]] | None:
    reached: dict[int, list] = {0: []}
    for debtor in debtors:
        for amount, chosen in list(reached.items()):
            further = amount - debtor[1]
            if further <= wanted and further not in reached:
                reached[further] = chosen + [debtor]
        if wanted in reached:
            return reached[wanted]
        if len(reached) > MOST_SUMS:
            break
    return None


def _pay_off(group: list[tuple[int, int]]) -> list[dict]:
    """Largest debtor pays largest creditor, until the group is square."""
    owes = sorted(([-pence, member_id] for member_id, pence in group if pence < 0), reverse=True)
    owed = sorted(([pence, member_id] for member_id, pence in group if pence > 0), reverse=True)
    payments = []
    while owes and owed:
        amount = min(owes[0][0], owed[0][0])
        payments.append({"from": owes[0][1], "to": owed[0][1], "amount_pence": amount})
        for side in (owes, owed):
            side[0][0] -= amount
            if not side[0][0]:
                side.pop(0)
    return payments


def choose_splitter(module_name: str | None) -> Callable:
    return _load(module_name, "split", "cost splitter") if module_name else split_equally


def choose_planner(module_name: str | None) -> Callable:
    return _load(module_name, "plan", "settlement planner") if module_name else fewest_payments


def _load(module_name: str, function: str, what: str) -> Callable:
    try:
        module = importlib.import_module(module_name)
    except Exception:
        raise StartupProblem(f"The {what} module {module_name} could not be loaded.")
    found = getattr(module, function, None)
    if not callable(found):
        raise StartupProblem(f"The {what} module {module_name} has no {function} function.")
    return found
