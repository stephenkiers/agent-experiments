# BIG1P: is BIG1's instrument able to show anything?

Spec: `queue/tests/070-BIG1P.md`. Design: `queue/designs/BIG1-DESIGN.md`. Harness:
`harness/big1p.py`. Cap $90 (`BENCH_EXP=BIG1P`, `BENCH_LEDGER=private/ch2-spend.jsonl`). Opus
authors tickets, checks and the bad tree; Sonnet builds the reference and the trial.

This file was committed with the predictions before the first counted run. Results are appended below.

## Predictions

Copied unchanged from the spec. Made 2026-12-17, before any call.

1. Setup costs between $50 and $90.
2. The trial build passes at least 85% of the new checks.
3. At least 3 of its failures are check faults, not build faults.
4. The `bad` tree needs a second degrading pass to reach the judge gap.
5. BIG1's six cells price at under $85.

The runner adds no predictions about `BIG1P` itself. Its predictions for `BIG1`'s 1,000,000 cells are
in the design, marked as the runner's, as pass line 1 asks.

## Departures, recorded as they happen

