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
