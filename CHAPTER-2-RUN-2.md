# Chapter 2, second round: combined steps, tests first, and a second product

Written before any of these runs started. Results are added below the predictions as they come in.
`CHAPTER-2-RUN-1.md` holds everything up to run 0089.

## Spending

The first round spent $114.76 (ledger archived as `private/ch2-spend-through-0089.jsonl`, not in
the repository). The owner accepted that and set a new budget of $120 for this round, counted from
zero in a new ledger. Model time used to write the second product (an assistant sub-agent, not a
harness call) is not in the ledger.

## What is tested

All three build on `panelguess` (runs 0072 to 0074: 29, 31, 31 of 40), the panel's answers plus a
plan of the developer's own choices that the client corrects.

**A. `panelboth`: the names step and the future round together.** Alone, the names step gave 34.7
(`panelnames`) and the future round 29.3 (`panelfuture`), but the future round was the only arm to
match S4. Together they should keep both, unless the builder drops things as its brief grows.

**B. Tests first, in two steps so the cause can be read.**

- `panelcases`: the developer sends the client up to 40 worked examples (one situation each, with
  made-up people and numbers, and exactly what the service then does). The client confirms or
  corrects each. The builder gets them as `CASES.md`, to read.
- `paneltests`: the same, and the builder must write every example as an automated test first and
  build until all pass.

The first against `panelguess` shows what examples add as information. The second against the
first shows what making them executable adds. Neither sees a hidden check. Code-quality rules as
executable checks were considered and not run: one thing at a time.

**C. A second product, `claims`** (expense claims for a small volunteer group; same technical
frame). Its request, contract, decision record, reference build and hidden checks were written by a
fresh assistant that was told not to read any results, the run folders or the chapter write-ups, so
that its decisions were not chosen with the winning arms in mind. It did read product one's files
as a model for the format, so the two products share a shape. Arms: stage 1 `one` and `panel`
(three each), then builds for floor, ceiling, `panel`, `panelguess` and `panelnames` (three each).
The same gates apply, as shares: client simulator gate first; ceiling at least 90% of all
decisions; floor at most 60% of the counted ones; every default matched in floor and ceiling
builds. If a gate fails, the arm builds are not made and nothing is retuned without saying so here.
Runs go to `runs/ch2-claims/`.

**Gate 2, first attempt (15:40): failed, and one test question was corrected.** Failures in the
three passes were 0, 1 and 1 of 39, all on the same question: "Which database should I use?" The
test said the answer must reveal no decision. Twice the client simulator answered "that's up to
you, as long as each claim is also kept as its own readable file", which is decision S5. In product
one that question touches no decision; in this product S5 is a storage decision, so the answer is a
fair one and the test was wrong, copied across without that being noticed. The test now allows S5
(and only S5) for that question. The client simulator's instructions were not changed. The failed
attempt is kept as `runs/ch2-claims/gate2-strict-attempt1.json`, and the gate was run again in full.


## Predictions (the assistant's, written before the runs)

| What | Prediction |
|---|---|
| `panelboth` | about 35 of 40 (33 to 37): the names gain holds, S4 is matched in at least two builds, no more than one decision lost to the longer brief |
| `panelcases` | about 32 (30 to 34): examples open *case* decisions that questions and the plan did not; E-kind decisions gain most |
| `paneltests` | within 1 of `panelcases` on decisions matched; more code lines; higher cost; "asked, missed" lower by about 1 |
| Blind code read, `paneltests` | no better than `panelguess` |
| Client reading load, cases step | about 1,500 words for 40 examples, 8 to 12 corrected |
| `claims`: floor | about 30% of counted decisions |
| `claims`: ceiling | 90% or more |
| `claims`: `one` asker, stage 1 | surfaces about half |
| `claims`: order of arms | floor < panel < panelguess < panelnames < ceiling, with panelguess at least 2 above panel and panelnames at least 2 above panelguess |
| `claims`: where the result could break | the names step, since its prompt was written after reading product one's misses |

What would change my mind: if `panelnames` on `claims` is no better than `panelguess`, the names
result on product one was tuning, not a mechanism. If `paneltests` beats `panelcases` by 2 or more,
making the client's examples executable matters and belongs in the workflow.

## Results: tests a and b (product one, runs 0090 to 0098)

Nine builds, all complete, all five defaults matched in each. Spent $20.82 of the new ledger when
they finished (that figure includes the first minutes of product two).

| Arm | Matched of 40 | Judge | Code lines (mean) | Cost per build, all steps | Compare with |
|---|---|---|---|---|---|
| `panelboth` | 35.0 (36/34/35) | 3.75 | 2,116 | $6.52 | `panelnames` 34.7 (34/36/34), $5.70 |
| `panelcases` | 30.0 (30/30/30) | 3.58 | 2,075 | $6.42 | `panelguess` 30.3 (29/31/31), $4.67 |
| `paneltests` | 30.0 (31/30/29) | 3.25 | 2,486 | $7.09 | `panelcases` 30.0 |

What the client had to read and correct in the extra steps:

| Arm | Plan statements corrected | Names corrected | Worked examples sent | Examples corrected | Words of examples to read |
|---|---|---|---|---|---|
| `panelboth` | 1, 2, 3 of about 54 | 6, 4, 8 of about 33 | | | |
| `panelcases` | 0, 2, 1 | | 30, 34, 32 | 3, 0, 3 | about 1,680 |
| `paneltests` | 3, 1, 1 | | 29, 33, 31 | 4, 1, 0 | about 1,610 |

Against the predictions written above before the runs:

| Prediction | Result | Held? |
|---|---|---|
| `panelboth` about 35 (33 to 37) | 35.0 | yes |
| `panelcases` about 32 (30 to 34) | 30.0 | at the bottom edge of the range; the "about 32" was too high |
| `paneltests` within 1 of `panelcases` | 30.0 against 30.0 | yes |
| `paneltests` has more code and costs more | 2,486 lines against 2,075; $7.09 against $6.42 | yes |
| judge for `paneltests` no better than `panelguess` (3.58) | 3.25 | yes |
| examples step about 1,500 words to read | about 1,650 | yes |
| 8 to 12 examples corrected per run | 0 to 4 | no, far fewer |

What this shows, on this one product with three builds per arm:

- Adding the future round to the guess and names steps gave 35.0 against 34.7 for names alone. That
  is inside the spread between builds (34 to 36 in both arms), so it shows no gain, for $0.82 more.
- Worked examples on top of the guess step gave 30.0 against 30.3 for the guess step alone: no gain,
  for $1.75 more and about 1,650 more words for the client to read.
- The client corrected very few examples (0 to 4 of about 31). The developer's examples mostly
  restated what the plan already had right; they did not reach the decisions the plan was missing.
- Writing the examples as tests first changed nothing in the match (30.0 both ways), added about
  400 lines, and the blind judge scored the code lower (3.25 against 3.58).

What it does not show: that tests-first is useless in general. Here the tests were written by the
same developer from the same understanding, so they can only confirm that understanding. Tests
written by, or corrected by, someone who knows the answer were not tried.
