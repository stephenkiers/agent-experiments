# BIG1 design: ticket size on a long backlog, good codebase against bad

Written by `BIG0` (`queue/tests/030-BIG0.md`) on 2026-12-17. `BIG1`
(`queue/tests/040-BIG1.md`) stays held until the owner releases it.

**Updated by the `BIG1P` runner on 2026-12-20, before its trial build.** The owner's decisions of
2026-12-17 are applied: the window is **180,000** (not 200,000), and the two `one` arms are also run
at **1,000,000**, so there are **six cells**. Time zones are Bishkek and Roatan. The starting code is
a copy of the reference (`agent-facing/ch2/big1/good/`, written by `CB1`).

## Summary

- **Do not build a 15,000 to 20,000 line product.** Grow a tree the bench already has (the sign-up
  service plus TS1's three domains, about 3,900 lines) by **30 changes**.
- **Pin the session's auto-compact window in every cell; never leave it unpinned.** 180,000 in four
  cells and 1,000,000 in the two extra `one` cells.
- **Unpinned sessions, corrected (2026-12-20).** An earlier version said the measured sessions "ran
  with a 1,000,000 token window". What their records give is the model's context window, 1,000,000.
  They do not show where an unpinned session would compact: they keep no peak context and no
  compaction count, and no unpinned session that did has been stored. So "unpinned" is not a known
  1,000,000 cell. The 1,000,000 cells pin it. `CB1` saw the pin work once at each size: a compaction
  at 165,417 tokens under 180,000, and none at a peak of 232,386 under 1,000,000.
- **Cells (six):** `good`/`one`, `good`/`fine`, `bad`/`one`, `bad`/`fine` at 180,000, and
  `good`/`one`, `bad`/`one` at 1,000,000. Sonnet builders.
- **Cost:** pilot about **$117** ($73.50 setup, $43.50 builds; range $80 to $185). Full run, three
  builds per cell, about **$204**. All estimates, except the unit prices they start from.

## Predictions from the specs, copied unchanged

From `BIG0`, made 2026-12-16 by the chapter 2 session:

1. The design will put the pilot (four builds plus setup) between $60 and $120, above the
   standing $40 cap for one test.
2. Making and validating the product, backlog and hidden checks will cost more than the pilot's
   builds.

From `BIG1`, made 2026-12-16 by the chapter 2 session, before the design exists:

1. On `good`, `fine` passes no more hidden checks than `one` (within 3%), and costs at least 1.5
   times as much.
2. On `bad`, both arms pass fewer checks than on `good`, by at least 5 points.
3. On `bad`, `fine` does better against `one` than it does on `good`: the gap moves at least 3
   points in `fine`'s favour, because each fresh session rereads the mess instead of carrying a
   wrong picture of it.
4. At least one `one` session ends at its limit or loses track of the backlog (skips a change).

## What was measured for this design

**Unit prices.** A least-squares fit over the 197 single-model Sonnet session records that were in
`runs/ch2/*/sessions/*.json` before this design gives, per million tokens, exactly: input $2, output
$10, cache read $0.10, cache write $4. Each record also gives the model's window as 1,000,000 tokens.

**One change, small tree.** The Q1 `plain` sequences cost $1.38, $1.60 and $1.45 for eight changes
(`CHAPTER-2-RUN-13.md`), a mean of $0.185 a change, on a tree growing from 1,877 lines with tests.

**One change, a tree three times larger.** Two sizing calls, `runs/ch2/0344-big0-sizing`: Q1's prompt
and ticket on the stored 5,664-line tree of run 0328.

| Ticket | Small tree (runs 0317, 0322, 0323) | 5,664-line tree (run 0344) |
|---|---|---|
| 1, meeting point | $0.18, $0.22, $0.18 (mean $0.19) | $0.24, 12 turns, 49 s |
| 6, waiting limit | $0.22, $0.28, $0.26 (mean $0.25) | $0.32, 14 turns, 65 s |

Three times the tree cost about 1.27 times as much. This is one call per ticket, on a different
tree written by a different model, so it is a price check and nothing more.

**The starting tree exists and passes.** Checked for free today, from branch `origin/ticket-size`:
`hidden/ch2/signup/golden` with `hidden/ch2/domains/all3/reference` laid over it is 3,894 lines of
Python, passes all 46 sign-up checks (`signup/tests/checks.py`) and all 50 domain and cross checks
(`domains/all3/checks.py`). It has no tests of its own, and it still carries the harness's check
reversal switches, which must be stripped.

**The Q1 change checks do not carry over as they are.** Run on the sizing tree, `X1` failed: the old
export fixture (`old-export.json`) belongs to Q1's starting tree, and another tree refuses it. One
refusal message also failed the check. Each reused check needs a new fixture and a new validation.

## 1. The product and its size

**Recommended:** the sign-up service with cabins, meals and trip costs (above), sanitised, with a
test suite, grown by 30 changes. Start about 6,000 lines with tests; end about 8,000.

Why not 15,000 to 20,000 lines:

- **It costs much more and buys little.** About 10,000 more lines of product, checks and seeded
  faults would have to be authored. No authoring price for a domain is recorded here. At run 14's
  build prices (about $0.90 to $1.60 per 1,000 lines) the code alone is $9 to $16, and the checks and
  their validation are the larger, unmeasured part.
- **It still fits in the window.** The tree above is 173,000 bytes for 3,900 lines, about 44 bytes a
  line. 20,000 lines is then about 0.9 MB, very roughly 220,000 tokens, in a 1,000,000 token window.
  A session also does not read all of it: tripling the tree raised the price by only 27%.
- **The bench has this tree now,** with checks, seeded-fault variants and a sanitiser.

**What "ten times" means here, plainly.** It is ten times the *work one session takes on*, not ten
times the lines. A chapter 2 one-session build writes about 66,000 tokens into its context (mean of
the 81 `build` sessions in the fit). 30 changes in one session are estimated at about 600,000 (20,000
a change; a lone change session writes 27,000 to 40,000, part of it rereading that a long session
skips). The code added is only about 2,300 lines (Q1 added about 73 lines a change with tests), about
one chapter 2 build. **If the owner meant ten times the codebase, this design does not test that.**

## 2. The backlog

30 changes in one fixed order, each a ticket in the style of `agent-facing/ch2/signup/changes/`.

| Group | Count | Why |
|---|---|---|
| Q1's eight tickets, adapted | 8 | Written and priced already |
| New changes within cabins, meals or costs | 10 | Use the new code |
| Changes that cut across two or three areas | 6 | Where a wrong picture of the code costs something |
| Changes that build on or revise a change at least 10 tickets earlier | 6 | What one long session might remember and a fresh one must reread |

**Hidden checks.** One black-box HTTP check file in the style of
`hidden/ch2/signup/tests/changes.py`, with **about three separately scored parts per change (about
90)**. One check per change (30) would be too coarse: 3% of 30 is one check.

**Where they come from and how they are validated,** as Q1 and `harness/check_suite.py` do:

1. An author writes ticket, check and reference patch for each change. Not a builder under test.
2. The start tree fails every change check and passes all 96 existing checks.
3. The reference, applied one change at a time, passes everything due, three runs in a row.
4. At least one seeded fault per change (30 or more) makes that change's check fail.
5. Each check that names a wording or an export detail gets an equivalent rewrite that must still
   pass, as TS1's `-alt` variants do.
6. The same checks, unedited, run on `bad`. They only speak HTTP, mail and export, so one reference
   (on `good`) is enough.

## 3. The bad codebase

One Opus authoring pass over `good`, followed by the proof below. Degradations, with counts:

| Degradation | How many |
|---|---|
| Duplication: helpers (money, short names, refusals, times) copied into their callers, some copies written differently | 12 helpers, at least 30 copies |
| Misleading names: functions, variables and two modules named for something else | 25 |
| Dead code that looks live, including an older version of the cost settling | about 600 lines |
| Tangling: domain modules merged into two large files, rules moved into the web layer, late imports | 8 modules into 2 |
| Comments and README claims that are now false | 8 |
| Tests: half deleted, the rest partly without assertions, some testing only the dead code | about half of the suite's assertions gone |

**Same behaviour, proven before any arm runs:**

1. All 96 existing checks pass on both trees, three runs each.
2. A differential run: a seeded random sequence of a few thousand calls, with the clock moved, sent to
   both trees. Replies, outbox mail and `GET /export` must be identical after ids and tokens are
   normalised. This catches what the 96 checks do not cover. It is new harness code, with no model calls.
3. Both trees' own tests pass.
4. Both read the same export files.

**Proof that it is bad.** `slop.py` must count clearly more copied blocks in `bad`, and the mean of
three blind `stage2.judge` reads must be at least 4 points of 20 lower than `good`. If not, degrade
further before any build, or stop.

Limit: one degraded tree, made by one model, is one kind of bad.

## 4. The arms

| Arm | Tree | Sessions |
|---|---|---|
| `good`/`one` (baseline), at 180,000 and at 1,000,000 | `good` | One session with all 30 tickets as numbered files, told to do them in order |
| `good`/`fine` | `good` | 30 fresh sessions, one ticket each, Q1's change prompt |
| `bad`/`one`, at 180,000 and at 1,000,000 | `bad` | as above |
| `bad`/`fine` | `bad` | as above |

- **All arms:** Sonnet, effort `medium`, no questions, Q1's sandbox,
  `CLAUDE_CODE_AUTO_COMPACT_WINDOW=180000`, except the two 1,000,000 cells. `CB1` showed that a
  restricted session obeys it (`CB1-RESULTS.md`).
- **Why 180,000:** the owner named it. At an estimated 600,000 tokens of work the `one` session must
  compact about three or four times, which is what "cannot hold it comfortably" means.
- **Why also 1,000,000 (`one` only):** it separates "one long session" from "one long session that
  has to forget". A `fine` session never gets near either size, so it is not run twice.
- **Limits:** `one` $25 and 3 hours; each `fine` session $2.50 and 40 minutes. A session that ends at
  a limit is recorded and scored as it stands.
- **One difference cannot be removed:** `one` sees all tickets in advance, `fine` sees one. That is
  part of what the two ways of working are.
- **Left out: middle ticket size** (say five per session). It doubles the new cells and nothing is
  known yet about the ends. Add it only if the ends differ.
- **Left out: Opus builders.** Runs 14 and 15 found no gain in fit from Opus, at about three times
  the price. R12 did find Opus building the better version from detailed plans (`R12-RESULTS.md`), so
  an Opus arm is a fair later question, not part of this one.

## 5. Measures

Scored on the final tree, both arms. `fine` can also be scored after each change, free.

| Measure | How |
|---|---|
| Change checks passed (primary), of about 90 | the new check file |
| Earlier behaviour broken | failures among the 96 existing checks |
| Changes skipped | a change whose parts all fail and for which the diff has no code |
| Lines added, code and tests | as `q1.py` |
| Copied blocks | `slop.py` |
| Cost, session seconds | session records |
| Ran out of room | peak context per turn, number of compactions, and any session ended by a limit. **The harness must switch to `stream-json` output:** today's records keep only totals and the last turn |
| Words a person read | none: nobody is asked anything |

The 46 sign-up and 50 domain checks are reported apart from the change checks, so they do not dilute
the primary number. Noise: the bench's line is 2 of 40, here about 5 of 90. A pilot with one build per
cell cannot show a gap, only that the instrument works.

## 6. Budget

### Per build

`fine`, `good`: the measured $0.185 a change, times 1.27 for the larger tree, is $0.235. Planned at
**$0.30** because new changes touch more areas. 30 × $0.30 = **$9.00**.

`one`, `good`, 180,000 window. Assumed: 240 turns (8 a ticket), mean context 110,000, 20,000 new
tokens a ticket, four compactions.

| Part | Tokens | Price per million | Cost |
|---|---|---|---|
| Cache reads | 240 × 110,000 = 26.4 M | $0.10 | $2.64 |
| Cache writes | 30 × 20,000 + 4 × 40,000 = 0.76 M | $4 | $3.04 |
| Output | 30 × 6,000 + 4 × 8,000 = 0.21 M | $10 | $2.12 |
| Total | | | **$7.80, planned at $8** |

At a 1,000,000 window, mean context would be about 335,000: reads $8.04, writes $2.40, output $1.80,
**$12.24**. Prices above 232,386 tokens of context have not been measured here. The `bad` 1,000,000 cell is planned
at 1.5 times that, **$18** (a guess).

**Six cells:** $8 + $9 + $12 + $13.50 + $12 + $18 = $72.50, plus 6 judge reads at $0.25 = **$74**,
against the $85 `BIG1` keeps. See `BIG1P-RESULTS.md` for the price after the trial.

`bad`: 1.5 times `good` (**a guess, nothing measured**): `one` $12, `fine` $13.50.

### Pilot, one build per cell

| Setup item | Basis | Cost |
|---|---|---|
| Sanitise `good` (code only) and one Sonnet session to write its tests | build sessions in the fit: mean $0.81, most $1.74 | $2.00 |
| Reference for 30 changes | 30 × $0.30, plus a third for rework | $12.00 |
| Tickets and checks for 30 changes, Opus | **no measured price;** 30 × $1.00 | $30.00 |
| Seeded faults | 30 × $0.30, not measured | $9.00 |
| `bad` tree, two passes | run 14: $9 for an Opus five-ticket build of 5,664 lines | $18.00 |
| Judge reads of both start trees | 6 × $0.25 (run 14: 8 reads, $2.01) | $1.50 |
| Smoke call for the window setting | | $1.00 |
| **Setup** | | **$73.50** |

| Pilot builds | Cost |
|---|---|
| `good`/`one` + `good`/`fine` | $8.00 + $9.00 |
| `bad`/`one` + `bad`/`fine` | $12.00 + $13.50 |
| Judge reads, 4 final trees | $1.00 |
| **Builds** | **$43.50** |

**Pilot: $73.50 + $43.50 = $117.** Ask for a cap of **$140**. Range about $80 (setup $50, builds $30)
to $185 (setup $120, builds $65). The setup is the soft part.

The ledger only counts calls made through the harness. If a coordinating session writes the checks
itself, that money is real and the ledger will not show it. Have the authoring done through the
harness.

### Full run, three builds per cell

Setup $73.50 + builds 3 × $42.50 = $127.50 + 12 judge reads $3.00 = **$204**. Ask for $250. The
pilot's builds count as the first of the three if nothing changed after them.

### Cheaper versions

- `good` only (two cells): about $55 setup + $18 builds = **$73**. Answers ticket size on a long
  backlog, not the bad-codebase half.
- If authoring comes in high, cut the 10 within-area changes to 4 (24 changes). The `one` session then
  compacts less, about three times.

## 7. Predictions for BIG1

The four spec predictions above stand unchanged. Added by the `BIG0` runner on 2026-12-17:

5. `good`/`one` compacts at least twice. No `fine` session compacts.
6. On `good`, `fine` costs between 0.8 and 1.6 times `one`, because the long session rereads its own
   history. (This disagrees with the cost half of spec prediction 1.)
7. On `good`, both arms pass at least 90% of the change checks, and are within 5 of 90 of each other.
8. Each arm costs at least 1.2 times as much on `bad` as on `good`.
9. No `one` session skips a change. (This disagrees with the second half of spec prediction 4.)
10. `bad`/`one` breaks at least one of the 96 existing checks.

Added by the `BIG1P` runner on 2026-12-20 for the two 1,000,000 cells, before any of them has run:

11. Neither `one` session compacts at 1,000,000.
12. On `good`, `one` passes within 5 of 90 change checks at the two sizes.
13. Each 1,000,000 cell costs at least 1.2 times its 180,000 cell.
14. The `good` minus `bad` gap for `one` differs by no more than 5 of 90 between the two sizes.

## 8. What would make the test not worth running

- **The window cannot be pinned.** At 1,000,000 tokens the `one` session never runs short, and BIG1
  becomes Q1 made longer. Do not run it as a test of a job too big to hold.
- **The owner meant a codebase ten times larger.** This design does not test that, and the version that
  would is unpriced in its largest part.
- **Ceiling.** Q1 and B1 found no difference at all on clean code. If `good`/`one` passes nearly all
  change checks, the `good` half can only say "no gap at this length". That is a likely result, so the
  owner should be willing to pay for it.
- **`bad` is not bad enough** (the judge gap is under 4), or the two trees cannot be shown to behave
  alike. Stop before any build.
- **The owner would do the same thing either way.** If `fine` will be used anyway for review or
  restart reasons, a pilot that cannot separate cells is not worth $117.
- **A pilot alone is not a result.** One build per cell departs from the three-build rule and shows
  only whether the instrument works. If $204 will never be approved, do not pay for the pilot.

## Stop rules for BIG1

- The trees do not pass the same checks or the differential run: stop before any arm.
- A `one` session at 180,000 that never compacts is reported as such (see the last rule).
- A change check that fails on the reference, or that no seeded fault trips, is fixed before the first
  counted build, never after.
- The cap: a cell that cannot be afforded is recorded as not run. `good` cells run before `bad`.
- If `good`/`one` never compacts, finish the pilot, say so, and do not start the full run.

## Reuse from TS1

TS1 (`queue/tests/050-TS1.md`) runs before this and has no results yet. Its parts are on branch
`ticket-size`, not on `main`.

| From TS1 | Use in BIG1 |
|---|---|
| `domains/all3/reference` over the sign-up golden tree | The `good` start tree |
| `domains/*/checks.py`, `all3/checks.py`, sign-up checks | The 96 existing checks |
| `domains/*/variants` | Proof those checks catch faults; pattern for the new ones |
| `harness/ch2/tools/make_base.py` | Stripping the reversal switches |
| Its scoring (majority of runs, infrastructure retries) and per-build ceiling | BIG1's scoring and limits |
| Its measured build cost and any check found unreliable | **Re-price this design and fix those checks before BIG1 starts** |

A reference build under `hidden/` would become the starting code that builders see. Copy the sanitised
tree to `agent-facing/` only after TS1 has finished, since TS1 asks builders to write those domains.

## What the owner has to decide to release BIG1

1. Is "ten times the work in one session" the intended question, rather than ten times the codebase?
2. Pin the window at 200,000 (recommended), or keep 1,000,000 and ask only about long sessions?
3. The cap: $140 for the pilot (`cap_usd` in `040-BIG1.md` is $40), and whether $250 for the full run
   is realistic.
4. Opus for authoring the checks and the `bad` tree. `040-BIG1.md` says "sonnet builders only".
5. Using a reference build as the starting code, moved to `agent-facing/` after TS1.
