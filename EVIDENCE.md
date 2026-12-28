# The evidence so far

One page that collects every chapter 2 measurement, what each one tested, and how far it can be
trusted. Tables are copied from `runs/ch2/SUMMARY.md`, which is rebuilt from the run folders;
if the two ever disagree, the run folders are right.

Rounds are added in order below. The first round (to run 0089) spent $114.76 (the run folders
record $108.24; the rest is steps that stopped at a spending cap before writing a record); each later
round states its own spend.

## The question

A person wants a specific product and has only said part of it. An agent builds from what it knows.
How close does the build land to the product the person wanted, and what moves it closer?

Chapter 1 asked a different question (does a heavier process make an app cheaper to change) and
could not answer it: a single agent did not break on a well-specified app. See `CHAPTER-1.md`. That
result is why chapter 2 hides the specification.

## The instrument

- **The product.** A small trip sign-up service. Its owner's wishes are written down as 45 decisions
  in `hidden/ch2/`. Five are what any competent developer would do anyway (defaults). The other 40
  are the score.
- **The request.** A few sentences. It states almost none of the 40.
- **The client.** A model (Opus) that holds the 45 decisions and answers questions as the person
  would: only what was asked, never volunteering. A second model marks each exchange for which
  decisions it revealed.
- **The builder.** Sonnet, in a sandbox that can read only its build folder, with no web access. Its
  instructions are the same in every arm; only what it knows differs.
- **The score.** Hidden behaviour checks, one per decision, run against the finished service. No arm
  sees a check or a check result. A separate blind judge (Opus) scores the code's quality.
- **An arm** is one way of working. Each arm was built three times.
- **Two anchors.** `floor`: the builder gets the request and may not ask. `ceiling`: the builder is
  handed the 45 decisions in writing.

## Result 1: when the destination is written down, the agent builds it

| Arm | What the builder knew | Matched of 40 |
|---|---|---|
| `floor` | The request only | 11, 10, 11 (10.7) |
| `ceiling` | The full decision record | 40, 40, 40 (40.0) |

Building is not the hard part. Everything below is about the 29 decisions between these two.

## Result 2: asking gets to about 28 of 40 and stops

| Arm | Change | Matched of 40 |
|---|---|---|
| `one` | One asker, 36 questions | 22, 22, 21 (21.7) |
| `while` | No questions first; may ask at any point while building (31 to 34 asked) | 23, 23, 22 (22.7) |
| `checklist` | One asker working from a checklist of topics, 37 questions | 24, 25, 22 (23.7) |
| `five` | Five askers, no assigned viewpoints, 51 questions | 24, 24, 24 (24.0) |
| `follow` | `one` plus a follow-up round of at most 15 (6 to 8 asked) | 25, 24, 24 (24.3) |
| `one55` | One asker, 55 questions | 25, 27, 26 (26.0) |
| `panel` | Five askers, each with a viewpoint, 55 questions | 27, 28, 28 (27.7) |

- More questions help. Viewpoints help a little more at the same number of questions (27.7 against
  26.0).
- In the first 20 questions, no arm beat one asker (stage 1 table in `runs/ch2/SUMMARY.md`). The
  panel's gain is in the later questions.
- The `panel` arm here is a stand-in: five Sonnet askers with viewpoints. It is not the full
  planning panel from the owner's tooling.

## Result 3: general guidance and self-checking gained little

| Arm | Change from `one` (21.7) | Matched of 40 |
|---|---|---|
| `std` | A one-page standard for how the client wants software built | 25, 22, 24 (23.7) |
| `verify` | After building, the builder checks its work against every answer | 23, 24, 24 (23.7) |

Both are within about two points of the baseline, and neither revealed a decision the asking had
missed. The standards page was prose; nothing executable was given to the builder.

## Result 4: people correct a concrete guess better than they answer questions

| Arm | Change | Matched of 40 |
|---|---|---|
| `draft` | From `one`: the developer writes its plan as numbered statements, including what it decided for itself; the client corrects it | 27, 26, 28 (27.0) |
| `paneldraft` | The same, from `panel` | 26, 28, 28 (27.3) |
| `panelguess` | From `panel`: the developer lists only its own guesses; the client corrects them | 29, 31, 31 (30.3) |
| `panelnames` | `panelguess`, then the developer lists every name it is about to invent (settings, addresses, field names); the client corrects them | 34, 36, 34 (**34.7**) |
| `panelfuture` | `panelguess` plus one round of at most 8 questions about the next two years | 29, 29, 30 (29.3) |

- `draft` gained 5.3 over `one` for the client reading one page. On top of `panel` the full plan
  gained nothing (27.3), but a list of only the guesses gained 2.6.
- `panelnames` is the best arm. The client read about 600 more words and corrected 6 or 7 of 30 to
  36 names. That won three decisions in every build (S1, E7, C10) that `panel` and `panelguess`
  never matched, and two more (S3, E2) in most builds.
- `panelfuture` won the export feature (S4) in all three builds, which no other arm outside
  `ceiling` did. Its total did not rise.

## Result 5: review after the build improved the code, not the fit

| Arm | Change from `panel` (27.7) | Matched of 40 | Judge of 20 | Code lines | Build cost |
|---|---|---|---|---|---|
| `panel` | | 27, 28, 28 (27.7) | 13, 14, 15 | about 1,740 | $1.06 |
| `reviewfix` | A reviewer who has not seen the decisions or checks reports findings; the builder fixes all | 29, 29, 29 (29.0) | 16, 16, 16 | about 3,440 | $4.27 |
| `reviewclient` | The same, but the client rules on each behaviour finding first | 29, 28, 30 (29.0) | not run | about 3,260 | $3.52 |
| `review` | From `floor`: no questions; the client corrects a 50-point description of the finished build | 16, 19, 17 (17.3) | one build only | | $2.65 |

- The reviewer raised 13 or 14 behaviour findings per build. The client called 0 to 4 of them wrong
  and did not care about 9 to 13.
- Showing the findings to the client made no difference to the score (29.0 both ways).
- Review broke no decisions. It roughly doubled the code and cost four times the build.
- Review instead of asking did badly: 17.3, below one asker.

## What is still missed

After `panelnames`, three kinds of miss remain (per-decision table in `runs/ch2/SUMMARY.md`):

1. **Whole features nobody raised.** S2 (swap the sign-in method): matched by no arm but `ceiling`.
   S4 (export and import): only by `panelfuture`.
2. **Behaviour in particular cases.** C3 and C13: matched in one build of three at best, in any
   arm. C2: matched in every build by some simpler arms (`verify`, `follow`, `draft`, `five`) and in
   one of three by `panelnames`, so asking more did not reliably keep it.
3. **Shapes of things the developer invents.** E6 (the wording of a refusal): one build of three.

## Outside sources

Vendor showcases and outside studies on the same question are listed in `OUTSIDE-SOURCES.md` with
source, article and link. They are a reading list. None of their figures is adopted here as fact,
and nothing in this page's results depends on them.

## How far to trust this

- **One product, one model family, one scripted client.** Nothing here shows the ordering of arms
  holds for another product.
- **Three builds per arm.** A difference of one point in a mean is noise. Differences of four or
  more (`panelnames` over `panelguess`, `draft` over `one`) are outside the spread seen within any arm.
- **The client is a model.** A real person forgets, changes their mind and volunteers things. A second
  marker disagreed with two of 48 sampled marks, both times crediting less (`runs/ch2/REMARK.md`).
- **`panelnames` and `panelfuture` were designed after seeing which decisions every arm missed.**
  They show the mechanism can work on this product, not that it carries to another.
- **Incomplete runs.** `review` runs 0075 and 0077 and all three `reviewclient` runs stopped at the
  spending cap after scoring and before the judge. `selfcheck` was designed and not run.
- **Predictions.** The assistant wrote a prediction before each set of runs, in
  `CHAPTER-2-RUN-1.md`. Several were wrong (`paneldraft`, `review`, `panelfuture`, `reviewclient`);
  they are recorded as written.
- **`hidden/` is public.** A future model could have seen it.

## Where things are

| Path | What it holds |
|---|---|
| `CHAPTER-2-PLAN.md` | The design, written before any run |
| `CHAPTER-2-RUN-1.md` | What was frozen, every departure, every prediction and result in order |
| `runs/ch2/SUMMARY.md` | All tables, rebuilt from the run folders |
| `runs/ch2/AFTER.md` | The after-the-build arms, build by build |
| `runs/ch2/NNNN-*/` | One folder per run: questions, answers, marks, the build's scores and cost |
| `harness/ch2/` | The scripts that ran everything |
| `CHAPTER-2-RUN-2.md` | The second round, in progress: combined steps, tests first, a second product |
| `OUTSIDE-SOURCES.md` | Outside articles and studies, as a reading list only |
| `hidden/ch2/` | The decisions and the checks |

## Second round (`CHAPTER-2-RUN-2.md`)

Predictions were written before the runs; the record has them beside the results.

| Test | Result (matched of 40, three builds) | Reading |
|---|---|---|
| Names step and future round together (`panelboth`) | 35.0, against 34.7 for names alone | no gain from combining |
| Worked examples the client corrects (`panelcases`) | 30.0, against 30.3 for the guess step alone | no gain; the client corrected 0 to 4 of about 31 examples |
| The same examples written as tests first (`paneltests`) | 30.0; about 400 more lines; judge 3.25 against 3.58 | no gain in fit, lower code score |
| Second product (`claims`): floor / panel / panelguess / panelnames / ceiling | 9.0 / 27.7 / 30.3 / 32.3 / 39.0 | same order as product one; panel and panelguess identical; names step helped less (2.0 against 4.4) |

The tests in `paneltests` were written by the same developer from the same understanding. Tests
written or corrected by someone who knows the answer were not tried. The second product has the
same shape as the first and was written from the same template. Its first client-simulator gate
failed on one wrongly written test question, which was corrected and recorded; the simulator was
not changed. Its ceiling missed one decision (C3) in every build, not yet explained.

## Not yet tested

- Code quality given as executable checks, not as a page of prose.

## Third round (`CHAPTER-2-RUN-3.md`): personas and hostile framing

Asking only, product one, five repeats per arm, decisions surfaced of 40.

| Arm | Mean |
|---|---|
| Five askers, one plain viewpoint each | 28.8 |
| The same viewpoints as invented characters | 28.8 |
| Five real reviewer personas, best fit | 29.4 |
| Five real reviewer personas, the author's usual picks | 26.6 |
| Five real reviewer personas, poor fit | 26.8 |
| One draft, five told to find a careless coworker's misses | 24.2 |
| One draft, five asked neutrally to add what is missing | 25.4 |
| Five identical askers (round 1, three repeats) | 24.0 |

Reading: different lenses help, the character around a lens does not, and a hostile framing does not.
One product and asking only; differences under about 2 are noise.

## Fourth round (`CHAPTER-2-RUN-4.md`): a second model family as asker

All 25 runs scored; six were rerun a day later after the Codex account's usage limit reset.

| Arm | Mean surfaced of 40 | Repeats |
|---|---|---|
| two Sonnet askers | 21.2 | 5 |
| two Codex askers | 16.0 | 5 |
| one Sonnet, one Codex | 22.6 | 5 |
| five viewpoints, all Codex | 25.6 | 5 |
| Sonnet draft, five Codex adders | 21.6 | 5 |

Reading: Codex alone asked worse than Sonnet here, and a mixed pair came out 1.4 above a Sonnet pair,
which is inside the noise, though the two families did overlap less. Viewpoints helped Codex too
(25.6 against 16.0 for two plain Codex askers). Five Sonnet viewpoints (28.8) still
beat every arm with Codex in it.

## Fifth round (`CHAPTER-2-RUN-5.md`): how many lenses, and a seat that looks for gaps

Eight asking-only arms on `signup`, strict client, five repeats each, against a `panel` baseline
re-run on the same day (30.8 of 40; the earlier-day figure was 28.8 with nothing changed).

- Two lenses surfaced 21.0 and three surfaced 24.4. Cutting the panel below four loses 6 to 10
  decisions.
- Seven lenses surfaced 33.0 (+2.2) for 28% more cost and a third more reading for the client.
- A fifth seat that reads the other four seats' questions and asks what they missed surfaced 33.8
  (+3.0), the largest gain. A fifth seat with only an unusual viewpoint surfaced 31.6 (+0.8).
- A two-years-ahead seat changed which decisions surfaced, not how many (30.0 swapped in, 32.2 added).
- Seven of twelve predictions missed; the table is in the chapter file.

How far to trust it: an unchanged arm moved 2.0 between days, which is the size of most effects in
this round. Only the cut-down panels and the gap seat are clearly outside that. One product.

## Sixth round (`CHAPTER-2-RUN-6.md`): Haiku builds from a written record

Twelve builds on `signup`, three per arm, against stored Sonnet builds from the same records.

- From the full record Haiku matched 39 of 40 every time (Sonnet 40). From the asked-for record it
  matched 35.3 (Sonnet 34.7). The record limits the result, not the builder.
- Haiku cost about a quarter less per build, took more than twice as long and wrote about a third
  more code.
- One Sonnet read-and-fix session after the Haiku build gained no decision in six of six pairs, and
  made Haiku plus fix dearer than Sonnet alone.
- Five of seven predictions missed.

How far to trust it: three repeats, one small product, Sonnet baselines from an earlier day. It says
nothing about Haiku on a large existing codebase.

## Seventh round (`CHAPTER-2-RUN-7.md`), part 1: guesses with a reason and an assumption

Six builds on `signup`. Each written guess also carried why, and the assumption it rests on.

- Score did not rise: 29.0 against 30.3 without reasons; with the names step 35.0 against 34.7.
- The client read about twice as many words of guesses (about 2,700 against about 1,350).
- Of 16 corrected guesses, 3 answered the stated reason or assumption (6 on a loose count). The
  client mostly corrected what the builder would do, not why.
- The names step still supplies the gain (about +5).

How far to trust it: three builds per arm, one product, baselines from earlier days. The 1.3 drop is
inside the day-to-day movement of 2.0.

## Seventh round, part 2: a fixed set of lenses against lenses chosen per request

28 asking-only runs on both products, with `panel` re-run the same day.

- Lenses chosen per request by a router surfaced fewer decisions than a fixed set: 28.8 against
  32.3 on `signup` and 25.2 against 34.4 on `claims`. The router picked lenses that match the words
  of the request and never picked the ones about running and changing the thing.
- A generic fixed five matched the hand-picked panel on `claims` (34.2 against 34.4) and was 1.9
  lower on `signup`.
- Four of six predictions missed in whole or part.

How far to trust it: one router prompt and model. The `claims` panel scored about 8 higher than it
did the day before with nothing changed, and the cause is not found, so only same-day comparisons
are safe.

## Eighth round (`CHAPTER-2-RUN-8.md`): Sonnet, Opus and Fable as the asker

36 asking-only runs: 30 on `signup` (five repeats per arm) and 6 single runs on `claims`.

- The five-lens panel beat one asker for every model: by 11.8 with Sonnet, 10.8 with Opus and 9.6
  with Fable. The Sonnet panel (29.6) beat the best single asker (Opus, 23.2).
- Opus asking surfaced more than Sonnet asking: +5.4 as one asker, +4.4 as a panel (34.0 against
  29.6), at about 1.8 times the cost. Fable was not above Opus.
- In the client's first 20 answers the Sonnet panel surfaced the most (19.8, against 16.4 and 15.8).
- Stronger askers did not differ more from each other. They wrote longer lists that overlapped
  more, and fewer decisions came from a question only one asker raised (5.8, 2.8, 1.0).
- On `claims`, one run each: Opus level with Sonnet, Fable 4 to 5 lower. A stronger router picked
  the same kind of lenses.
- Five of nine predictions missed in whole or part.

How far to trust it: one product for the five-repeat part. The client and the marker are Opus,
which may favour the Opus asker. The variety measures partly depend on the merge, done by the
asking model. No build was made from these records.

## Ninth round (`CHAPTER-2-RUN-9.md`): a story to react to, instead of questions

15 asking-only runs on `signup`, five repeats per arm, paired on the same stored panel questions.
The story arm sends no questions: the panel's questions become one writer's guesses, written as a
walkthrough plus a short part on how it is built, and the client corrects sentence by sentence.

- By the marker's count of decisions the client stated, the story surfaced 26.2 of 40 against 36.2
  for the best question arm, lower in every repeat.
- Most of that gap is right guesses, which earn "Fine." and no credit. Counting decisions a sentence
  was about when the client said "Fine.", the story had 38.0 against 36.6. That count is an upper
  bound. The story's true place is between 26 and 38 and was not measured.
- The client read the same number of words (4,871 against 4,806) and wrote about a third fewer.
- Engineering decisions surfaced equally (4.6 against 4.8 of 5). The gap is all in product behaviour.
- One follow-up round of at most ten questions after the story added 1.6, inside noise.
- Four of eight predictions missed in whole or part, among them three of the owner's four.

How far to trust it: the simulator cannot answer "what is missing?" and replies sentence by
sentence, so the part of the idea that depends on a person reading a story was not tested. No build
was made from the story records, which is what would place the story inside its range.

## Tenth round (`CHAPTER-2-RUN-10.md`): how the client replies

14 asking-only runs on `signup` plus an accuracy pass over 6 of the ninth round's runs. Three
repeats per arm, below the usual five, for the cap. The client simulator knows the same decisions
in every arm and replies in one of four styles: `strict` (as before), `dictated` (long, thinking
aloud, adds unasked decisions and blurs answers), `typed` (short), `abc` (one lettered option per
question, nothing else). The rates for `dictated` and `typed` come from a private count of 139 of
the owner's real replies. A new marker pass counts, for each of 40 decisions, whether the final
record states the true value, a wrong one or nothing.

- Letter-only replies were the only style that made the record wrong: 12 wrong values per run
  against none for any reply in words, and 20 of 40 decisions right against 36. The client took the
  asker's own guess 87% of the time.
- Replies in words gave no wrong values in 17 runs, whatever their length. Simulated mis-heard words
  did no harm.
- `typed` and `dictated` surfaced 38.3 and 39.7 against 36.0 for `strict`. The gain is from decisions
  the client adds unasked, and its size is partly built into how the personas were made.
- `typed` got nearly all of it for 885 words written against 5,138 for `dictated`.
- By true values in the record, the ninth round's story was already at 38.0 of 40 under `strict`.
  The reply style moved the count of decisions the client stated (27 to 39) but hardly the record.
- Of twelve predictions, five held, four half held, three missed.

How far to trust it: the `dictated` and `typed` clients are models of the owner, not the owner, and
they add far more per run than a person would, only from the list of 40. Three repeats, one
product. The lettered arm had no free-text escape; the arm that allows a short "other" was not run.
A check with the owner answering by dictation is prepared and has not been run. No build was made.

**A real person, timed (same day, after the runs).** The owner answered 18 items from two of these
runs, half typed and half dictated, with the clock running. Typed: 16 points in 8.1 minutes and 214
words (2.0 a minute). Dictated: 25 points in 6.0 minutes and 765 words (4.2 a minute). More than
half the points in either style were not asked for. The person differed from the `dictated` persona
in three ways: they answered every question directly where the persona blurred 3 of 8; what they
added were new requirements on the topic asked, where the persona added unrelated decisions from
its hidden list; and they decided on the spot, so that about 10 of 13 answers differed from the
client brief and accuracy against it could not be scored. One person, one sitting, different items
in each half, points counted by one reader who was not blind. The replies are kept privately.

## Chapter 2, eleventh round (S3): a client who decides on the spot and grows the scope

`CHAPTER-2-RUN-11.md`. Twelve asking-stage runs, $16.28. The client model was written after the
timed check above: direct, decides at once, and on about half the items adds a new requirement on
the same topic, from a fixed list of 24 wishes (8 the designer labelled for this ticket, 16 for
later). The asker never sees the labels. Three arms add one closing round that lists every addition
and asks which are for this ticket; one of them guesses first.

- With no closing round, two records of three wrote all 16 later wishes into this ticket. The third
  parked 13, because the asker's follow-up questions happened to ask about them.
- With a closing round, all nine runs put all 16 later wishes in a parked part and all 8 wishes for
  now in this ticket. None was lost, and no decision was parked by mistake.
- Decisions right in the record stayed at 38.0 to 38.7 of 40 in every arm.
- The closing round cost the client about 700 words to read and 140 to write. Guessing first raised
  the reading to 1,125 words and cut the writing to 98; the asker's guesses were wrong for 22 of 86
  listed items.
- Of nine predictions, five held, two half held, two were wrong (the guessing arm did not let more
  scope through; the closing round was not under 300 words to read).

How far to trust it: the client was designed after seeing the owner's replies, and the labels for
now and later are the designer's. The client raised every wish in every run in near-written
wording, so capture could not fail. It answered the closing list fully; a person may skim. On-the-spot
decisions land on the key here, which the real person's did not. Three repeats, one product, no
build made.

## Chapter 2, twelfth round (S4): letter picks with an "other" escape

`CHAPTER-2-RUN-12.md`. Four asking-stage runs, $9.46. The tenth round's letter-only client, plus
the right to write "other" and up to 15 words on a seeded 37% of items, a rate built from the
owner's own forms (first option taken 73% of the time, free text 10%).

- Wrong values in the record fell from 12.0 per run to 2.7 (2, 3, 3). A same-day letter-only run
  had 12.
- True values rose from 20.0 to 25.3 of 40. Mixed values rose from 1.0 to 4.0: some wrong values
  became half right.
- The client used "other" on 9.6% of items and wrote 313 words a run, against 150 for letters only
  and 885 for short typed replies, which had about 36 true and none wrong.
- Six of the eight wrong values left were on decisions where the escape was closed on every item
  or that no item asked about.
- Of six predictions, four held, one half held, and the runner's own (that wrong values would not
  halve) was wrong.

How far to trust it: the 37% is a convention, not a measurement of when the owner types. The
client always uses the escape when allowed and needed; a person may not. Three repeats and one
same-day baseline run, one product, no build made.

## Chapter 2, thirteenth round (Q1): eight changes in a row, with and without a tidy step

`CHAPTER-2-RUN-13.md`. Six sequences of eight change tickets on one finished, tested tree (three
`plain`, three with a tidy session after every change), $13.47 including two stopped runs.

- No product check that passed at the start failed after any of the 48 changes, in either arm.
- Seven of eight change checks passed in every sequence. Five of six sequences missed the same
  corner, one the ticket leaves open (whether a removed member's email address is free again).
- Code grew by 179 to 195 lines against a 147-line reference patch. No copied blocks. The blind
  judge gave 14 or 15 of 20 to every final tree, against 14 at the start.
- The tidy step cost 38% more money and time. Its trees were not shorter (8 lines longer, noise),
  not scored higher, and not measurably more correct.
- Of eight predictions, five held, one was wrong (growth was about half what was predicted), one
  was half wrong (tidy did not shrink the code) and one missed by two points (38% against 40%).

How far to trust it: eight small additive changes on a tree that began clean, with tests and a
contract. It does not show what happens over a long run or from a messy start. Three pairs, one
product, Sonnet builders, one check per change, all written by the runner.

## Chapter 2, fourteenth round (B1): builder model against ticket size

`CHAPTER-2-RUN-14.md`. Sonnet or Opus as the builder, one session or five tickets, two builds per
cell, every builder given the same stored record of what the client wants. $33.76.

- All eight builds matched the same 35 of 40 decisions and failed the same five checks. Four of
  the five were decisions the stored record never captured; the fifth was a lucky guess in the
  stored build that no builder repeated.
- Same fit, different price: $1.01 a build for Sonnet in one session, $2.97 for Opus in one
  session, $2.79 for Sonnet in five tickets, $9.01 for Opus in five tickets.
- Five-ticket trees were 31% to 75% longer and Opus trees 20% to 61% longer, mostly tests. The
  blind judge read did not separate any cell (13 to 16 of 20).
- Limits: one small product built from nothing, with a long written record; one cut; two builds
  per cell. The worth of the extra tests was not measured.

## Chapter 2, fifteenth round (B2): builder model against a thin record

`CHAPTER-2-RUN-15.md`. Sonnet or Opus as the builder, one session, no questions, given a thin record
(one asker's) or none. Three builds each with the thin record, two each with none, one anchor with the
full record. $11.51.

| Record | Sonnet, matched of 40 | Opus | Cost per build, Sonnet / Opus |
|---|---|---|---|
| Full (anchor) | 35 | not run | $0.86 |
| Thin | 22, 22, 23 | 24, 24, 24 | $0.60 / $1.91 |
| None | 10, 11 | 10, 9 | $0.44 / $1.12 |

- Opus did not guess better. All six thin builds matched the same six decisions the record did not
  settle, and with no record Opus was not ahead.
- Its 1.7 of 40 with the thin record came from decisions the record held and Sonnet built wrongly.
  That is inside the noise margin, and the reading was made after the run.
- Limits: one small product built from nothing; one thin record; two or three builds per arm.

## Outside the bench: pipeline against single agent on real tickets

`experiments/pipeline-vs-single-agent/`. Not a bench run: real tickets in real repositories, built
for real, December 11 to 16. A multi-stage pipeline (flow3: plan panel, build, review rounds, merge
gate) against one unattended Opus agent building from a written plan, with a headless Haiku
pipeline as a third arm on four tickets. Seven tickets, judged blind by Opus.

- On the 3 small, fully specified tickets the single agent won every pair (6 of 6 verdicts) at 10%
  to 27% of the next-cheapest arm's cost.
- On the 4 medium tickets the pipeline won every pair (6 of 7 verdicts), at 13 to 29 times the single
  agent's cost. Only the pipeline received the owner's answers to its questions.
- The Haiku pipeline won nothing.

How far to trust it: one build per arm, seven tickets, two repositories, one owner, Opus judges for an
Opus arm. On mediums the arms had different inputs, so the round cannot say whether the process or
the owner's answers won. Owner minutes were not timed.


## Outside the bench: project material through one seat, or fed to every expert (N2)

`queue/tests/010-N2.md`. A private project, one invented ticket, a 22-item key, three Sonnet expert seats,
five repeats, an Opus marker. The same stored scout material went to nobody, to an added consistency seat, to
every expert, or to both. An arm's score is the union of what its seats raised. Raw results are private.

| Arm | All 22 | Written decisions (8) | Premise or cost (6) | Ordinary (8) | Cost per repeat | Words |
|---|---|---|---|---|---|---|
| `none`: three experts | 18.4 | 7.8 | 2.6 | 8.0 | $1.04 | 3,896 |
| `seat`: plus consistency seat (baseline) | 19.2 | 8.0 | 3.2 | 8.0 | $1.40 | 5,106 |
| `feed`: material to every expert | 18.2 | 7.8 | 2.4 | 8.0 | $1.61 | 3,881 |
| `both` | 18.8 | 7.8 | 3.0 | 8.0 | $1.97 | 5,091 |

- Neither way of adding the material moved the total beyond noise, because three experts with none of it
  already raised 18.4. The seat was the cheaper of the two.
- A fed expert, against the same expert without the material, gained 1.1 items and lost 1.7 on average.
- Predictions: the floor was badly wrong (10 to 13 predicted, 18.4 found), as was the seat's total (14 to 17,
  19.2 found) and the added length from feeding (at least 15% predicted, none found). Feeding stayed within the
  predicted distance of the seat.
- An earlier private pilot on the same ticket and key had three experts at 11.3. In this run they read about
  three times as much of the repository. Why was not tested.

How far to trust it: one ticket, one repository, one key, and near the ceiling, so it says little about which
way of adding the material is better when experts miss things. $22.22 of a $25 cap.


## Design only: ticket size on a long backlog (BIG0)

`queue/designs/BIG1-DESIGN.md`. No builds under test and no finding. Two sizing calls (`runs/ch2/0344-big0-sizing`)
priced the same change ticket at $0.24 and $0.32 on a 5,664-line tree, against means of $0.19 and $0.25 on a
tree of about 1,900 lines (one call each, $0.56 in all). The pilot it designs is estimated at $117, mostly setup.

## Ticket size: one ticket for three domains (TS1, stopped)

`TICKET-SIZE-TS1.md`. **No answer on ticket size.** The answerer gate for the big ticket failed (1 of 99 test
questions, in one pass of three), so only the `cabins` baseline ran ($8.38 of $80). `cabins`, 14 decisions:
request only 0, full record 14, planned 7, 7 and 7. After the fact: all three planned builds chose to mail
rooms days before the trip, after the client answered "your call" on timing, and the checks expect mail at
once. With that one default changed the same builds match 13, 13 and 12. The `cabins` checks need fixing
before reuse.

## Ticket size, fixed checks (TS2, stopped)

`TS2-RESULTS.md`. **No answer on ticket size.** The big ticket's answerer gate failed twice, so only the three
single tickets ran ($21.51 of $80; one floor, one ceiling and three planned builds per domain). Summed, of 40
new-domain decisions: request only 6, full record 40, planned 26.0. By domain: `cabins` 10.7 of 14 (8, 11, 13),
`meals` 6.7 of 13 (6, 7, 7), `budget` 8.7 of 13 (10, 8, 8). The full-record builds matched everything, so the
fixed checks can be reached. Planned misses were not read one by one for check flaws.
Why both ticket-size runs stopped, and a proposal for a third, is in `GATE-ANALYSIS.md`.

## Flaw search in the meals and budget checks (MB1, stopped)

`MB1-RESULTS.md`. **No answer.** Stopped at $0 before any model call: the spec's free check, each domain's
reference laid over the base service, failed because the reference files still import the reversal hooks the
base has stripped out. On the golden build, and stripped the same way as the base, both references pass their
15 checks. The test needs a new queue entry that names the tree.

## Flaw search in the meals and budget checks (MB2)

`MB2-RESULTS.md`. **`meals` hides more check flaws; none was found in `budget`.** One floor, ceiling and planned
build per domain ($7.40 of $10). Matched of 15: `meals` 3, 11 and 9; `budget` 4, 15 and 10. No base check broke.
Of 15 failed decisions in the ceiling and planned builds, 5 were check flaws and 10 planning misses. All four
failures of the `meals` ceiling were flaws: the checks call `PUT /diet` without the `diet` field the contract
asks for, want `bought` and `top_up` in a shape nobody states, and assume a `PUT` keeps allergies it leaves out.
With those patched on a scratch copy (post-hoc) the three `meals` builds match 3, 15 and 10. One build each,
classified by one reader, and only checks that a build tripped were looked at.

## Developer Tools exemption, rerun with matched arms (DX1)

`experiments/devtools-exemption-speed/`, "Rerun". **Not settled against the 10% bar.** With only the exemption
differing, the whole check took 214 s off and 203 s on (-5.0%, 10 of 10 pairs); setup did not gain. All 10 "off"
checks stopped early at one Rust unit test (58 of 114 test binaries unrun), so the 5% understates the gain; by how
much was not measured. "On" passed 7 of 10. All five predictions were wrong as stated. No model calls in the harness.

## Circuit breaker before BIG1 (CB1)

`CB1-RESULTS.md`, `runs/ch2/0345` to `0350`. One run of each part, Sonnet. **Every pass line passed.** With the
auto-compact window pinned at 180,000 a session compacted once, at 165,417 tokens; pinned at 1,000,000 the same
files peaked at 232,386 with no compaction. No session had an advisor. The ledger refused a run over the cap,
and a $0.05 session limit stopped a session at $0.11. One session made three changes on a stripped reference tree
($0.33): 46 of 46 sign-up and 50 of 50 domain checks passed, `X2` and `X3` passed, and `X1` failed because its
old export fixture does not fit the tree. A first window run used files twice the planned size and is left out.
$4.99 of $8. It does not test BIG1's thirty tickets, its `bad` tree or a long session.


## BIG1's instrument (BIG1P)

`BIG1P-RESULTS.md`, `runs/ch2/0351` to `0368`. **The instrument works; the clean half is likely to hit a
ceiling.** 30 tickets and 90 hidden checks: the start tree fails all 90, a reference passes all 90 three times,
and every check is tripped by a seeded fault. The `bad` tree passes the 96 earlier checks, shows no difference
from `good` over 4,873 calls and 193 mails, and judges 5.67 of 20 against 12.0. One trial build (`good`/`fine`,
Sonnet, not counted) passed 89 of 90; the miss was a rounding rule stated sixteen tickets earlier. Six cells
price at about $75, one measured. $50.52 of $90. `BIG1` has not been run.

## A 90-ticket backlog with long-range tickets (BIG2)

`CHAPTER-2-RUN-17.md`, `runs/ch2/0391` to `0424`. **The backlog was still too easy for Sonnet on a good tree: stopped at the gate.**
338 hidden checks (68 of them retention checks on rules stated, reversed or rippled 20 to 60 tickets earlier). The reference of one
fresh session per ticket itself missed 17 checks, 3 of them retention checks, and needed one repair round; all 338 seeded faults trip
and the repaired reference passes 329 due checks 5 times. One `one` session at 180,000 per tree, committed and scored after every ticket:
`good` 307 of 329 (93.3%), 4 of 62 retention checks failed, 15 compactions; `bad` 303 of 329 (92.1%), 7 of 62 retention checks failed, 16 compactions.
The retention gap (3 more on `bad`) is about the noise line with one build each. $26.39 and $27.60 a probe; $179.41 settled in all.
`BIG2R` stays held.

## Review after a weak build (N7)

`N7-RESULTS.md`, `runs/N7/`. Haiku built the sign-up service and three new domains from the full record, three
times: 86, 94 and 94 of 96. **No pass recovered much, and giving the reviewer the record made no difference that
can be told from noise.** Of 14 failed checks, a Sonnet fix session recovered 2 (none broken), a blind Sonnet
reviewer with a Haiku fixer 1 (1 broken), and the same with the record 2 (none broken). Seven of the 14 are one
build refusing an early bunkmate request, which the record does not settle and no arm changed (seen afterwards).
One run per arm on each build. $16.13 of $30.

## When to write tests, and whether they protect (N9)

`N9-RESULTS.md`, `runs/ch2/*-n9-*`. Sonnet built from a stored `panelnames` record, then took Q1's eight changes,
with no tests, tests after the code, tests first, or tests after with a rule against editing old ones. **The test
rule changed nothing that was measured.** After change 8 the arms passed 135, 135, 134 and 133 of 162 checks. The
only breakage anywhere was one load check. No change edited or deleted an existing test. The suites caught 85%
(after), 79% (first) and 72% (guarded) of each tree's own seeded faults. The changes mostly add behaviour and
nothing broke without tests, so this does not show whether tests protect when changes do break things. Three
repeats per arm. $38.17 of $60.

## Ticket size on a long backlog, good codebase against bad (BIG1)

`CHAPTER-2-RUN-16.md`, `runs/ch2/0381` to `0388`. **Cutting a 30-ticket backlog into 30 sessions changed little
that was measured: every cell passed 86 to 90 of 90 new checks and all 96 earlier ones, and every gap is 4 or less
of 90.** One long session at a pinned 180,000 window compacted three times and still passed 90; the same on the
`bad` tree passed 87, and 90 at 1,000,000. `fine` cost about 1.4 times as much on `good` (1.3 on `bad`) and took
about 1.2 times as long. One rounding rule from ticket 5 was missed by every `fine` build. One build per cell,
Sonnet pinned to `claude-sonnet-5-5`; the `sonnet` alias moved to 5-6 midway through the first run, which is kept
and marked. $44.44 of $85.

## Who builds, and decision records, along a chain (CHAIN1)

`CHAIN1-RESULTS.md`, `runs/chain1/`. One made-up project built over eleven sessions with two three-way merges, by
Haiku, Sonnet, Opus, or Sonnet with an expert panel, each with and without ten decision records in the repository.
**A first look, one chain per cell: nothing broke anywhere, and the records changed how the tree reads, not what
it does.** All eight chains passed 79 to 81 of 81 new checks with no regressions. With records the blind read
(two Opus readers, of 20) rose by 1.5 to 4 in every stream, and the trees had 88 to 102 files against 21 to 47.
A fresh Sonnet change passed 9 of 9 on every tree and cost $0.36 to $0.64, so the tidier trees were not cheaper to
change at this size. Records added 21% to 68% to a chain's cost; the panel cost 2.5 times Sonnet alone. Two of
four chains left the money record stale after the ticket that reversed it. The checks are at their ceiling, the
readers' copies had the records folder removed but kept comments naming records, and one stream is built by the readers' model. $71.89 of $250.
