# CB1: do the parts BIG1 needs work at all?

Spec: `queue/tests/060-CB1.md`. Harness: `harness/cb1.py` (free tests: `harness/test_cb1.py`).
Sonnet only, one run of each part, cap $8.

This file was committed before the first counted run, with the predictions and the free checks.
Results are appended below.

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
