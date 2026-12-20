# TS2: does one big ticket lose decisions that three smaller ones keep?

Spec: `queue/tests/080-TS2.md` (arms and measures: `queue/tests/050-TS1.md`). Harness: `harness/ch2/ticket_size.py`.

## Predictions (copied unchanged from the spec, committed before the first run)

Made 2026-12-17, before any run. They are informed by TS1 and MB2.

1. The three single-domain gates pass. The `all3` gate passes within its one retry.
2. Every floor matches under 40% of its new-domain decisions.
3. Each single's ceiling matches at least 85%; the `all3` ceiling at least 75%.
4. `all3` planned mean is at least 5 of 40 below the three singles' planned means summed.
5. No `all3` build stops at its session or cost limit.
6. Total spend is under $55.

## Departures and set-up, recorded before the first paid call

- The spec says to work on `main`, but the fixed checks it names (`hidden/ch2/domains/CHANGES-2026-12-17.md`
  and the post-hoc `all3` answerer tests) were only on branch `ticket-size`. Those files were copied to `main`
  unchanged from `origin/ticket-size` (a7996e9): `hidden/ch2/domains/`, `agent-facing/ch2/domains/`,
  `harness/ch2/answerer.py`, `ticket_size.py`, `stub_models.py` and `tests/test_harness.py`. `main` had not
  changed any of them since the branches split. The branch was not merged.
- Runner changes to `ticket_size.py`: `--retry-gates` (a failed gate is run once more; the first result is
  kept beside the second), `--min-cabins-ceiling 0.7` (the spec's stop rule), and one work folder per
  condition under `BENCH_WORK`. Without the last, run names clash with TS1's work folders.
- Run folders go to `runs/ticket-size-TS2/ch2-<condition>/` (`BENCH_RUNS_DIR`), not `runs/ch2-<condition>/`,
  so their numbers do not clash with the ones on `ticket-size`.
- Free checks before the first paid call: `test_harness.py` 7 of 7, `ticket_size.py --smoke`, and the
  variants: cabins 41 of 41, meals 36 of 36, budget 30 of 30, all3 14 of 14.
