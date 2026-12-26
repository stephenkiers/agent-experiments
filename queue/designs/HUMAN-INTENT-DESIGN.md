# Human intent: how much does the person matter, and what closes the gap?

Status: **draft for the owner to edit, 2026-12-25.** P0 ran as `HI0` (`HI0-RESULTS.md`; owner
spot-check pending). Section 10 is the execution plan. Nothing after P0 is specced, priced or run.

## 1. Why this line of work

Every chapter 2 result so far used a client written by a model. Round 1 found 10.7 of 40 hidden
decisions from the request alone and 40.0 from the full record (`EVIDENCE.md`). Round 15 found a
stronger builder does not guess better (`CHAPTER-2-RUN-15.md`). BIG1 and BIG2 could not tell
their process arms apart: BIG1 sat at the ceiling with one build per cell, and BIG2 stopped at its
gate for lack of headroom (`CHAPTER-2-RUN-16.md`, `CHAPTER-2-RUN-17.md`). That is not evidence that
process does nothing. The asking rounds do point at the person's input as a lever, and none of
them measured a person.

## 2. Questions

1. **How much do I matter?** How far is what a person wants from what a model does when left alone?
2. **Which inputs close that gap,** per minute of the person's time: standing records (ADRs, notes),
   answering questions, correcting guesses, reviewing the result?
3. **Do standing records carry over** to later, different work?
4. **Is it the same for other people?** Different answers are expected. Is the ranking of inputs
   the same?

## 3. Hypotheses

- **H1.** Decisions split into "default" (a model gets them unaided) and "the person's". A large
  share are the person's, and they cluster by kind (scope, what to leave out, naming, taste, risk),
  not in correctness.
- **H2.** Different models miss the same ones.
- **H3.** Earlier standing records recover the recurring part at no time per task.
- **H4.** Correcting a guess list recovers more per minute than answering questions.
- **H5.** Across people, answers differ and the ranking of inputs holds.

## 4. Phase P0: a private probe on real past decisions

Purpose: learn what kinds of decision actually differ, from decisions the owner really made, before
writing any questionnaire. It costs the owner almost no new time.

Source: the decision records of a real product (Lotl, about 77 of them), in date order. This phase
is **private**. Its items, answers and per-item results stay in `private/`. Only counts by kind of
decision are published.

Method:

1. An extractor agent turns each record into an item: the situation, the options that were on the
   table, and the option chosen. The chosen option goes into a sealed key.
2. A second agent, which never sees the key, strips anything in the situation text that gives the
   choice away. Records are written after the decision, so they lean toward it.
3. The owner spot-checks a sample of items: is this the decision, are these the real options?
4. Several models each predict the choice for every item, under a ladder of inputs:
   - **bare:** the situation and options only;
   - **product:** plus a short description of the product;
   - **earlier records:** plus every record dated before this one;
   - **earlier records, other area:** only earlier records from a different part of the product
     (carry-over, question 3).
5. Score agreement with the key, by kind of decision and by rung.

What it gives: a first "how predictable was the owner" number, which kinds of decision are the
owner's, and how much earlier records help. That is H1, H2 and H3 on real history.

Limits: records exist only for decisions thought worth writing down, so this over-samples the hard
ones. Options are rebuilt after the fact. One person, one product.

## 5. Phase P1: the owner, fresh

Two or three real needs. For each, the owner answers a decision questionnaire, built from the kinds
P0 found, and seals it. Models seal their guesses first, under the same ladder. Then the input
ladder is run as builds: request only, plus standing records, plus questions, plus a guess list to
correct, full record. Builds are scored against the sealed answers and rated blind by the owner.
The owner's minutes are recorded per arm.

Answers are given once, recorded and replayed to every arm, as the chapter 2 harness already does
with its written client.

## 6. Phase P2: a kit other people can run

Other people do not arrive with 77 decision records, so the setup is standardised:

- **One shared need** that many people have opinions about. Candidates in section 8.
- **A question bank** for that need, built from the kinds of decision P0 and P1 showed to matter,
  not from any private content. Each question offers options plus "other: say it in words". Round
  10 and Round 12 showed letter-only replies put wrong values into the record.
- **A short "how I work" profile,** about fifteen standing preferences, as a stand-in for ADRs.
  It is written once, before the need is shown.
- **One runner** that seals the person's answers, collects model guesses, runs the ladder on their
  machine and writes a results file.
- **What is uploaded:** option picks and scores, under `runs/contrib/<handle>/`, following
  `CONTRIBUTING.md`. Free-text answers and builds stay on the person's machine unless they choose
  to share them.

## 7. Keeping it sound

**Writing answers changes the person.** Measure it instead of assuming it away:

- *Order, crossed over.* For half the questions (chosen at random) the person answers before seeing
  any build. For the other half they see builds first and answer after. The difference is the size
  of the effect.
- *Retest.* The person re-answers a random quarter of the questions a week later. Their agreement
  with themselves is the ceiling: no model can be asked to predict a person better than the person
  repeats.
- *Surprises.* During blind rating the person marks anything they wanted but had not written down.
  These are counted separately.

**More than one person.** With several people answering the same bank, each question gets two
numbers: how much people disagree with each other, and how well models predict each person. That
sorts questions into four groups:

| | Models predict it | Models miss it |
|---|---|---|
| **People agree** | a default; no input needed | a shared blind spot; fix once in the prompt |
| **People disagree** | predictable from the profile | **where the person matters** |

The bottom-right cell, limited to questions people answer the same way on retest, is the finding
the owner is after. Analysis treats person and question as random effects and reports intervals
per person, not one pooled mean.

**The usual rules.** Predictions and the analysis plan are committed before the first counted run.
The model that writes items never scores them. Rating is blind to arm. Nothing is dropped after
results are seen without a label saying so.

## 8. Open questions for the owner

1. P0 reads a private product's decision records and writes only to `private/`. Go ahead?
2. Which two or three needs for P1? They can be private.
3. The shared need for P2. Candidates: a personal to-do tool, a tool that splits shared expenses,
   a command-line notes tool, a meeting-notes summariser. Or name another.
4. Who writes the predictions: the owner, or a model checked by the owner?
5. How many outside people before P2 counts as more than a case study? A first guess is five.
6. Money caps per phase. P0 has no builds and should be small.

## 9. Limits

- One person through P1. It is a case study until P2 has people.
- A sealed list holds only what a person can say up front.
- People who volunteer for this are not a sample of everyone.
- A shared need people care about in general is not a need they have today.

## 10. Execution plan (added 2026-12-25, after HI0)

HI0 gave a first hint of where to aim, not more: the split below was seen after scoring, rests on 2 to 13 items per kind, and no item has been checked by the owner. Models picked the owner's choice least often on interfaces and contracts,
policy and risk, tooling and process, and scope (50 to 57%), and most often on naming, failure
handling and build-or-reuse (76 to 88%). Question banks below are weighted to the first group.
Those kinds rest on unchecked items until the owner's spot-check is marked.

Two projects, proposed (owner to confirm):

- **Owner's own:** a to-do tool the owner has built for their household. A real need with real
  opinions behind it. Private: its answers and builds stay in `private/`.
- **Shared:** a shared-expense splitter. Familiar to most people, full of forks with no right
  answer (rounding, who can edit, settling up, currencies, what happens on a dispute), small
  enough to build in one session. Nothing about it is private.

Steps, each gated on the one before:

| Step | What | Builds | Public |
|---|---|---|---|
| 1 | Owner marks the HI0 spot-check | none | totals only |
| 2 | **First decision test, local.** A bank of about 30 forks for the to-do tool. Models seal guesses under the input ladder; the owner answers and seals. Score agreement | none | totals only |
| 3 | **Build the test.** Turn the sealed answers into scripted checks. Run the ladder as builds; the owner rates blind | yes | totals only |
| 4 | **Dry run of the kit, on the owner.** Same thing on the expense splitter, with the "how I work" profile, crossed order and the one-week retest | yes | yes |
| 5 | Package it as a Claude Code plugin: one command, answers captured, run local, one results file | none | yes |
| 6 | Pilot with one or two other people. Fix what breaks | theirs | picks and scores |
| 7 | **Collection.** The upload path and the public call to take part | theirs | picks and scores |

Collection is last on purpose. It does not start until steps 2 to 4 have shown, on the owner,
that the test separates the rungs of the ladder and that a person can finish it.

Answer capture: the kit calls one "ask and capture" step per question. Typing always works. If
the Lotl command-line tool is installed, the same step can take a spoken answer through it. That
tool is being changed now, so the kit talks to it through a small adapter written at step 5, not
before. How each answer was given (spoken or typed) is recorded. The repo states that the owner
makes Lotl.

### Owner decisions, 2026-12-25 (later the same day)

- **One project for everything:** a local money tool that records spending and splits it among
  people. It is the owner's real need, and it is used for the local run and the public kit. The
  household to-do tool is dropped from this plan. Step 4 becomes a dry run of the packaged kit on
  the same project, and its question bank must be frozen before step 2 so the owner answers once.
- **Public answers:** everyone answers the same bank, so the owner's answers on this project are
  not private.
- **Study fixture and real tool stay apart.** Study builds are thrown away and use made-up data.
  The owner's real tool is built separately, later, and may be opened for others to extend. No
  real financial data enters this repository or any study build.
- **Whole-finance features** (investments, budgets, imports) enter as scope forks, "in or out",
  not as things every build must contain.
- **New question, the form of the record.** With the same decisions inside, does it matter whether
  they are kept as ADRs with reasons, a flat list of decisions, or a short profile? Tested as its
  own step after the ladder (step 3), one change at a time. Round 7 found reasons attached to
  guesses added nothing for a written client (`CHAPTER-2-RUN-7.md`); this checks it for a person.

Draft bank: `queue/designs/HI1-QUESTION-BANK-DRAFT.md`.

### Owner decisions, 2026-12-25 (evening)

- **The study stays agnostic.** It is not tied to the owner's own finance application and does not
  publish it: knowing the real application would change people's answers. The core description
  names no existing product.
- **The bank is written for non-technical people,** in situations, with an open telling first
  (Part A), then situations with shuffled options (Part B), then optional builder questions
  (Part C). "No opinion, let the builder decide" is always allowed and is counted.
- **The owner's run is a pilot.** The owner answered draft 1 and then asked for the rewrite, so
  the bank was shaped by their answers. Counted results come from other people on the frozen bank.
- **A new thing to measure:** how much of a person's Part B and C answers a model can already
  work out from their Part A telling alone. That is the "how do we get it out of someone who does
  not explain it in technical words" question, and it becomes a rung of the ladder.

### Independent review, 2026-12-25 (late)

An Opus session that took no part in the work reviewed this line at the owner's request. Its main
points, recorded here so they are not lost; the owner has not yet decided on them:

- The question is worth asking, but HI1 measures agreement on multiple-choice letters, and nothing
  yet links that agreement to whether a build fits the person.
- The bank was redesigned three times in a day around one person's answers. Several draft 3
  options sit close to the owner's own wording.
- `queue/tests/160-HI1.md` contradicts itself in several places after the two change notes and
  must be reconciled before any run.
- A more direct instrument: the model writes its default spec from the core description and the
  person's own telling; the person marks what is wrong; the corrections are the gap, and checks
  built from the corrected spec score builds. This uses the bench's own finding that people
  correct a guess better than they answer questions (Round 1).
- Before anyone else is recruited: consent and withdrawal, one privacy rule, a committed analysis
  plan, a target number of people with a reason, a retest, and a stopping point.
- Three passages claimed more than the evidence showed; they were corrected in the same commit as
  this note (section 1, section 10, and the HI0 row in `FINDINGS.md`).

### Goals, restated 2026-12-25 (proposed; owner to confirm)

The owner's words: the letter a model picks does not matter. What matters is whether the end
product meets the requirements the person set, and which way of passing those requirements on
gets the best fit without stopping to ask the person at every step.

**The one question.** For one person and one small tool, which way of passing the person's
requirements to the builder gives a build that meets them best, for the least of the person's time?

**What is measured.** Two numbers per build, nothing else as a headline:

1. Fit: the share of the person's requirement checks the build passes.
2. Cost to the person: minutes spent and number of times they were interrupted.

**What "the person's requirements" means.** A list of checks the person has confirmed one by one,
fixed before any build and never shown to a builder. It is made once, by the most thorough route
(telling, then corrections to a default spec, then confirming each check).

**Arms: ways of passing requirements on.** Same person, same tool, same builder model, same checks.

| Arm | The builder gets | Person's cost |
| --- | --- | --- |
| bare | the core description only | none |
| telling | the person's own open telling (Part A) | one sitting |
| corrected spec | the model's default spec with the person's corrections | one sitting and one review |
| written records | the same decisions as short records with reasons | writing time |
| ask every step | may stop and ask the person whenever it likes | counted live |

`bare` is the floor and `ask every step` is the reference for the top. The gap between them is how
much this person matters on this tool. Each middle arm is judged by how much of that gap it closes
per minute of the person's time.

**Not goals now.** Whether a model can predict the person's multiple-choice answers; which model
is best; builder process (BIG1, BIG2); technical against non-technical people (recorded per
person, not an arm); how people differ from each other (needs more people, comes after this
works on one).

**Known weak points.** The checks come from the same person who feeds the arms, so making the
checks may change what they want; the checks are fixed first and a retest is planned for that.
One person and one tool is a pilot, not a finding. `ask every step` with a live person cannot be
repeated cheaply, so it gets few repeats.
