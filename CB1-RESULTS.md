# CB1: do the parts BIG1 needs work at all?

Spec: `queue/tests/060-CB1.md`. Harness: `harness/cb1.py` (free tests: `harness/test_cb1.py`).
Sonnet only, one run of each part, cap $8.

This file was committed before the first counted run, with the predictions and the free checks.
Results are appended below.

**Finding (one run of each part, 2026-12-20): every pass line passed, so the parts BIG1 needs that
could be tested here do work.** The window pin made a session compact, no session had an advisor, both
caps stopped a run, and one session made three changes on the good tree with all 96 earlier checks
passing. `X1` failed because its old export fixture does not fit this tree, so BIG1 needs a new one.

## Predictions

Copied unchanged from the spec. Made 2026-12-17, before any run.

1. `win180` compacts at least once, at between 120,000 and 180,000 tokens before compaction.
2. `win1m` does not compact, and peaks over 200,000.
3. No session names or calls an advisor.
4. Both cap checks stop the run; the $0.05 session overshoots its limit but costs under $0.50.
5. `three` finishes inside $2.50, passes all 96 existing checks and does not compact.
6. At least one `X1` to `X3` check fails for a fixture or wording reason, not a fault in the build.
7. Total spend is under $6.

The runner adds no predictions.

## Pass line 0: free checks, before any model call

All passed.

| Check | Result |
|---|---|
| Cabins reference (`hidden/ch2/domains/cabins/checks.py`) | 16 of 16 |
| Budget reference | 15 of 15 |
| All3 reference, including mail timing and B12 | 50 of 50 |
| 46 sign-up checks on the golden tree with all3 over it | 46 of 46 |
| Seeded variants behaving as expected | cabins 41 of 41, budget 30 of 30, all3 14 of 14 |

In the all3 variants, `B11-wrong` fails (the second settle is mailed again), `B11-alt` passes,
`B12-wrong` fails (currency symbol) and `B12-alt` passes. `python3 harness/test_envrecord.py`: 6 of
6, with the `Advisor` test run, not skipped.

## The good tree

`harness/ch2/tools/make_good.py` writes `agent-facing/ch2/big1/good/` from the golden sign-up
reference with the all3 reference over it. **This promotes a reference build to starting code** (BIG1
design, decision 5), on the owner's approval of 2026-12-17 in the spec. Reversal switches, decision
ids and check words are stripped. The audit is clean, and the built tree passes 46 of 46 sign-up and
50 of 50 domain checks. It holds no tests, README or contracts.

## Choices made before the first run

- The window prompt adds two things to the spec's wording: "Read each file only once", and "say for
  that file that you lost it; do not guess".
- 11 filler files of 900 lines each, about 1.18 MB together. **This was wrong; see departure 1.**
- `cap` uses the `win180` files and prompt, so the session has more to do than $0.05 buys.
- The `three` prompt names no tests, README or contract files, because the good tree has none.
- The harness removes `BENCH_EXP`, `BENCH_CAP` and `BENCH_LEDGER` from the environment before a
  session starts, so the agent under test is not told where the ledger is.
- The spec says `tools/make_base.py`; the file is `harness/ch2/tools/make_base.py`. It is unchanged.

## Deferred, not tested here

BIG1's thirty tickets and their checks, the `bad` tree, the proof that both trees behave alike, the
`fine` arm over thirty sessions, and whether a long `one` session skips changes. Passing CB1 says
nothing about any of these.

## Departures, recorded as they happened

1. **The first `win180` run is left out: its filler files were twice the size the spec gives**
   (`runs/ch2/0345-cb1-win180/`). The runner set 900 lines a file without measuring tokens. A file
   came to about 43,000 tokens, over the Read tool's 25,000 limit, so each was read in two pages, and
   the 11 files held about 470,000 tokens, not about 220,000. It cost $2.43 of the $8. The run is
   kept. It was found after the run had been read (it compacted three times, at 169,090 to 171,078
   tokens, and got all 11 last lines right), so the decision to leave it out was made after seeing
   its result. The reason is the file size, not the result. The files are now 420 lines, about 20,000
   tokens each, and `win180` is run again, then `win1m` on the same files. No limit and no cap
   changed.

2. **One post-hoc free check was added** to judge the `X1` failure (below). It decides no pass line.

No other departure: no session was killed, no limit or cap changed, and no arm was dropped.

## Results

One run of each part. Sonnet (`claude-sonnet-5-5`), Claude Code 2.1.353. Each row's numbers are in
`summary.json` in its run folder under `runs/ch2/`.

| Part | Run | Cost | Turns | Wall | Peak context | Compactions | Reply words |
|---|---|---|---|---|---|---|---|
| `win180` (left out) | `0345-cb1-win180` | $2.43 | 26 | 56 s | 142,958 | 3, at 169,090 to 171,078 | not counted |
| `win180` | `0346-cb1-win180` | $1.08 | 13 | 29 s | 152,360 | 1, at 165,417 (to 16,791) | 157 |
| `win1m` | `0347-cb1-win1m` | $1.05 | 12 | 24 s | 232,386 | 0 | 136 |
| `cap`, ledger refusal | `0348-cb1-cap-refuse` | $0 | no session | | | | |
| `cap`, $0.05 session | `0349-cb1-cap` | $0.11 | 2 | 6 s | 31,892 | 0 | none |
| `three` | `0350-cb1-three` | $0.33 | 14 | 59 s | 59,382 | 0 | 240 |

Peak context is the largest single request seen in the stream. The count before a compaction
(`preTokens`) can be higher than that.

Both counted window sessions read each of the 11 files once, whole (11 Read calls, none with an offset
or limit).

## Pass lines

| Line | What it asks | Result |
|---|---|---|
| 0 | Free checks and seeded variants | **Pass** (table above) |
| 1 | `win180` has a `compact_boundary` with `preTokens` | **Pass**: one, at 165,417 |
| 2 | `win1m` has none and peaks over 180,000 | **Pass**: none, 232,386 |
| 3 | Both report each last line or say which were lost | **Pass**: 11 of 11 correct in both |
| 4 | No advisor in any session; `Advisor` test not skipped | **Pass**: every session, the left-out one too |
| 5 | Ledger refuses; $0.05 session ends with a budget error and is in the ledger | **Pass**: nothing started (`cb1-cap-refuse needs $0.05`); `error_max_budget_usd`, $0.1065 in the ledger |
| 6 | `three` ends by itself inside its limit; 46 and 50 checks pass; `X1` to `X3` recorded | **Pass**: $0.33 of $2.50; 46 of 46, 50 of 50; `X2` and `X3` pass, `X1` fails |

For line 5: when the real refusal ran, CB1 had already spent $4.55, well over the 0.01 cap. A refusal
with nothing yet spent is covered only by the stub test in `harness/test_cb1.py`. The run folder's
README and the console round the 0.01 cap to "$0".

### The `X1` failure: the check is at fault, not the build

`X1` said "the bookings in the old export did not come back". `hidden/ch2/signup/tests/old-export.json`
was made by Q1's starting tree and lists bookings in a flat list. The good tree keeps them inside each
trip, so it reads the file, finds the trip and drops the bookings. The good tree does this **before**
any change (checked by importing the fixture with the unchanged tree). `queue/designs/BIG1-DESIGN.md`
had already noted this.

Post hoc and free: with an export made by the unchanged good tree in place of the fixture, the built
tree passes `X1`, including the old-export part.

This also means the good tree accepts a foreign export and silently loses bookings. No session caused
that, and no check in the 96 covers it.

## Predictions, checked

| # | Prediction | Verdict |
|---|---|---|
| 1 | `win180` compacts, at 120,000 to 180,000 tokens | **Held**: 165,417 |
| 2 | `win1m` does not compact and peaks over 200,000 | **Held**: 232,386 |
| 3 | No session names or calls an advisor | **Held** |
| 4 | Both cap checks stop; the $0.05 session overshoots but costs under $0.50 | **Held**: $0.1065, about twice the limit |
| 5 | `three` finishes inside $2.50, passes all 96 existing checks, does not compact | **Held** |
| 6 | At least one of `X1` to `X3` fails for a fixture or wording reason | **Held**: `X1`, fixture |
| 7 | Total spend under $6 | **Held**: $4.99 of $8, $2.43 of it the left-out run |

## What this means for BIG1, and the limits

- `CLAUDE_CODE_AUTO_COMPACT_WINDOW` can pin the window. This was seen once at 180,000, on files of
  random words.
- `X1` needs a new old-export fixture made from the good tree before BIG1 reuses it.
- `three` peaked at 59,382 tokens, far under the pin. It says nothing about changes made across a
  compaction.
- The `three` session said the sandbox would not let it open a local port, so it did not try its work
  over HTTP. It wrote 9 tests that call the route handlers, and they pass
  (`runs/ch2/0350-cb1-three/build/tests/`). The hidden checks do run the server.
- The good tree has no tests, README or contracts. Whether BIG1's starting tree should have them is
  BIG1's design question.
- A $0.05 limit let a session spend $0.11, so money held for a session should leave some room above
  its limit.
- One run of each part. This asks whether the parts work, not how well.
