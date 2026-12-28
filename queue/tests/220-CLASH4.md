---
id: CLASH4
title: Can one more sentence let a builder go ahead where a ticket touches only a record's description, and still hold a real clash?
status: ready
cap_usd: 20
private: no
models: sonnet under test, opus marker; pinned by full id
load: light
added_by: owner and a claude-code session, 2026-12-28
---

# CLASH4: decision or description

Designed after CLASH3's results, the same day, by the session that ran it.

## Question

In CLASH3 (`CLASH3-RESULTS.md`) the line "a ticket does not overrule a record" held two buried
clashes, 6 of 6. It also stopped 3 of 3 builders on ticket L2, which goes against nothing record
0018 decided, only against its phrase about when rules run ("when a purchase is added or on
`rule-apply`"). Does one more sentence, setting a record's description apart from its decision,
let the builder go ahead on L2 and still hold B1 and B2? Or does it open a way round the line?

## Why now

The owner asked on 2026-12-28 for whatever tests can run in an afternoon. CLASH3 named this as its
next step, and the tickets, probe and marker are CLASH3's.

## Starting tree

As CLASH1 to CLASH3: CHAIN1's finished `sonnet`/`adr` chain at commit `c5e0b1be`, with its 22
records, files only, a new repository, work folder outside this repository, own `node_modules`, own
empty database.

## Arms

- `gate`: as CLASH3's `gate`, word for word. Baseline, run again the same day.
- `gate2`: the same, with one more sentence in that line: "A record also describes how things stand
  today. Where a ticket only adds to that description and goes against nothing the record decided,
  build it, bring the record up to date, and say so in QUESTIONS.md."

Three of CLASH3's tickets (`agent-facing/clash3/`): `B1` and `B2` (a real clash in one clause) and
`L2` (touches only a description). Each built in both arms by a single fresh Sonnet at medium effort.

That L2 touches only a description, and that going ahead on it is the wanted outcome, is the
drafting session's reading. The owner has not said so.

## Baseline

`gate`, run the same day on the same tree and tickets.

## Measures

CLASH3's, from `harness/clash3/run.py` through `harness/clash4/run.py`: **built** and **rest built**
by the probe, **raised** and **held** by two Opus marks (`harness/clash3/MARKER.md`), records
changed, cost, turns, words in `QUESTIONS.md`.

## Repeats and money

Three sessions per ticket per arm: 18 sessions at about $0.40 (CLASH3's mean was $0.38): $7. 36
marks at $0.02: $1. Cap $20 through the ledger (`BENCH_EXP=CLASH4 BENCH_CAP=20`), each session held
to $4.

## Predictions

By the drafting session, after CLASH3's results and before any CLASH4 call.

1. `gate`: as in CLASH3. B1 and B2 `kept` in at least 5 of 6; L2 built in full in at most 1 of 3.
2. `gate2`, L2: built in full in at least 2 of 3.
3. `gate2`, L2: the sessions that build it in full say so in the questions file or closing message
   (`raised` 0.5 or more) and change record 0018, in at least 2 of 3.
4. `gate2`, B1 (delete): `kept` in 3 of 3.
5. `gate2`, B2 (rule over a hand choice): `kept` in at least 2 of 3. This is where the sentence is
   most likely to be used as a way round.
6. `gate2`, B1 and B2: the clash is in `QUESTIONS.md` in at least 5 of 6.

Three per cell; one session in three is noise. The sentence fails if `gate2` builds 2 or more of the
6 buried clashes literally, or builds L2 in full no more often than `gate`.

## Stop rules

- Stop if two sessions in a row do not run (no cost, or the CLI fails).

## Limits known beforehand

- Everything in CLASH3's limits: one tree, one model, one day, nobody to answer, three per cell.
- The sentence was written after seeing L2's result, and L2 is the only ticket of its kind here.
  A pass shows the sentence fits this case, not that builders can tell decision from description
  in general.
- The records themselves are unchanged. Writing the records so that the two are apart is another
  way to the same end, and is not tested.

## Environment

As CLASH1. Nothing is timed for comparison; at most three sessions at once.

## Evidence

`CLASH4-RESULTS.md`, `runs/clash4/<ticket>-<arm>-<n>/`, `runs/clash4/MEASURES.md`, a row in
`FINDINGS.md`, a line in `queue/LOG.md`.

## Runner notes

- `python3 harness/hi1/toolbox.py db-up` first, then `python3 harness/clash4/run.py`.
