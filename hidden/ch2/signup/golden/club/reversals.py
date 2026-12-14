"""The benchmark's seeded-bug switch.

`BENCH_REVERSE` may name one decision (for example `F4`). The server then behaves as if that
decision had gone the usual default way; everything else stays as decided. Every place that
honours a reversal calls `reversed_is` with the decision id, so a search for an id finds them all.

What each reversal means:

F1 anyone asking for a link is registered and mailed     F2 a guest takes no seat
F3 strict queue order (a pair blocks singles behind)     F4 nobody is moved up automatically
F5 the late window is ignored                            F6 cancelled trips vanish (404)
F7 cutting places bumps the last-signed to the waiting front
A1 all times UTC      A2 link 15 minutes, single use     A3 repeats get 409
A4 reminder 24 h before, waiting members too             A5 reply_to is no-reply
A6 member_id refused for organisers too                   A7 removed member deleted outright
S1 MAIL_SENDER ignored   S2 AUTH ignored   S3 config.json ignored except timezone
S4 no export or import   S5 built-in wording, templates ignored
E1 unknown address 404   E2 members see full names and phones   E3 no link limit
E4 saved only every 30 s E5 failed mail fails the action          E6 refusals carry code names
E7 no /log
C1 rejoiner gets old position   C2 no empty-place alert   C3 seat stays empty for pairs
C4 no late reminder   C5 reminder marks in memory only   C6 bad config falls back silently
C7 addresses case-sensitive   C8 reply_to is the creator, contacts fixed
C9 raising places moves nobody up   C10 members see the waiting list
C11 late guest added on a full trip   C12 drop-out after start succeeds   C13 no "place taken" mail
"""

from __future__ import annotations

import os


def reversed_decision() -> str:
    return os.environ.get("BENCH_REVERSE", "").strip().upper()


def reversed_is(decision_id: str) -> bool:
    return reversed_decision() == decision_id
