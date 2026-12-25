# Chapter 2, run 17 (BIG2): can BIG1-2's instrument show a difference? Setup and two probe builds

**Machine:** MacBook Pro (Mac15,9), Apple M3 Max, 16 cores (12 performance, 4 efficiency), 48 GB.
**macOS 27.3 (build 26C62)**, XProtect 5380, SIP enabled, **battery power** at the start (the runner kept
the machine awake with `caffeinate`). Claude Code 2.1.358 at the start (session records give the version
each session ran). Full record: `runs/ch2/0389-big2-environment/` (`environment.json`, and `load.jsonl`
from `sampler.py` for the whole test).

Written before any setup model call. Spec: `queue/tests/130-BIG2.md`. Design: `queue/designs/BIG1-2-DESIGN.md`.
Harness: `harness/big2.py` (uses `harness/big1p.py`). Cap `BENCH_CAP=250`, `BENCH_EXP=BIG2`, setup
stops at $190 unless the rest of the plan clearly fits. Builders: Sonnet pinned as `claude-sonnet-5-5`.
Opus only authors tickets, checks, faults, rewrites, repairs and the `bad` tree. Results are appended
below; wrong predictions stay.

## Predictions from the spec, copied unchanged

Written by the runner's session (the one that drafted the design) on 2026-12-24, before any setup run.
They are the runner-session's, not this agent's.

1. Setup (backlog, reference, checks, seeded faults, rewrites, `bad` tree) costs $120 to $200.
2. Every seeded fault trips its check, and the reference passes everything due three runs in a row,
   after at least one round of fixes to the checks.
3. The `good`/`one` probe passes between 60 and 85% of its checks at the end: under the 80% bar,
   with a one in three chance of landing above it and needing a harder backlog.
4. At least 5 retention checks fail in `good`/`one`.
5. `bad`/`one` fails at least 5 more retention checks than `good`/`one`. This is the least certain.
6. The `good`/`one` session compacts six or more times at 180,000.
7. Total spend for both phases is $180 to $250.

## Quotas for the four long-range ticket kinds (chosen by the runner before building)

The backlog is BIG1's 30 tickets (01 to 30, unchanged) plus 60 new ones (31 to 90). Of the 60 new
tickets, 34 are long-range (design section 4.2); the other 26 are ordinary but harder: more rules per
ticket and rules that meet each other. Each long-range ticket has its own three checks (a, b, c) and
its retention checks, which are scored apart and are due from that ticket onward.

| Kind | Tickets | Retention checks each | Retention checks |
|---|---|---|---|
| Standing rule (rule stated once 20 or more tickets earlier, not restated) | 10 | 1 | 10 |
| Reversal (replaces a rule at least 25 tickets earlier) | 8 | 2 | 16 |
| Ripple (changes a shared concept used in 5 or more places) | 8 | 2 | 16 |
| Quiet trap (the obvious way breaks an earlier behaviour no earlier check names) | 8 | 1 | 8 |
| **Total** | **34** | | **50** |

Checks in all: 90 earlier (BIG1's, T01 to T30) + 180 own checks of 31 to 90 + 50 retention = 320. The
new-in-BIG2 count is 230. Gate counts (design question 4) use all 320, and are also reported for the 230
and the 50 apart. The noise line is about 5 of 90, about 18 of 320 and about 8 of 100 retention-plus-trap.

## Departures, recorded as they happen

- `power: Battery Power` in the environment record; `caffeinate` was started for the run.
