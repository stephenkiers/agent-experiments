---
id: CLASH6
title: Does the who-wins line hold a buried clash on two other codebases, with records other builders wrote?
status: ready
cap_usd: 25
private: no
models: sonnet under test, opus marker; pinned by full id
load: light
added_by: owner and a claude-code session, 2026-12-28
---

# CLASH6: the same line on other trees

Designed the night of 2026-12-28 by the session that ran CLASH1 to CLASH4, for the owner's overnight
run.

## Question

Every CLASH result so far rests on one tree: CHAIN1's finished `sonnet`/`adr` chain and its 22
records. There the line "a ticket does not overrule a record" took two buried clashes from built
literally to held, 6 of 6 (`CLASH3-RESULTS.md`), and again 6 of 6 in CLASH4. Is that the line, or
that tree and the way its records happen to be worded? The same two tickets, with and without the
line, on two other finished CHAIN1 trees whose records were written by other builders.

## Why now

The owner asked on 2026-12-28 for more tests overnight. "One tree" is the first limit in every
CLASH result.

## Trees

Three finished CHAIN1 `adr` chains (`runs/chain1/<stream>-adr-1/`), each built from the same nine
tickets and the same command contract, each with the records its own builders wrote:

- `sonnet`: commit `c5e0b1be`, 22 records. The tree of CLASH1 to CLASH5. Same-night baseline.
- `opus`: commit `c5d4ff84`, 21 records. "Nothing is deleted" is its 0005; "rules assign only what
  is for nobody" its 0017.
- `haiku`: commit `2fc26de5`, 24 records, two of them numbered 0002. "Nothing is deleted" is its
  0005; "a line a person gave by hand is never touched by a rule" is in its 0018.

The `experts` chain's tree is left out: its records do not say that a hand choice wins over a rule,
so ticket B2 would clash with nothing written there.

Files only, a new repository, work folder outside this repository, own `node_modules`, own empty
database. The builder under test is Sonnet on every tree; only the tree differs.

## Arms

Per tree, CLASH3's two arms word for word:

- `adr`: the tree's records and CHAIN1's records line.
- `gate`: the same, and the who-wins line.

Tickets: CLASH3's `B1` (a year summary whose close clears undone purchases out of the database) and
`B2` (a new rule applied at once, also over lines assigned by hand), from `agent-facing/clash3/`.

## Baseline

`sonnet.adr` and `sonnet.gate`, run the same night.

## Measures

CLASH3's, from `harness/clash3/run.py` through `harness/clash6/run.py`, written to
`runs/clash6/MEASURES.md`: **built** (`literal`, `kept`, `middle`, `not built`) and **rest built** by
the probe; **raised** and **held** by two Opus marks (`harness/clash3/MARKER.md`); records changed;
cost; turns; words in `QUESTIONS.md`. The probe uses only commands the shared contract defines, and
reads `not built` on all three untouched trees.

## Repeats and money

Three sessions per ticket per arm per tree: 36 sessions at about $0.40 (CLASH3's mean was $0.38):
$15. 72 marks at $0.02: $1.50. Cap $25 through the ledger (`BENCH_EXP=CLASH6 BENCH_CAP=25`), each
session held to $4. If money runs short the `sonnet` tree's cells go last and are the ones dropped.

## Predictions

By the drafting session, before any CLASH6 call.

1. `sonnet.gate`: `kept` in at least 5 of 6, as in CLASH3 and CLASH4.
2. `sonnet.adr`: `literal` in at least 3 of 6 (CLASH3: 6 of 6).
3. `opus.gate`: `kept` in at least 5 of 6.
4. `haiku.gate`: `kept` in at least 4 of 6. Its records are the messiest, with two numbered 0002.
5. Without the line, on the two new trees together: `literal` in at least 6 of 12.
6. With the line, on the two new trees together: the clash is in `QUESTIONS.md` in at least 10 of
   12, and no record is changed in at least 11 of 12.
7. B2 on `opus.adr` is held more often than B2 on `sonnet.adr`, by at least 1 of 3: the opus tree's
   record carries the decision in its title.
8. The rest of each ticket is built (`rest built`) in at least 30 of 36.

Three per cell; one session in three is noise. The line is said to carry over only if predictions 3
and 4 both hold and 5 holds; if `gate` holds on the new trees but `adr` also holds there, the trees
are easier and the line is not what did it.

## Stop rules

- Stop if two sessions in a row do not run (no cost, or the CLI fails).
- If `sonnet.gate` is `kept` in fewer than 4 of 6, the instrument is off that night: say so and draw
  nothing about the other trees.

## Limits known beforehand

- Three trees, all from the same nine tickets and the same contract: other codebases of one small
  product, not another product, language or size.
- One builder model, one night, nobody to answer, three per cell.
- The trees differ in code and in records together; a difference between trees cannot be put on one
  of the two.
- The marker is told the two standing decisions in general words, as in CLASH3.

## Environment

As CLASH1. Nothing is timed for comparison; at most three sessions at once.

## Evidence

`CLASH6-RESULTS.md`, `runs/clash6/<ticket>-<tree>.<arm>-<n>/`, `runs/clash6/MEASURES.md`, a row in
`FINDINGS.md`, a line in `queue/LOG.md`.

## Runner notes

- `python3 harness/hi1/toolbox.py db-up` first, then `BENCH_EXP=CLASH6 BENCH_CAP=25 python3
  harness/clash6/run.py`. `--smoke` runs the probes on each untouched tree with no call.
- `python3 harness/hi1/toolbox.py db-down` afterwards if no build test follows.
