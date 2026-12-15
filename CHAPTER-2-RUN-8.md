# Chapter 2, round 8: the asker's model

Written on 2026-12-15, before any run of this round.

## M1: does a stronger model ask better questions, and does it still need the panel?

Every asking arm so far used Sonnet to write the questions. The only model comparisons in this
bench are Haiku against Sonnet as the builder (round 6) and Codex against Sonnet as the asker
(round 4). Nothing has compared Sonnet, Opus and Fable.

**Question.** With the client and the marker held fixed, how many of the 40 decisions does the
asking surface when Sonnet, Opus or Fable writes the questions, as a single asker and as the
five-lens panel?

**Arms** (asking only, strict client simulator, product `signup`, five repeats each, all run on
the same day from the same commit):

| Arm | Askers | Asking model |
|---|---|---|
| `one_sonnet`, `one_opus`, `one_fable` | one plain asker, as `one` | Sonnet, Opus, Fable |
| `panel_sonnet`, `panel_opus`, `panel_fable` | five one-line lenses and a merge, as `panel` | Sonnet, Opus, Fable |

The prompts are those of `one` and `panel`, unchanged. The asking model also does the merge. The
client simulator and the marker stay Opus. Effort is the pinned value (medium) for all three
models. Haiku is left out to keep the round inside the $40 cap; the request was Sonnet, Opus and Fable.

**Baseline.** `one_sonnet` and `panel_sonnet`, run in this round. Stored scores for `one` (21.7 in
round 1, measured by builds, not by asking) and `panel` (27.0 to 32.3 across four days) are not
used, because the instrument has shifted between days (see round 7).

**Measures.** Decisions surfaced of 40; cost per run and the asking calls' share of it; wall time;
words the client read.

**Known limits, stated before the run.** One product. The client and the marker are Opus, so an
Opus asker is read by its own model, which may favour it. Five repeats separate differences of
about 2 of 40 and no smaller. Asking only: no build is made from these records.

### Predictions

1. Single asker: Sonnet about 22, Opus about 24, Fable about 26. The order holds, and each step is
   at or under 3.
2. Panel: Sonnet about 32, Opus about 33, Fable about 34. The steps are within noise (under 2).
3. The panel beats the single asker by at least 6 for every model. A stronger model does not
   replace the panel.
4. The best single asker (expected Fable) stays at least 4 under the Sonnet panel.
5. The gain from the panel shrinks as the model gets stronger (largest for Sonnet, smallest for Fable).
6. Cost per run: `panel_fable` is at least twice `panel_sonnet`.

## M2: one-off runs of the best and the worst panel arm with Opus and Fable

Added on 2026-12-15 at the owner's request, while M1 was still running and before any M2 run.
M1's partial scores had been seen when this was written.

The owner's hypothesis: a stronger model is better at thinking, so as a panel it keeps to its lens
better, the five lists differ more from each other, and the questions are better.

**Runs.** Product `claims`, where round 7 had its widest gap: `panel` 34.4 (best) and `routed5`
25.2 (worst). One run of each with Sonnet, Opus and Fable asking, all on the same day. One run per
cell is a look for large movement (5 or more of 40), not a measurement.

**Variety and keeping to the lens**, measured on the M1 and M2 panel runs with no new asking:
the share of merged questions that only one of the five askers raised, and how many of the 40
decisions were surfaced by exactly one asker's questions.

### Predictions

1. `panel` on claims: Opus and Fable land within 3 of Sonnet.
2. `routed5` on claims: Opus and Fable each gain at least 4 over Sonnet, because a stronger router
   picks lenses that cover the S group.
3. Variety: the share of questions raised by only one asker is higher for Opus and Fable than for
   Sonnet, by at least 5 percentage points.

## M1 results

Run on 2026-12-15. 30 of 30 runs complete, none failed. Spend $29.38 against the $40 cap.

| Arm | Decisions surfaced of 40 (five runs) | Mean | In the client's first 20 answers | Cost per run | Wall time | Words the client read |
|---|---|---|---|---|---|---|
| `one_sonnet` | 16, 20, 14, 22, 17 | 17.8 | 15.2 | $0.30 | 71 s | 589 |
| `one_opus` | 22, 22, 28, 22, 22 | 23.2 | 15.2 | $0.50 | 123 s | 1,044 |
| `one_fable` | 21, 22, 21, 23, 23 | 22.0 | 10.0 | $0.64 | 119 s | 1,258 |
| `panel_sonnet` | 28, 27, 30, 33, 30 | 29.6 | 19.8 | $0.79 | 247 s | 1,784 |
| `panel_opus` | 31, 35, 34, 35, 35 | 34.0 | 16.4 | $1.39 | 358 s | 2,404 |
| `panel_fable` | 30, 34, 33, 31, 30 | 31.6 | 15.8 | $2.24 | 338 s | 2,071 |

What the numbers say:

- **The panel beats one asker for every model**, by 11.8 (Sonnet), 10.8 (Opus) and 9.6 (Fable).
  The cheapest panel (Sonnet, 29.6 for $0.79) beats the best single asker (Opus, 23.2 for $0.50) by 6.4.
- **A stronger model helps, less than the panel does.** Opus over Sonnet is +5.4 as one asker and
  +4.4 as a panel. Fable is not above Opus in either shape (−1.2 and −2.4; the second is at the
  edge of what five runs can separate).
- **The stronger models ask more, not more per question.** One Sonnet asker wrote 20 first-round
  questions, Opus 32, Fable all 40 allowed. Sonnet's questions come out denser: in the client's
  first 20 answers the Sonnet panel surfaced 19.8 decisions, the Opus panel 16.4 and the Fable
  panel 15.8. If the client answers only 20 questions, the Sonnet panel is the best arm here.
- The client read 35% more words for the Opus panel than for the Sonnet panel.

| # | Prediction | Result |
|---|---|---|
| 1 | Single asker 22 / 24 / 26, order holds, steps at or under 3 | **Missed.** 17.8 / 23.2 / 22.0. Sonnet to Opus is 5.4, and Fable is under Opus. |
| 2 | Panel 32 / 33 / 34, steps under 2 | **Missed.** 29.6 / 34.0 / 31.6. Sonnet to Opus is 4.4. |
| 3 | Panel beats one asker by at least 6 for every model | **Held.** 11.8, 10.8, 9.6. |
| 4 | Best single asker at least 4 under the Sonnet panel | **Held**, 6.4 under. The best single asker was Opus, not Fable as expected. |
| 5 | Panel gain shrinks as the model gets stronger | **Direction held, size within noise.** 11.8, 10.8, 9.6. |
| 6 | `panel_fable` costs at least twice `panel_sonnet` | **Held.** $2.24 against $0.79. |

## M2 results

Run on 2026-12-15. Six of six runs complete. Spend $9.30. One run per cell: only a movement of 5
or more means anything.

| Arm on `claims` | Sonnet | Opus | Fable |
|---|---|---|---|
| `panel` (best arm of round 7) | 34 | 33 | 29 |
| `routed5` (worst arm of round 7) | 29 | 31 | 25 |
| Cost, `panel` / `routed5` | $0.90 / $0.93 | $1.48 / $1.51 | $2.31 / $2.10 |

No large movement upward. Opus is level with Sonnet on both arms. Fable is 5 and 4 lower, which a
single run cannot settle. The router did not improve with a stronger model: all three picked
lenses matching the words of the request (security and privacy, money and limits, roles and
handover) and none picked the lenses about running and changing the thing.

### Variety: do stronger askers keep to their lens and differ more?

Measured on the panel runs of M1 (five each) and M2 (one each), with no new asking.

| Measure | Sonnet | Opus | Fable |
|---|---|---|---|
| Raw questions written per asker (`signup`) | 16.2 | 26.7 | 34.6 |
| Share of an asker's raw questions with a close match in another asker's list (`signup` / `claims`) | 0.43 / 0.51 | 0.47 / 0.51 | 0.67 / 0.74 |
| Share of merged first-round questions raised by one asker only (`signup` / `claims`) | 0.37 / 0.34 | 0.17 / 0.30 | 0.07 / 0.10 |
| Share of merged first-round questions raised by four or five askers (`signup` / `claims`) | 0.34 / 0.46 | 0.29 / 0.45 | 0.53 / 0.60 |
| Decisions surfaced only by a one-asker question (`signup` / `claims`) | 5.8 / 5 | 2.8 / 2 | 1.0 / 0 |

The hypothesis is not supported on these measures. The stronger askers overlap more, not less.
Each one writes a longer list that reaches past its lens into the common ground, so five Fable
askers produce about 173 raw questions for 40 places where five Sonnet askers produce about 81.
The merge then keeps what several askers raised, and what only one lens saw falls out.

Limits of the variety measures. The second row matches questions by shared words, which is crude.
The last three rows depend on the merge, which the asking model itself does, so a stronger merger
may simply credit one question to more askers. The first two rows do not depend on the merge and
point the same way.

| # | Prediction | Result |
|---|---|---|
| 1 | `panel` on claims: Opus and Fable within 3 of Sonnet | **Held for Opus (−1), missed for Fable (−5).** One run each. |
| 2 | `routed5` on claims: Opus and Fable each gain at least 4 | **Missed.** +2 and −4. |
| 3 | Share of questions raised by one asker only is higher for Opus and Fable by at least 5 points | **Missed, reversed.** 0.37 for Sonnet, 0.17 for Opus, 0.07 for Fable on `signup`. |

## What this round does and does not show

It shows, for one product with five repeats, that the panel is worth more than the model step, and
that Opus asking surfaces about 4 to 5 more decisions than Sonnet asking at about 1.8 times the cost.

It does not show whether a stronger model would do better if told to stay inside its lens and
write a short list, or with a larger question limit. Both follow from the variety table and were
not tested; they are ideas formed after seeing the results. It does not show anything about builds:
no build was made from these records. The client and the marker are Opus, which may favour the
Opus asker. No further Opus or Fable runs are planned until the owner asks for them.
