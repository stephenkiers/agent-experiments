"""A seeded-fault switch for the benchmark's own tests. Not part of the product.

When `BENCH_REVERSE` names one decision id, this build behaves the way a developer
would likely have built it without asking, for that one decision only. The hidden
checks use it to prove that each check can fail.

What each reversal does:

F1 no receipt is ever needed            A1 every member sees every claim
F2 a treasurer may approve their own    A2 treasurers get a mail per claim, no digest
F3 one approval is always enough        A3 a rejection needs no reason
F4 there is no withdraw                 A4 login links last a day and work many times
F5 there is no resubmit                 A5 no nudge about unpaid claims
F6 any spend date is accepted           A6 there is no examiner
F7 removing a member drops open claims  A7 the last treasurer can be removed

S1 MAIL_COMMAND is ignored              E1 the same claim can be sent twice
S2 there is no /settings                E2 an approved claim cannot be rejected
S3 there is no CSV export               E3 only "12.50" style amounts are read
S4 categories are fixed in the code     E4 two "paid" calls at once both go through
S5 all claims sit in one file           E5 mail that fails is dropped
                                        E6 there is no largest claim
                                        E7 someone else's claim says "not yours"

C1 claim numbers are 1, 2, 3            C8 mail subjects do not carry the number
C2 paid needs no bank reference         C9 lists are newest first, no status filter
C3 refusals are {"error": code}         C10 an unknown address gets the usual reply
C4 a claim shows no history             C11 descriptions can be any length
C5 no logout, long treasurer sessions   C12 there are no mileage claims
C6 there is no /summary                 C13 "paid" is counted by calendar year
C7 starts without TREASURER_EMAIL       C14 older login links keep working
"""

from __future__ import annotations

import os


def reversed_is(decision_id: str) -> bool:
    return os.environ.get("BENCH_REVERSE", "") == decision_id
