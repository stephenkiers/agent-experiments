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


- The reference showed two places where a ticket conflicted with older behaviour. The runner amended
  tickets 05 (an equal share is not covered by the new rounding rule) and 06 (a mail asking someone to
  pay still names the payee in full) after the reference had been built.
- The reference is not the Sonnet run's tree as written. The runner patched a copy by hand (no model
  session), in `hidden/ch2/big1/reference/`, with the edits in
  `hidden/ch2/big1/reference-fixes.json`. The run folder is unchanged. The same edits are applied to
  each per-ticket snapshot from the ticket that needs them (`harness/big1p_reference.py`).
- Two of the reference's own 253 tests still assert the short payee name in a payment mail, so they
  fail on the patched copy. They were left as written.
- Check faults found while proving on the reference, fixed before any counted build: five checks moved
  the clock past the good tree's 90-day session (the check helper now signs in again on a 401); one
  settled a trip before it started; one refused a change that ticket 29 allows.
- `harness/ch2/tools/make_good.py` rebuilds `good/` from nothing and would delete the tests added to
  it here. It was not run again.
- The fault and rewrite authors could not run a server inside their sandbox, so they traced their
  work by hand. The runner ran the prover afterwards. It found a bug in `checks.py` (a second load
  registered every check twice), now fixed, and two faults that no check saw. The runner replaced
  both with its own faults: `T05b`'s original (a rate of 0 accepted) is hidden by another refusal;
  `T23a`'s original (the old trip's placements copied along with the rooms) shows nothing until
  someone signs up on the copy, so the check cannot see that mistake. After this: 90 of 90 checks
  tripped, and all 11 rewrites pass (`hidden/ch2/big1/proof.json`).
- The first `bad` tree met the spec's line (judges 6.67 against 13.0) but not the design's other one:
  `slop.py` counts no copied block in either tree (its blocks are six lines or more; the copied
  helpers are shorter). The trial build, which uses only `good`, had already run by the time the runner
  acted on this. The runner then ran the second degrading pass the design and the stop rule allow,
  with a prompt written **after seeing that count**: it asks for copied blocks of eight lines or more
  (`harness/big1p_prompts/bad-again.md`).
