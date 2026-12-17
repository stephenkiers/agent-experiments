# Chapter 2, run 14 (B1): builder model against ticket size

Written before any run. Results are added at the end; wrong predictions stay.

## Question

Two things the owner can choose for every piece of work are which model builds it and how finely
it is cut into tickets. Every chapter 2 build so far used a Sonnet builder in one session. This
round asks, with what the client wants held fixed:

1. Does a stronger builder (Opus) land closer to the product than Sonnet, and at what cost?
2. Does cutting the job into five tickets, each built by a fresh session, land closer or further
   than one session building all of it?
3. Do the two interact: does a weaker builder need smaller tickets, or a stronger one need them
   less?

## The instrument

**What every builder is given.** The same three files: `REQUEST.md`, `CONTRACT.md`, and the
`ANSWERS.md` stored in `runs/ch2/0090-s2-panelboth-r1/build` (the questions a five-viewpoint panel
put to the client, the developer's guesses shown to the client, and the client's replies; about
35,000 characters). The asking stage is not rerun, so the builders differ in nothing they know.

**Cells.** Builder model (`sonnet`, `opus`) by ticket size (`one`, `five`).

| Size | What happens |
|---|---|
| `one` | One session builds the whole service, with the prompt the stored build used, word for word. |
| `five` | The job is cut once, by one Opus call, into five tickets (stored in `agent-facing/ch2/signup/b1-five-tickets.json`). Five fresh sessions build them in order on one tree. Each gets the three files and its ticket, is told the earlier tickets are built, and is told to build only its own. The same cut is used for both models and every repeat. |

No builder can ask anything. Sessions are sandboxed to their work folder. Effort is the harness's
pinned setting for each model, the same for both sizes.

**Baseline.** `sonnet`/`one` is the same arm as the stored `panelboth` builds (runs 0090 to 0092:
36, 34 and 35 of 40 decisions matched; 1,969 to 2,232 lines of code; about $0.91 a build session).
It is rerun here on the same day rather than read from store.

**Measures.** Hidden product checks: decisions matched of 40, the 5 default checks, the contract
check. Lines of code and of tests. Cost and seconds of the build sessions. With money left over,
one blind Opus read of each final tree with the stage 2 rubric (four scores of 1 to 5).

## Repeats and money

Cap: $40 of new spend (`BENCH_EXP=B1`). Round 1 is one build of each of the four cells, run at
once. Round 2, a second build of each, runs only if what is left covers it at round 1's prices.
Each session's full spending limit is held against the cap while it runs ($6 `sonnet`/`one`, $12
`opus`/`one`, $2.50 and $5 per ticket session), so the cap cannot be passed. If a cell cannot be
afforded it is recorded as not run; a cell is not shrunk.

Opus is used as a builder here by the owner's approval for this round only. No Opus asking arm, no
Fable.

With one or two builds per cell this is a first reading. Three stored builds of the baseline arm
spread over 34 to 36, so a difference of 2 of 40 or less between cells is noise.

## Predictions

Made on 2026-12-16 before any run, by the runner.

1. **The builder model does not move the fit.** `opus`/`one` matches within 2 of `sonnet`/`one`.
   The record of what the client wants is the same; what is missing from it is missing for both.
2. **Ticket size does not move the fit either.** For each model, `five` matches within 2 of `one`.
3. **No interaction.** Best cell minus worst cell is 3 of 40 or less.
4. **Opus costs 3 to 6 times Sonnet** for the same size.
5. **Five tickets cost 1.5 to 3 times one session** for the same model, because each fresh session
   rereads the files and the tree.
6. **Five tickets take at least 1.5 times as long** in session seconds as one session.
7. **Five-ticket trees are longer:** at least 10% more lines of code than the same model's `one`.
8. **Opus trees are not longer than Sonnet trees** (within 15% either way) and, if the judge
   runs, score at least 1 point higher of 20.
9. **No session ends at its limit or with an error.**

If 1 to 3 hold, the practical reading is that for a job this size, with the wanted product written
down, neither a stronger builder nor finer tickets buys fit, and both cost more.

## Limits known before the run

- One small product (about 2,000 lines), built from nothing. Ticket size here means cutting a
  new build into steps, not cutting a change to a large existing codebase.
- One record of what the client wants, from one stored run. A thinner record might favour a
  stronger builder.
- One cut, made by Opus. A different cut could do better or worse; the cut is not varied.
- One or two builds per cell.
- The hidden checks measure fit to the client's decisions, not how maintainable the code is; the
  judge read is the only measure of that, and it moves by a point between reads.
- The two models run at the harness's pinned effort for each, which may not be the same setting.
  (Checked after the run: both ran at `medium`.)

## Results (2026-12-16)

Eight builds, two per cell, all finished. $33.76 of $40: $0.18 for the cut, $31.57 for the build
sessions, $2.01 for eight judge reads.

**Finding.** Every one of the eight builds matched the same 35 of the 40 decisions and failed the
same five checks. Neither the builder model nor the ticket size moved the fit by a single check.
What moved was the price: the same fit cost $1.01 with Sonnet in one session and $9.01 with Opus in
five tickets.

| Cell | Decisions matched (of 40), two builds | Checks passed (of 46) | Code lines | Test lines | Cost per build | Session minutes | Judge (of 20) |
|---|---|---|---|---|---|---|---|
| `sonnet`/`one` | 35, 35 | 41, 41 | 1,654 / 1,791 | 230 / 332 | $0.97 / $1.05 | 9.9 / 7.0 | 15 / 16 |
| `opus`/`one` | 35, 35 | 41, 41 | 1,944 / 2,190 | 476 / 389 | $2.88 / $3.05 | 42.7 / 23.0 | 13 / 15 |
| `sonnet`/`five` | 35, 35 | 41, 41 | 2,375 / 2,121 | 974 / 747 | $2.90 / $2.69 | 76.1 / 12.7 | 15 / 16 |
| `opus`/`five` | 35, 35 | 41, 41 | 3,582 / 3,643 | 2,082 / 1,917 | $9.09 / $8.94 | 85.3 / 37.6 | 16 / 15 |

Runs 0325 to 0332. All five default checks and the contract check passed in every build. No
session ended at a limit or with an error.

**The five missed checks are the record's, not the builder's.** All eight builds failed C2, C3,
C13, S2 and E6. In the stored run the record came from (0090), C2, C3 and C13 were never asked
about, S2 was asked and still missed, and E6 was not asked and the stored build happened to guess
it (that build scored 36). A builder can only build what the record says: the four decisions
missing from it were missed by every builder, and the one lucky guess was not repeated.

**Cost.** Opus cost 2.9 times Sonnet in one session and 3.2 times in five tickets. Five tickets
cost 2.8 times one session with Sonnet and 3.0 times with Opus. The two multiply: `opus`/`five`
cost 8.9 times `sonnet`/`one`.

**Size of the tree.** Five-ticket trees were longer than one-session trees (Sonnet +31% code,
Opus +75%), and Opus trees were longer than Sonnet trees (+20% in one session, +61% in five
tickets). Most of the extra is tests: `opus`/`five` wrote about 2,000 lines of tests against
about 280 for `sonnet`/`one`. None of it showed in the hidden checks or the judge read.

**Judge.** 13 to 16 of 20 across the eight trees, cell means 14.0 to 15.5. The read moves by a
point between reads, so no cell is separated from another.

### Predictions

| # | Prediction | Result |
|---|---|---|
| 1 | Builder model does not move the fit (within 2) | Held: difference 0 |
| 2 | Ticket size does not move the fit (within 2) | Held: difference 0 |
| 3 | Best cell minus worst is 3 or less | Held: 0 |
| 4 | Opus costs 3 to 6 times Sonnet | Held for five tickets (3.2 times); just under for one session (2.9 times) |
| 5 | Five tickets cost 1.5 to 3 times one session | Held for Sonnet (2.8 times); at the top edge for Opus (3.0 times) |
| 6 | Five tickets take at least 1.5 times the session seconds | Held in all four pairs (1.6 to 7.7 times), but see the load note below |
| 7 | Five-ticket trees at least 10% longer | Held: +31% and +75% |
| 8 | Opus trees within 15% of Sonnet's length, and at least 1 judge point higher | Wrong on both: Opus trees were 20% and 61% longer, and scored 1.5 points lower in one session and level in five tickets |
| 9 | No session at its limit or in error | Held |

### Departures

- Round 1 ran while the machine was under heavy load from other work (load average 50 to 180 on
  a machine that is normally under 10); round 2 ran at 10 to 30. Round 1's session minutes are
  two to six times round 2's for that reason. Minutes are shown but should not be compared across
  rounds; cost, lines and checks are not affected.
- Before any run, the harness was changed to charge a session killed at its time limit its whole
  spending limit, since such a session reports no cost. No session was killed, so the rule was
  never used.
- Session time limit was 60 minutes for every cell.

### Limits after the run

- The result is a flat line: eight builds with the same score. That says the record decided the
  fit here; it does not say a stronger builder never helps. This product is small, was built from
  nothing, and came with a 35,000-character record of what the client wants. With a thinner
  record, or a change to a large codebase, the builder has more to work out alone.
- The hidden checks cannot see what the extra Opus test lines are worth. They may catch later
  regressions; this round did not measure that.
- One cut, two builds per cell, one product, one record.
- Both models ran at `medium` effort. Other settings were not tried.
