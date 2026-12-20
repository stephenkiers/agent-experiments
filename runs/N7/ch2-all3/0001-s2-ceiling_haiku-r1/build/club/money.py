"""Money: reading an amount as a person types it, dividing a cost, and working out who pays whom.

`split_evenly` and `plan_payments` are the defaults. The server can use other ones through the
`COST_SPLITTER` and `SETTLEMENT_PLANNER` settings (see `startup.py`).
"""

from __future__ import annotations

import re

from .refusals import bad_request

# An optional currency sign, pounds, then an optional point or comma and one or two digits of pence.
_AMOUNT = re.compile(r"[£€$]?\s*(\d+)(?:[.,](\d{1,2}))?")
AMOUNT_HELP = "Please write the amount as a number such as 12.50, with or without the currency sign."


def parse_amount(value: object) -> int:
    """An amount in whole pence. Raises a refusal for anything a person would not type as money."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise bad_request(AMOUNT_HELP, "amount_bad")
    match = _AMOUNT.fullmatch(str(value).strip())
    if match is None:
        raise bad_request(AMOUNT_HELP, "amount_bad")
    pounds, pence = match.group(1), match.group(2) or ""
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
    """Who pays whom, from balances (positive: is owed money). Pays exact matches first, then the
    largest debts to the largest credits, so it rarely needs more payments than people with a balance.
    """
    owed = sorted(([b["member_id"], b["balance_pence"]] for b in balances if b["balance_pence"] > 0),
                  key=lambda item: (-item[1], item[0]))
    owing = sorted(([b["member_id"], -b["balance_pence"]] for b in balances if b["balance_pence"] < 0),
                   key=lambda item: (-item[1], item[0]))
    payments: list[dict] = []

    def pay(debtor: list, creditor: list, amount: int) -> None:
        payments.append({"from": debtor[0], "to": creditor[0], "amount_pence": amount})
        debtor[1] -= amount
        creditor[1] -= amount

    for debtor in list(owing):
        for creditor in owed:
            if creditor[1] > 0 and debtor[1] > 0 and creditor[1] == debtor[1]:
                pay(debtor, creditor, debtor[1])
    owing = [item for item in owing if item[1] > 0]
    owed = [item for item in owed if item[1] > 0]
    index = 0
    for debtor in owing:
        while debtor[1] > 0 and index < len(owed):
            creditor = owed[index]
            pay(debtor, creditor, min(debtor[1], creditor[1]))
            if creditor[1] == 0:
                index += 1
    return payments
