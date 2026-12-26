---
id: HI1
title: Do models predict one person's answers to 37 questions for a small money service, and which inputs help?
status: held
held_for: owner confirms bank draft 3 and the answer mapping, writes the profile or drops that rung, and releases
after: HI0
cap_usd: 10
private: yes
models: sonnet and haiku predictors, each pinned by full model ID; sonnet marker for free-text answers; no opus, no fable
load: light
added_by: owner and a claude-code session, 2026-12-25
---

# HI1 as first written: superseded 2026-12-26, never run

Kept for the record. The owner decided the letter a model picks is not the goal; build fit is.
The live spec is `queue/tests/160-HI1.md`. The frontmatter above is no longer read by the queue.

Design: `queue/designs/HUMAN-INTENT-DESIGN.md`, section 10, step 2. Bank:
`queue/designs/HI1-QUESTION-BANK-DRAFT.md` (the owner freezes it by renaming it
`HI1-QUESTION-BANK.md`; forks the owner added are marked `(owner)`).

Changed 2026-12-25, before any run: the owner answered bank draft 1 aloud before any model guess
was made, and corrected the core description. The verbatim answers are saved in the private
folder. Consequences, all decided before any model call: the order in the runner notes is reversed
(answers first, then guesses; predictors never see the answers); the bank has a new core
description and forks 32 to 36, reported separately because their options were written after the
answers; the profile, if written, is written after answering and is labelled so. The predictions
below were committed before the owner answered and are left as written, with "31" read as the
31 original forks.

Changed again 2026-12-25, before any run: at the owner's request the bank was rewritten in plain
situations (draft 3, 37 questions, three parts) by a model that had read the owner's answers. Every
option list therefore postdates the answers, so this run is a **pilot** and its results are
labelled so. Nothing is reported separately for "forks 32 to 36" any more. Part A is not scored.
The counted test is other people answering the frozen bank (a later spec).

## Question

For a fresh project with no history, how often does a model pick the answer the person gives to
each design fork? Which inputs raise that: a short profile of how the person works, their decision
records from a different product, or some of their answers to the other forks?

## Arms

Rungs (what the predictor is given besides the core description and the fork):

- `bare`: nothing more.
- `profile`: plus the person's "how I work" profile, about fifteen standing preferences, written
  by the person before answering the bank.
- `records`: plus the digest of the person's decision records from a different product (the HI0
  digest; private). This is the carry-over rung.
- `half`: plus the person's answers to a random half of the other forks. Run after the person has
  answered; the answer to the fork being predicted is never shown.

Predictors: Sonnet and Haiku. Three repeats per fork, rung and model. Option order shuffled per
call with a recorded seed. A predictor may answer "other" in words.

## Baseline

`bare`. Also chance per fork, and the answer most models give at `bare` (the model default).

## Measures

- Agreement with the person's answer, per rung and model, with fork counts and a 95% interval.
- Agreement by kind of fork, and for `(owner)` forks against model-written forks.
- The forks where the person's answer differs from the model default: the list of "theirs".
- How many of the person's answers were "other", and how many of those any model matched.
- Minutes the person spent: editing the bank, writing the profile, answering. Spoken or typed.
- Cost and wall time.

## Repeats and money

About 37 questions x 4 rungs x 2 models x 3 repeats, a few thousand tokens each. Expected under $5.
Cap $10 through the ledger (`BENCH_EXP=HI1`, `BENCH_CAP=10`).

## Predictions

Written by the drafting session before any run. The owner may add their own before releasing.

1. `bare` agreement for Sonnet is between 40% and 60%, below HI0's 67.4%, because a fresh project
   gives the model less to go on.
2. `profile` adds at least 8 points over `bare` for Sonnet.
3. `records` adds less than `profile` does.
4. `half` gives the highest agreement of the four rungs.
5. Scope forks have the lowest agreement of the four main kinds.
6. Sonnet is above Haiku on every rung.
7. At least 8 of the 31 forks are "theirs": the person's answer differs from the model default.

## Stop rules

- Stop at the cap. Do not raise it.
- Stop if the bank changes after the first sealed guess; a changed bank is a new run.
- Stop if the person answers fewer than 24 forks.

## Evidence

The bank, the model guesses, the person's picks by letter, and all scores go in this repository
under `HI1-RESULTS.md` and a run folder: the owner decided on 2026-12-25 that answers on this
project are public. Private, totals only: the `records` digest, the profile text unless the owner
marks it public, and any free-text answer the owner does not mark public.

## Runner notes

- The person's answers already exist (private folder: the verbatim text and a mapping the owner
  must confirm before scoring). No predictor may be given either file or run where it can read
  them. Run `bare`, `profile` and `records`, then `half`.
- Do not show the person any model guess before the mapping is confirmed and every open answer is
  filled.
- Free-text answers: a marker maps each to an option or to "other"; the person confirms the
  mapping before scoring.
- Fork 31 is scored for models only; the person's answer to it was stated before the freeze.
- Predictors run in a temp directory outside this repository with only the text for their rung.
