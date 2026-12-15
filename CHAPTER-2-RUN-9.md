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

---

## Results

Run on 2026-12-15, after the text above was committed (`c75c3ca`). All 15 runs completed; none was
re-run or dropped. Runs 0266 to 0280. Spend: $16.25 of the $40 cap (the costs below also count the
stored panel calls each arm reused). Tables are printed by `harness/ch2/s1_report.py`.

### Per run

| Measure | Arm | r1 | r2 | r3 | r4 | r5 | Mean |
|---|---|---|---|---|---|---|---|
| Decisions surfaced (of 40) | `panelboth_ask` | 38 | 36 | 34 | 39 | 34 | 36.2 |
| | `story` | 24 | 28 | 29 | 24 | 26 | 26.2 |
| | `story_ask` | 25 | 28 | 31 | 25 | 30 | 27.8 |
| Surfaced or confirmed (upper bound) | `panelboth_ask` | 38 | 37 | 34 | 39 | 35 | 36.6 |
| | `story` | 38 | 39 | 39 | 36 | 38 | 38.0 |
| | `story_ask` | 39 | 39 | 39 | 37 | 39 | 38.6 |
| Words the client read | `panelboth_ask` | 4917 | 4553 | 5022 | 4908 | 4631 | 4806 |
| | `story` | 4826 | 4733 | 4781 | 4975 | 5040 | 4871 |
| | `story_ask` | 5077 | 5060 | 4870 | 5087 | 5403 | 5099 |
| Words the client wrote | `panelboth_ask` | 1845 | 2042 | 1832 | 2082 | 1901 | 1940 |
| | `story` | 1321 | 1234 | 1175 | 1080 | 1301 | 1222 |
| | `story_ask` | 1431 | 1443 | 1255 | 1140 | 1541 | 1362 |
| Cost ($) | `panelboth_ask` | 1.82 | 1.91 | 1.81 | 1.92 | 1.79 | 1.85 |
| | `story` | 1.92 | 1.98 | 2.08 | 1.97 | 2.06 | 2.00 |
| | `story_ask` | 2.22 | 2.28 | 2.35 | 2.25 | 2.38 | 2.30 |
| Seconds (sum over calls) | `panelboth_ask` | 452 | 469 | 453 | 494 | 438 | 461 |
| | `story` | 519 | 569 | 623 | 554 | 586 | 570 |
| | `story_ask` | 552 | 604 | 648 | 583 | 621 | 602 |

Paired differences in decisions surfaced: `story` minus `panelboth_ask` was -14, -8, -5, -15 and -8.
`story_ask` minus `story` was +1, 0, +2, +1 and +4.

### What happened

**On the main number the story lost by 10 of 40** (26.2 against 36.2), in every repeat. That is far
outside noise.

**Nearly all of that loss is right guesses, which this number cannot see.** The marker credits a
decision only when the client's reply states it. The story guessed many decisions correctly, the
client said "Fine.", and nothing was credited. Counting those as well, the story reached 38.0
against 36.6. That second number is an upper bound (a vague sentence on the right topic also earns
"Fine."), and the 1.4 difference is inside noise. So the honest reading is a range: the story ends
with somewhere between 26 and 38 of the 40 decisions right in the record, and the questions arm with
36 to 37. This round cannot say where in that range the story sits. A build from the story records,
scored by the hidden tests, would.

The decisions the story almost never surfaced but questions always did (A3, E4, C1, C9: 0 of 5 runs
against 5 of 5) are ones where the usual answer is what the client wants, so the story stated them
correctly. The decisions the story surfaced more often are edge cases a question round seldom
names (C3: 5 of 5 against 2 of 5).

**The client read the same amount.** 4,871 words against 4,806. The item limits were the same in
both arms by design, and a guess sentence is about as long as a question. The client wrote about a
third less (1,222 against 1,940 words), because most replies were "Fine.".

**The first proposal was corrected in 17 of its 39 sentences.** Round 1 of the story surfaced 16.2
decisions; round 1 of the questions surfaced 25.2 from 36 questions.

**The follow-up questions added 1.6** (27.8 against 26.2), inside noise, from 5.8 questions.

### Split by kind (means; decisions surfaced)

| Arm | Product behaviour (of 35) | Engineering (of 5) | Edge behaviour, "case" (of 17) | Plain (of 23) | Rarely reached by questions (of 7) |
|---|---|---|---|---|---|
| `panelboth_ask` | 31.4 | 4.8 | 14.2 | 22.0 | 4.8 |
| `story` | 21.6 | 4.6 | 9.2 | 17.0 | 4.8 |
| `story_ask` | 23.2 | 4.6 | 9.6 | 18.2 | 5.2 |

Classified as set out before the run: engineering is the record's "Structural" table, edge behaviour
is its "case" marking, and the seven rarely reached decisions were fixed from this morning's panel
runs. The engineering decisions were surfaced equally by both arms. The whole gap is in product
behaviour.

### By round (means)

| Arm | Round | Kind | Items | Corrected | Words read | Words written | New decisions |
|---|---|---|---|---|---|---|---|
| `panelboth_ask` | 1 | questions | 35.6 | | 1035 | 865 | 25.2 |
| | 2 | questions | 15.0 | | 749 | 480 | 4.4 |
| | 3 | questions, next two years | 8.0 | | 354 | 245 | 2.4 |
| | 4 | guess plan | 59.2 | 4.0 | 1583 | 183 | 2.6 |
| | 5 | names | 37.4 | 5.0 | 1085 | 168 | 1.6 |
| `story` | 1 | first proposal | 39.4 | 16.8 | 1157 | 543 | 16.2 |
| | 2 | next part | 15.0 | 4.8 | 603 | 179 | 4.6 |
| | 3 | next part, next two years | 8.0 | 1.6 | 302 | 74 | 1.2 |
| | 4 | rest of the walkthrough | 58.8 | 10.8 | 1780 | 326 | 3.2 |
| | 5 | rest of how it is built | 37.2 | 2.4 | 1028 | 101 | 1.0 |
| `story_ask` | 6 | questions | 5.8 | | 228 | 140 | 1.6 |

### Predictions

| # | Prediction | Result | Held? |
|---|---|---|---|
| 1 | `story` lands within 2 of `panelboth` on decisions surfaced | 26.2 against 36.2 | No on the main number. On surfaced or confirmed it is 38.0 against 36.6, within 2 |
| 2 | `story` surfaces more of the "whole feature nobody raised" and edge-behaviour decisions and fewer of the engineering ones | Rarely reached 4.8 against 4.8; edge 9.2 against 14.2; engineering 4.6 against 4.8 | No, on all three parts |
| 3 | The client reads fewer words in `story` | 4,871 against 4,806 | No: the same |
| 4 | `story_ask` gains at most 2 over `story` | +1.6 (one repeat +4) | Yes |
| 5 | `story` is more than 2 below `panelboth_ask` on the main number | -10.0 | Yes |
| 6 | On surfaced or confirmed, `story` is within 2 of `panelboth_ask` | +1.4 | Yes |
| 7 | The client writes fewer than half as many words in `story` | 63% as many | No |
| 8 | `story` does not surface more of the seven rarely reached decisions | 4.8 against 4.8 | Yes |

### Limits

- The main number undercounts any arm that states guesses, and the second number overcounts. The
  truth for `story` lies between 26 and 38 and this round does not place it.
- The client was never asked "what is missing?", because the strict simulator gives nothing to that
  question. A real reader of a story can answer it. This is the part of the owner's idea the bench
  could not test.
- The simulator read the proposal as numbered sentences and replied to each. Whether a person finds
  a story easier to react to than questions is not something a simulator's word count measures.
- The reading result follows from the design: both arms had the same item limits. A story arm with
  fewer, shorter rounds was not run.
- `story_ask` is the same five story runs with a round added, so its five results are not
  independent of `story`'s.
- One product, one writer prompt, five repeats, Sonnet writing. `panelboth_ask` and `story` share a
  stored first round per repeat, so they are paired, and the baseline's first two rounds were run
  four hours earlier the same day.
- The baseline's 36.2 is a count from the asking record. It is not the 35.0 that `panelboth` builds
  scored in round 4.
