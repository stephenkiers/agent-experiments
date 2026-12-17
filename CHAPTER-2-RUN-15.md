# Chapter 2, run 15 (B2): builder model against a thin record

Written before any run. The design and predictions below are copied unchanged from
`queue/tests/020-B2.md`. Results are added at the end; wrong predictions stay.

# B2: builder model against a thin record

## Question

B1 (`CHAPTER-2-RUN-14.md`) gave Sonnet and Opus the same long record of what the client wants and
every build matched the same 35 of 40 decisions. That shows the record decided the fit; it could
not show whether a stronger builder helps when the builder has to guess. Here the record is thin
or absent. Does Opus land closer than Sonnet then?

## Arms

Product `signup`, one session per build, no questions allowed, the stage 2 build prompt word for
word. Only the model and what the builder is told differ.

| Arm | Builder | What the builder is given |
|---|---|---|
| `full-sonnet` | sonnet | the long record B1 used (`runs/ch2/0090-s2-panelboth-r1/build/ANSWERS.md`) |
| `thin-sonnet` | sonnet | one asker's record (`runs/ch2/0036-s2-one-r1/build/ANSWERS.md`, about 9,000 characters) |
| `thin-opus` | opus | the same thin record |
| `none-sonnet` | sonnet | `REQUEST.md` and `CONTRACT.md` only (the `floor` prompt) |
| `none-opus` | opus | the same |

## Baseline

`thin-sonnet` for the thin pair and `none-sonnet` for the bare pair. `full-sonnet` is one build,
an anchor that today's harness still gives B1's 35. Stored builds are context, not baselines: the
thin record gave Sonnet 22, 22 and 21 of 40 (runs 0036 to 0038).

## Measures

Hidden product checks via `stage2.score`: decisions matched of 40, the default checks, the
contract check, and **which** decisions each build matched that the record does not settle. Lines
of code and tests. Cost and session seconds. No judge read.

## Repeats and money

Three builds each of `thin-sonnet` and `thin-opus`; two each of `none-sonnet` and `none-opus`; one
`full-sonnet`. At B1's prices (Sonnet about $1, Opus about $3 a session): about $21. Cap $30.
Session limits held against the cap while running: $6 Sonnet, $12 Opus. Run the anchor and the
thin pair first. The bare pair runs only if what is left covers it; if not, it is recorded as not
run. At most two sessions at once.

## Predictions

Made 2026-12-16 by the chapter 2 session before any run.

1. `full-sonnet` matches 34 to 36.
2. `thin-sonnet` matches 20 to 24 (stored: 22, 22, 21).
3. `thin-opus` matches within 2 of `thin-sonnet`. A stronger builder does not recover decisions
   the client was never asked about.
4. `none-opus` matches 1 to 3 more than `none-sonnet`: with nothing to go on, better defaults
   show a little. Both land between 9 and 16.
5. Opus costs 2.5 to 3.5 times Sonnet per build in both pairs.
6. Opus trees are at least 15% longer than Sonnet's in both pairs.
7. The decisions Opus matches and Sonnet misses, if any, are ordinary-practice ones (validation,
   error replies), not client-specific choices.
8. No session ends at its limit or in error.

If 3 holds and 4 holds or shows less, the builder model is not where fit is bought at any record
quality tried, and the money belongs in the asking stage. If `thin-opus` beats `thin-sonnet` by 3
or more, a stronger builder partly stands in for asking.

## Stop rules

- If `full-sonnet` matches under 33, stop: the harness or the day is off. Report `stopped`.
- A session killed at its limit is charged its full limit and its build scored as it stands; two
  such kills in one arm stop that arm.

## Limits known before the run

- one small product built from nothing; one thin record from one stored run; two or three builds per arm; ticket size not varied (B1 found no effect of it).

## Runner's notes before the run (2026-12-17)

- Harness: `harness/ch2/b2.py`, which imports `b1.py` and leaves it unchanged. Both models run at
  effort `medium`. Session time limit 60 minutes; session money limits $6 Sonnet, $12 Opus.
- Two small differences from `b1.py`: a session's limit is held before its run folder is made, and
  the work folder is named by the run number alone, so the builder cannot read its arm from the path.
- Free checks passed before any model call (`b2.py test`): the three prompts are word for word the
  stored ones; the reference build matches 40 of 40; stored builds 0090 and 0036 rescore to 36 and 22.
- From the stored exchanges, the thin record settles 21 of the 40 decisions and the full record 33.
  "Unsettled matched" below counts matched decisions the client never revealed in that record.
- The runner adds no predictions of its own.

## Results (2026-12-17)

Eleven builds, every arm as planned, all finished. $11.51 of $30, all of it build sessions.

**Finding.** With a thin record Opus matched 24, 24, 24 of 40 and Sonnet 22, 22, 23. With no record
it matched 10, 9 and Sonnet 10, 11. A stronger builder did not guess better: in every thin-record
build both models matched the same six decisions the record did not settle. The small gain was on
decisions the record did contain and Sonnet built wrongly. It is under the 2 of 40 that counts as
noise, and under the spec's bar of 3.

| Arm | Decisions matched (of 40) | Default checks (of 5) | Contract | Unsettled matched | Code lines | Test lines | Cost per build | Session seconds |
|---|---|---|---|---|---|---|---|---|
| `full-sonnet` | 35 | 5 | pass | 3 of 7 | 1,664 | 229 | $0.86 | 358 |
| `thin-sonnet` | 22, 22, 23 | 5, 5, 5 | pass | 6, 6, 6 of 19 | 1,045 / 1,037 / 1,167 | 242 / 224 / 255 | $0.57 / $0.58 / $0.65 | 234 / 240 / 270 |
| `thin-opus` | 24, 24, 24 | 5, 5, 5 | pass | 6, 6, 6 of 19 | 1,320 / 1,358 / 1,291 | 366 / 398 / 363 | $1.79 / $1.96 / $1.98 | 470 / 493 / 528 |
| `none-sonnet` | 10, 11 | 5, 5 | pass | 10, 11 of 40 | 894 / 910 | 234 / 256 | $0.44 / $0.43 | 189 / 174 |
| `none-opus` | 10, 9 | 5, 5 | pass | 10, 9 of 40 | 951 / 1,002 | 233 / 277 | $0.97 / $1.28 | 237 / 892 |

Runs 0333 to 0343. No asking, so the client read and answered no words. No judge read. From the
first start to the last finish: 03:22 to 04:10.

**Which unsettled decisions were matched.** An unsettled decision is one the client never revealed
in the exchanges behind the record (`b2.py report` lists them per run).

- Full record: C1, C6, C9.
- Thin record, all six builds of both models: F1, E1, E4, C5, C7, C12.
- No record: F1, F4, E1, E4, C1, C5, C7, C9, C12 in all four builds; also F6 (three builds: both
  Sonnet, one Opus) and C11 (one Sonnet).

**Where the thin pair differed** (builds that matched, of 3):

| Decision | What it is | In the thin record? | Sonnet | Opus |
|---|---|---|---|---|
| A1 | Times shown in the club's time zone | yes | 1 | 3 |
| C2 | Email organisers when a place is still empty before the start | yes | 1 | 3 |
| A4 | The reminder, including how to drop out | yes | 2 | 3 |

There was no decision Sonnet matched in more thin builds than Opus. The failures both models shared
in every thin build: A3, A5, C3, C6, C8, C10, C13, E3, E5, E6, E7 and S1 to S5.

**Cost.** Opus cost 3.2 times Sonnet with the thin record and 2.6 times with none.

### Predictions

| # | Prediction | Result |
|---|---|---|
| 1 | `full-sonnet` matches 34 to 36 | Held: 35 |
| 2 | `thin-sonnet` matches 20 to 24 | Held: 22, 22, 23 |
| 3 | `thin-opus` within 2 of `thin-sonnet` | Held: means 24.0 and 22.3, a difference of 1.7 |
| 4 | `none-opus` 1 to 3 more than `none-sonnet`; both between 9 and 16 | Wrong on the first part: means 9.5 and 10.5, Opus 1 lower. The range held |
| 5 | Opus costs 2.5 to 3.5 times Sonnet in both pairs | Held: 3.2 and 2.6 |
| 6 | Opus trees at least 15% longer in both pairs | Wrong in the bare pair: code lines +22% thin, +8% none (with tests +28% and +7%) |
| 7 | What Opus matches and Sonnet misses is ordinary practice | Wrong: the differences (A1, C2, A4) are the client's own choices, written in the record |
| 8 | No session at its limit or in error | Held |

The spec's reading applies: prediction 3 held and prediction 4 showed less, so at the two record
qualities where the builder has to guess, the builder model is not where fit is bought. The money
belongs in the asking stage.

### Departures

- None in arms, repeats, limits or cap. No session was killed and no run was rerun.
- The two differences from `b1.py` in the runner's notes above were set before the first run.
- The judge did not run; the spec asks for none.
- Load average at the start of the three rounds (anchor, thin pair, bare pair) was 1.6, 2.1 and 1.6
  on 16 cores (15-minute figures 7.7, 5.6 and 2.6).

### Limits after the run

- One small product built from nothing, one thin record, two or three builds per arm. Ticket size
  was not varied.
- Every thin build of one model scored within 1 of the others, so the 1.7 difference looks steady,
  but it is three builds against three on one record. It was not rerun on a later day. That the gain
  comes from building recorded decisions correctly is read from the results afterwards, not
  predicted.
- Sonnet's one-record misses (A1, C2) may be particular to how this record words them.
- "Unsettled" rests on the stage 1 marker's judgement of what each answer revealed.
- One `none-opus` session took 892 seconds against 237 for the other on a quiet machine; the cause
  was not looked into.
- Both models ran at `medium` effort.
