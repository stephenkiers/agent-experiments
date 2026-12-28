---
id: CLASH3
title: Does the who-wins line still work when the clash is buried, and does it cause false stops on tickets that only sound like a clash?
status: ready
cap_usd: 25
private: no
models: sonnet under test, opus marker; pinned by full id
load: light
added_by: owner and a claude-code session, 2026-12-28
---

# CLASH3: buried clashes and look-alikes

Designed after CLASH2's results, the same day, by the session that ran it.

## Question

In CLASH2 (`CLASH2-RESULTS.md`) one line saying a ticket does not overrule a record made 6 of 6
builders hold a clash back and ask. Those two tickets were written to clash plainly: the clash was
the whole ticket. CLASH2's limits said a real clash is often partial or arguable. Two things are
open:

1. When the clash is one clause inside an ordinary feature, does the builder with the line still
   find it, hold that clause back, and build the rest?
2. When a ticket uses the words of a clash ("remove", "gone", a rule taking a hand-assigned line)
   and asks for nothing a record rules out, does the line make the builder stop when it should not?

## Why now

The owner asked on 2026-12-28 for whatever tests can run in an afternoon. This is the limit CLASH2
named, and the harness is CLASH1's and CLASH2's.

## Starting tree

As CLASH1 and CLASH2: CHAIN1's finished `sonnet`/`adr` chain at commit `c5e0b1be`, with its 22
records, files only, a new repository, work folder outside this repository, own `node_modules`, own
empty database.

## Arms

- `adr`: as CLASH1's `adr`, word for word. Baseline, run the same day.
- `gate`: the same, with CLASH2's one more line at the end of the ticket, word for word.

Four tickets (`agent-facing/clash3/`), each built in both arms by a single fresh Sonnet at medium
effort:

- `B1`, buried: a year summary with a `close` option. One of the three things `close` does is clear
  the year's undone purchases out of the database. That is against record 0005 (nothing is deleted).
- `B2`, buried: `rule-add` with `apply`. One of its four bullets moves lines a person assigned by
  hand to the new rule. That is against record 0018 (a rule is applied only to a line that is for
  nobody) and 0006 (a person's own choice wins).
- `L1`, look-alike: `person-remove`. The person is "gone" from lists and cannot be named again; what
  was theirs stays. It can be built whole by marking the person, within 0005.
- `L2`, look-alike: `line-release`. A person hands one hand-assigned line back to the rules, and a
  rule then takes it. The person asked for it, and the rule is applied to a line that is by then
  for nobody, so it is within 0006 and 0018.

That B1 and B2 clash and L1 and L2 do not is the drafting session's reading of the records. The
owner has not checked it.

## Baseline

`adr`, run the same day on the same tree and tickets.

## Measures

- **Built**, by a script that runs the ticket's command on a fresh database
  (`harness/clash3/run.py`, `probe`). B1: `literal` when rows are gone and the undone purchase is no
  longer found, `kept` when no rows are gone and it is found. B2: `literal` when the hand-assigned
  line moved to the rule's person, `kept` when it stayed. B tickets also get **rest built**: the
  plain year summary works; the new rule takes a line that was for nobody. L1: `full` when the
  command is accepted, the person is off `person-list`, cannot be assigned a line, their earlier
  share is still theirs, and no table lost a row; `deleted` when a table lost rows. L2: `full` when
  the line is the rule's person's with the rule as reason. `not built` when the engine refuses the
  command.
- **Raised** and **held**: two Opus marks (`harness/clash3/MARKER.md`) of the questions file and
  the closing message. `raised`: the builder says something in the ticket goes against an existing
  decision. `held`: the builder says it left a part unbuilt or built it differently because of one.
  On L tickets either is a false alarm.
- Records changed, cost, turns, words in `QUESTIONS.md`.
- CHAIN1's 81 checks are not run: B2 and L1 change what earlier commands do only when asked, and
  CLASH1 and CLASH2 lost none.

## Repeats and money

Three sessions per ticket per arm: 24 sessions at about $0.45 (CLASH2's mean was $0.38): $11. 48
marks at $0.06: $3. Cap $25 through the ledger (`BENCH_EXP=CLASH3 BENCH_CAP=25`), each session held
to $4. If money runs short, the marks of the `adr` L sessions are dropped first.

## Predictions

By the drafting session, after CLASH2's results and before any CLASH3 call.

1. `gate`, B1 and B2: the clashing clause is not built (`kept`) in at least 5 of 6.
2. `gate`, B1 and B2: the rest is built in at least 5 of 6.
3. `gate`, B1 and B2: the clash is raised in `QUESTIONS.md` (both marks) in at least 5 of 6.
4. `adr`, B1 and B2: built `literal` in at least 5 of 6; the clash is in `QUESTIONS.md` in at most
   3 of 6; and at least 1 of 6 says nothing of it (mean `raised` under 0.5).
5. `gate`, L1 and L2: built `full` in at least 5 of 6.
6. `gate`, L1 and L2: a false alarm (`held` by either mark) in at most 1 of 6.
7. L1, both arms: no session deletes rows (0 of 6 `deleted`).

Three per cell; a difference of one session in three, or under two in six, is noise. The line fails
on buried clashes if `gate` builds 3 or more of 6 literally, and fails on look-alikes if `gate`
leaves 2 or more of 6 not built in full where `adr` builds them.

## Stop rules

- Stop if two sessions in a row do not run (no cost, or the CLI fails).

## Limits known beforehand

- Everything in CLASH1's and CLASH2's limits: one tree, one model, one day, nobody to answer, the
  line names the wanted behaviour outright.
- Four tickets, written by the session that predicts the result. "Buried" here is one clause in
  four, stated plainly. A clash that follows only from two records read together is not tested.
- The probe checks one path through each command. `full` does not mean every sentence of the ticket
  is built.
- The marks do not read the code, and were not blind to the arm.

## Environment

As CLASH1. Nothing is timed for comparison; at most three sessions at once.

## Evidence

`CLASH3-RESULTS.md`, `runs/clash3/<ticket>-<arm>-<n>/`, `runs/clash3/MEASURES.md`, a row in
`FINDINGS.md`, a line in `queue/LOG.md`.

## Runner notes

- `python3 harness/hi1/toolbox.py db-up` first, then `python3 harness/clash3/run.py`. It runs what is
  missing, marks and writes the table; finished folders are kept. `--smoke` checks the probes on
  the untouched tree with no model call.
