# Chapter 2, round 9: a story to react to, instead of questions to answer

Written on 2026-12-15, before any run of this round.

## S1: does a story-first proposal surface as many decisions as the best question-based arm?

The owner finds it much easier to react to "here is what we are building and how it looks" than to
answer a list of questions. Every arm so far starts by putting questions to the client. This round
tests an arm that asks none: the client reads a proposal and corrects it.

**Question.** With the client and the marker held fixed, does a story-first proposal surface as many
of the 40 decisions as the best question-based arm, and what does it cost the client in reading?

**Setting.** Asking only: nothing is built. Product `signup`, strict client simulator, five repeats
of each arm, all on 2026-12-15. Sonnet writes every question and every proposal. Opus is used only
as the client simulator and the marker, as in every earlier round. Runner: `harness/ch2/s1.py`.

### The arms

| Arm | What the client is sent | Client rounds and item limits |
|---|---|---|
| `panelboth_ask` | Questions, then guesses: the five-lens panel's questions (two rounds), a round about the next two years, the plan as numbered guesses, then every invented name. This is the asking half of the `panelboth` build arm, unchanged. | 5 rounds: 40, 15, 8 questions; 60, 40 statements |
| `story` | No questions. The same panel writes the same questions, and one Sonnet writer answers each with its best guess and writes them up as a proposal. Part 1 is a walkthrough of the product as a person meets it; part 2, kept short, is how it is built. Every guess is stated as a decision already made, with invented names shown in place. | 5 rounds: 40, 15, 8, 60, 40 sentences |
| `story_ask` | `story`, then one round of at most ten questions about what the proposal could not state as a guess. | 6 rounds: as `story`, then 10 questions |

The five rounds of `story` mirror the five of `panelboth_ask`, with the same limit on items in each:

1. The panel's first-round questions (at most 40, merged) become the first proposal: walkthrough, then a short part on how it is built.
2. The panel reads the proposal and the client's corrections and writes follow-up questions (at most 15). The writer turns them into the next part of the proposal.
3. One asker writes at most 8 questions about the next two years. The writer turns them into the next part.
4. The rest of the walkthrough: every choice not yet put to the client, at most 60 sentences. This mirrors the guess plan.
5. The rest of "how it is built": every setting, added endpoint and response shape by its real name, at most 40 sentences. This mirrors the names step.

**Pairing.** Repeat *n* of every arm starts from the same stored panel run of this morning
(`panel_sonnet` repeat *n*, runs 0241, 0245, 0249, 0254 and 0259, made for round 8 on the same day
with the same prompts). `panelboth_ask` takes that run's questions and answers as its first two
rounds and adds the other three. `story` takes that run's 40 merged first-round questions, without
the answers. `story_ask` repeat *n* is `story` repeat *n* with one more round added, so the two
differ only by that round. The cost and time of the stored calls each arm reuses are added to its
totals.

**`story_ask` is a second change.** It is measured against `story`, not against the baseline.

### What "decisions surfaced" means here, and why the old 35.0 is not the baseline

`panelboth` scored a mean of 35.0 of 40 in round 4. That number came from tests run against builds,
and those builds all started from one stored panel transcript. This round builds nothing. Its score
is the marker's count of decisions the client's replies stated, as in round 8. The two numbers do
not measure the same thing, so the baseline is `panelboth_ask` as run today and the 35.0 is not used.

### The client simulator and the marker are unchanged

The simulator's system prompt and the marker's prompt are used as they are. The client reads the
proposal through the review prompt that the plan and names steps already use, with only the name of
the thing being read changed ("their plan as numbered statements" becomes "their proposal as
numbered sentences: ..."), which is what the names and worked-examples arms did before. The proposal
reaches the client as numbered sentences in story order, because the simulator replies item by item
and the marker marks item by item. The readable proposal is saved in each run as `proposal.md`.

Two things this cannot do, known before the run:

- **"What is missing?" is not asked.** The strict simulator is built to give nothing to an open
  "what have I missed?", so only "what is wrong?" is put to it, sentence by sentence. A real client
  reading a story can say "you never mentioned guests". This simulator cannot. The result is
  therefore a floor on what a story can surface, not an estimate of it.
- **A right guess scores nothing.** The marker counts a decision only when the client's reply states
  it. When the proposal guesses a decision correctly, the client says "Fine." and the marker gives
  no credit, although a builder would have it right. This counts against any arm that states
  guesses, and most against `story`. A second number is therefore reported for every arm:
  *surfaced or confirmed* adds the decisions that the marker says a sentence was about when the
  client's reply to it was "Fine.". It is an upper bound, because a vague sentence on the right topic
  also gets "Fine.". The first number stays the main one.

### Measures

Per run: decisions surfaced of 40, surfaced or confirmed, every row, cost, seconds (the sum over
calls), the words the client read and the words the client wrote.

The split by kind uses the decision record's own tables and columns, with no judgment:

- *Engineering*: the five decisions in the record's "Structural" table (S1 to S5). *Product
  behaviour*: the other 35.
- *Edge behaviour*: the 17 decisions the record marks "case" (the client gives them only when the
  situation is named). *Plain*: the other 23 (D6 has no such column and is counted as plain).
- *Rarely reached by questions*: the seven decisions that the five stored panel runs of this morning
  surfaced in at most one run of five: F3, A5, S2, S4, E7, C3 and C11. This stands in for "a whole
  feature nobody raised", which the record cannot classify by itself. The list was fixed before
  any run of this round.

Differences under about 2 of 40 are noise.

### Predictions

The owner's, recorded as written:

1. `story` lands within 2 of `panelboth` on decisions surfaced.
2. `story` surfaces more of the "whole feature nobody raised" and edge-behaviour decisions and fewer of the engineering ones.
3. The client reads fewer words in `story` than in `panelboth`.
4. `story_ask` gains at most 2 over `story`.

Added by the assistant running the round, also before any run:

5. On the main number `story` is more than 2 below `panelboth_ask`, because a right guess earns "Fine." and no credit. (This disagrees with prediction 1.)
6. On *surfaced or confirmed*, `story` is within 2 of `panelboth_ask`.
7. The client writes fewer than half as many words in `story` as in `panelboth_ask`.
8. `story` does not surface more of the seven rarely reached decisions than `panelboth_ask`: a story built from the panel's questions cannot mention what the panel never raised.

Wrong predictions are kept.
