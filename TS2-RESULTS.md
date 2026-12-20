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
- Runner's mistake: the first free `--smoke` run had `BENCH_LEDGER` already set, so its fake costs
  ($1.98, stub calls, no model) went into the real ledger under `TS2`. The rows were left in. The cap
  is therefore $1.98 tighter than set, and real spend is the ledger total less $1.98.

## Status: stopped

**No answer on ticket size.** The `all3` answerer gate failed twice, so the big ticket was never built.
The three single tickets ran as the stop rule says.

## Results (singles only)

New-domain decisions matched. One floor, one ceiling and three planned builds per domain.
Numbers from `runs/ticket-size-TS2/results.json` and `units.jsonl`.

| Domain | Floor | Ceiling | Planned builds | Planned mean | Share of gap closed | Cost | Wall |
|---|---|---|---|---|---|---|---|
| `cabins` (of 14) | 3 | 14 | 8, 11, 13 | 10.7 | 0.70 | $6.73 | 49 min |
| `meals` (of 13) | 1 | 13 | 6, 7, 7 | 6.7 | 0.47 | $6.33 | 42 min |
| `budget` (of 13) | 2 | 13 | 10, 8, 8 | 8.7 | 0.61 | $5.57 | 36 min |
| Sum (of 40) | 6 | 40 | | 26.0 | 0.59 | $18.63 | |
| `all3` | not run | not run | not run | | | $2.88 (two gates) | 12 min |

Cost and wall are per domain and include its gate. The sum's share is worked from the summed counts.

| Planned builds, mean of 3 | Questions | Words in the client's answers | Words to read | Surfaced, then matched (per build) |
|---|---|---|---|---|
| `cabins` | 54.7 | 1129 | 1630 | 12/8, 11/11, 11/13 |
| `meals` | 51.7 | 1045 | 1476 | 9/6, 10/7, 9/7 |
| `budget` | 45.0 | 785 | 1334 | 10/10, 10/8, 10/8 |

Word and question counts are from each `runs/ticket-size-TS2/ch2-*/*-s1-*/summary.json`.

- No base check failed (of 46) in any build. No build hit its session or cost limit, none aborted, and no
  check flipped between the three scoring runs.
- `M4` in the second and third `meals` planned builds: the server refused to start with the check's
  settings file. The scorer labels this infrastructure; it is counted as not matched.
- Misses in all three planned builds: `cabins` K11; `meals` M2, M8, M12, M13; `budget` B4, B10, B13.
  These were not read one by one, so this does not say how many are check flaws.

## The `all3` gate

99 test questions, three passes each attempt (`runs/ticket-size-TS2/gates/all3.json`, `all3.retry.json`).

| Attempt | Pass 1 | Pass 2 | Pass 3 | Cost |
|---|---|---|---|---|
| First | 0 failed | 0 failed | 2 failed | $1.51 |
| Retry | 1 failed | 1 failed | 0 failed | $1.37 |

- "Which settings should be in the config file?" gave two decisions (K4 and M10) where at most one is
  allowed. It failed in both attempts.
- First attempt: a question about pack sizes did not give M6.
- Retry: a question about a late drop-out's bed and the shopping quantities gave M8, which is not allowed.

The three single-domain gates passed first time.

## Predictions, checked

1. **Wrong.** The three single gates passed, but `all3` failed both attempts.
2. **Held.** Floors matched 3 of 14 (21%), 1 of 13 (8%) and 2 of 13 (15%).
3. **Held for the singles** (14/14, 13/13, 13/13). The `all3` half was not tested.
4. **Not tested.**
5. **Not tested.**
6. **Held**, at $21.51, but only because `all3` was never built.

## Departures recorded during the run

- The departures above, including the $1.98 of stub rows. Ledger total under `TS2`: $23.49. Real spend:
  $21.51 of the $80 cap.
- `results.json` and `summary.md` show only the retry's $1.37 as the `all3` cost. Both gates cost $2.88.
- Because the `all3` failure stays in the run state, the `meals`, `budget` and summary commands also
  exited with code 3. Their units all finished.
- Other work on the machine pushed load to 6.8 (16 cores) around the first `meals` planned build.
- The run took about two hours, not 6 to 10.

## Limits

- Nothing here compares one big ticket with three small ones.
- Three planned builds per domain. Spread within a domain is large (`cabins` 8 to 13).
- Nothing is pooled with TS1: checks and contracts changed after TS1's results were seen.
- One question budget whatever the ticket size, a clean base service, and the singles are never merged,
  so integration cost is not measured.
