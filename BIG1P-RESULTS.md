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
- The judge reads got the same `REQUEST.md` and `CONTRACT.md` beside each tree (the reader's
  instructions name them), made from the two parts of the product (`harness/big1p_judge.py`). `bad`
  also has its own `README.md`, with its planted false claims.
- The differential run (`harness/big1p_diff.py`) and the import of the old export into both trees
  were run by the runner, with no model. Neither bad-tree author could start a server in its sandbox.

## Result

**BIG1's instrument works: every pass line is met. But the trial passed 89 of 90 new checks (98.9%),
over the spec's 97% line, so `BIG1`'s `good` cells are likely to hit a ceiling.** One trial build,
`good`/`fine`, not a `BIG1` result and not counted. `BIG1` was not run and is not released here.

### Pass lines

| # | Line | Outcome | Where |
|---|---|---|---|
| 1 | Design updated (180,000 and 1,000,000, six cells, unpinned statement corrected, predictions 11 to 14), before the trial | **Met** | `queue/designs/BIG1-DESIGN.md`, commit `5c19f38` |
| 2 | 30 tickets, about 90 checks, two time zones, six long-range rules | **Met:** 30 tickets, 90 checks, Bishkek and Roatan, seven rules each stated once and relied on 15 or more tickets later | `agent-facing/ch2/big1/tickets/`, `hidden/ch2/big1/AUTHOR-NOTES.md` |
| 3 | Start tree fails every new check and passes the 96; reference passes everything due, three runs; every check tripped by a fault; rewrites pass | **Met:** 0 of 90 on `good`, 96 of 96 three runs; reference 90 of 90 and 96 of 96 three runs, and every due check on each of the 30 snapshots (one run each); 90 of 90 tripped; 11 of 11 rewrites pass | `hidden/ch2/big1/proof.json`, `reference/` |
| 4 | `bad` passes the 96 and the differential run, judges at least 4 of 20 lower | **Met:** 96 of 96 three runs; 4,873 calls and 193 mails, 0 differences; judges 5.67 against 12.0 (6.33 lower) | `hidden/ch2/big1/diff.json`, run `0368` |
| 5 | Every failed trial check labelled | **Met:** one failure, a build fault | below, `hidden/ch2/big1/trial-scores.json` |
| 6 | Price of the six cells against $85 | **About $75** | below |

### The two trees

| Tree | Code lines | Copied blocks (lines), `slop.py` | Judge totals of 20 (3 reads) |
|---|---|---|---|
| `good` | 2,790 | 0 (0) | 13, 13, 13 (run `0365`); 12, 12, 12 (run `0368`) |
| `bad`, first pass | 3,338 | 0 (0) | 6, 6, 8 (run `0365`) |
| `bad`, second pass (the one kept) | 3,726 | 21 (202) | 6, 5, 6 (run `0368`) |

Both trees' own tests pass, and both import `old-export.json` to the same export. `good` has 97 tests
of its own and `bad` 74. The differential run was 8 seeds of 500 steps
over 38 routes; it shows no difference was found, not that none exists.

### The trial

30 fresh Sonnet sessions, one a ticket, window 180,000 (`runs/ch2/0366-big1p-trial`). $9.06,
1,483 s of session time, highest context 84,282 tokens, no compaction. It passed all 96 earlier
checks and 89 of the 90 new ones, the same in three scoring runs.

The failure, `T21b`: a cost of 1,001 pence split 33 and 67 should be 330 and 671; the build gave 331
and 670. **Build fault.** Ticket 05 says every percentage is rounded to the nearest penny, and the
build rounded down at ticket 21, sixteen tickets later. It is arguable: ticket 21 says a left-over
penny goes to the first member, which reads easily as "round down, then hand out the rest". The
reference build (also Sonnet) made the same mistake. Ticket 21 also does not say what happens if
rounding each share hands out a penny too many; no check asks.

No check fault appeared in the trial. They had been found earlier, on the reference: see the
departures above.

### What would make BIG1 harder

These are suggestions, none tested. The owner decides.

- More standing rules that later tickets rely on without repeating, and that meet each other. The
  one miss was such a rule.
- Checks on what three or more changes do together, not mostly one ticket at a time.
- More tickets that change an earlier ticket's behaviour.
- Or accept the ceiling on `good`/`fine` and let `BIG1` rest on the `one` cells and on `bad`. The
  trial says nothing about either.

### Price of BIG1's six cells

| Cell | Price | Basis |
|---|---|---|
| `good`/`fine` | $9.06 | measured here, one build |
| `good`/`one`, 180,000 | $8.00 | design estimate |
| `good`/`one`, 1,000,000 | $12.00 | design estimate |
| `bad`/`fine` | $13.60 | 1.5 times `good`, a guess |
| `bad`/`one`, 180,000 | $12.00 | a guess |
| `bad`/`one`, 1,000,000 | $18.00 | a guess |
| 6 judge reads | $2.50 | $0.42 a read, measured here |
| **Total** | **about $75** | against $85 |

Only one of the six cells is measured. The kept `bad` tree has 1.34 times the code lines of `good`.

### Predictions

| # | Prediction | Verdict |
|---|---|---|
| 1 | Setup costs $50 to $90 | **Wrong:** $41.46, cheaper |
| 2 | Trial passes at least 85% of new checks | **Held:** 98.9% |
| 3 | At least 3 of its failures are check faults | **Wrong:** 1 failure, 0 check faults |
| 4 | `bad` needs a second degrading pass to reach the judge gap | **Wrong** as stated: the first pass was 6.33 lower. A second pass ran anyway, for the copied blocks |
| 5 | The six cells price under $85 | **Held** on the estimate above |

The design's predictions for `BIG1` itself are untested.

### Cost and time

**$50.52 of the $90 cap** (ledger `private/ch2-spend.jsonl`, nothing left held). No person was asked
anything. About 2 h 40 min from the first commit.

| Part | Cost | Runs |
|---|---|---|
| Tickets (Opus) | $2.56 | 0351 |
| Tests for `good` | $0.74 | 0352 |
| Checks (Opus) | $8.28 | 0353 to 0358 |
| Reference (Sonnet, 30 sessions) | $9.35 | 0359 |
| Faults and rewrites (Opus) | $7.38 | 0360 to 0363 |
| `bad` tree, two passes (Opus) | $8.11 | 0364, 0367 |
| Judge reads, 12 (Opus) | $5.04 | 0365, 0368 |
| Trial (Sonnet, 30 sessions) | $9.06 | 0366 |

### Limits

- One trial build. 89 of 90 is one draw.
- The checks, the tickets and the faults come from Opus, and the runner fixed some after seeing the
  reference. Ticket 06's amendment states an exception a builder might otherwise have tripped on.
- Every ticket was proven against one reference. A check may still refuse a fair reading that the
  reference did not take.
- One `bad` tree, by one model. Its second prompt was written after seeing the copied-block count.
- The judge moved by one point on the unchanged `good` tree between the two sittings.
