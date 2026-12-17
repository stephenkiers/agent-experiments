# MB1: are more flaws hiding in the meals and budget checks?

Spec: `queue/tests/055-MB1.md`. Harness: `harness/ch2/ticket_size.py` on the `ticket-size` branch.

**Status: stopped before any model call. The question was not answered.** One free check failed as the
spec words it, and the spec says a failed free check stops the test. $0 of the $10 cap. Run on 2026-12-17.

## Predictions (copied unchanged from the spec)

Made 2026-12-17, before any `meals` or `budget` floor, ceiling, planned build or gate.

1. The `meals` and `budget` answerer gates both pass on their first run.
2. The post-hoc `all3` gate passes all three passes (0 failed of 99, three times).
3. Each floor matches under 40% of its domain's decisions.
4. Each ceiling matches at least 85%.
5. Each planned build closes at least 0.6 of its floor-to-ceiling gap.
6. At least one failed check in the `meals` or `budget` ceiling or planned builds is a `check flaw`.
7. No build breaks any of the 46 base checks.
8. Total spend is between $7.50 and $10, and nothing is dropped.

None of the eight was tested. They are still untested predictions for a rerun.

## Free checks

| Check | Result |
|---|---|
| `python3 harness/test_envrecord.py` | passed, 6 of 6 tests |
| `python3 harness/ch2/tests/test_harness.py` | passed, 6 of 6 tests |
| `python3 harness/ch2/ticket_size.py --smoke` | ran to the end on fake models |
| `meals` reference laid over `agent-facing/ch2/base` | **failed, 0 of 15**: the server does not start |
| `budget` reference laid over `agent-facing/ch2/base` | **failed, 0 of 15**: the server does not start |

## Why it failed

The files in each domain's `reference/` are full copies made over the sign-up golden build. Some import
`club/reversals.py`. The base is the golden build with that file and its hooks stripped out
(`harness/ch2/tools/make_base.py`), so the copied files cannot be imported.

Two further checks, both free and on scratch copies. They were chosen after seeing the failure, and they
were not used to pass the stop rule.

| Scratch tree | `meals` | `budget` |
|---|---|---|
| golden build plus the reference (how `variants/run_variants.py` builds it) | 15 of 15 | 15 of 15 |
| golden plus reference, then stripped with `make_base.py`'s functions | 15 of 15 | 15 of 15 |

The stripped tree differs from the base only in files the domain adds or changes. So nothing here
suggests a fault in the `meals` or `budget` checks or references. No build was made, so nothing is known
about the flaws this test was looking for.

## What a rerun needs

A spec is not edited once its test has started, so this is a new queue entry. It should say which tree
the free check uses: the golden build plus the reference, or that tree stripped as above. Everything else
can stay.

## Harness

`ticket_size.py` now takes `--est` to override the step estimates (on `ticket-size`). With
`--est gate=0.7,floor=0.8,ceiling=1.0,stage1=1.0,build=1.2` the `--dry-run` plan for `meals,budget` with
one planned build each is 8 units, $9.40 of $10.

## Departures and limits

- The `all3` gate, both domain gates and all builds were not run. There are no run folders.
- No failed-check table: there were no builds to read.
- Seen while reading the harness, not tested: each answerer call holds $4, so late in a $10 run the
  `budget` planned build would likely be refused even if real spend stayed near the estimate. A rerun
  should expect that or change the cap.
