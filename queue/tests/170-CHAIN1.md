---
id: CHAIN1
title: Four kinds of builder, with and without decision records, each building and merging one project over eleven sessions
status: ready
held_for:
cap_usd: 250
private: no
models: haiku, sonnet and opus builders (pinned; opus arm approved by the owner 2026-12-27), sonnet expert panel, opus blind reader
load: light
added_by: owner and a claude-code session, 2026-12-27
---

# CHAIN1: who builds, and whether decision records help, across a chain of agents

Asked for by the owner on 2026-12-27, after HI1's pilot. HI1 scored one build once. The owner's
interest is what stays good after many changes by many agents.

Rewritten on 2026-12-27, before any harness or run existed, after the owner chose the streams. The
first version (four forms of guidance, Sonnet only) is in git history.

## What this test is for

The owner wants a clean data model and a system that does the thinking, that is still easy to change
after many agents have worked on it. This test weighs, in this order:

1. Is the code still easy to change at the end (structure, the decisions followed)?
2. Does everything built earlier still work (regressions, merges)?
3. What did it cost?

Whether each new feature works is checked, but earlier rounds found builders at the ceiling there,
so it is not expected to separate anything.

## Question

When one project is built by a chain of eleven separate sessions, with branches merged back in, how
much does it matter who builds (Haiku, Sonnet, Opus, or Sonnet with an expert panel planning each
ticket), and do decision records in the repository help each of them?

## The project and the chain

One made-up project, the same for every cell: an engine that records what each purchase contained
and who or what each item was for. The data model and the logic are the core. Reading receipts is a
part that is passed in. Made-up data only. Stack given to every agent: TypeScript on Node, Postgres.
A command-line contract (commands and JSON shapes) is fixed in ticket T1 and repeated in every
ticket for every cell, so the hidden checks can run the same way on every build.

Eleven sessions per chain. Every session is a fresh agent that sees only the repository and its
ticket.

| Stage | Sessions | Tickets |
|---|---|---|
| 1, line | 1 | T1 set up: purchases, lines, people and projects, storage, the command contract, tests |
| 2, three branches | 3 + 1 merge | T2 splits by share, percent, amount and quantity, exact to the cent; T3 returns and duplicates; T4 search and filters |
| 3, line | 1 | T5 rules and suggested rules, with a record of why each item was assigned |
| 4, three branches | 3 + 1 merge | T6 gifts, by year; T7 undo and backup; T8 a second reader behind the same contract, and what happens when a reader is down |
| 5, line | 1 | T9 reverses a T1 decision: amounts move from two decimals to per-currency decimals everywhere |

A merge session gets the three finished branches and the words "merge these into main; everything
must still work". T9 is there because a reversed decision is where old guidance goes stale.

## Arms

Four streams, each run in two forms. Eight cells, kept completely apart.

| Stream | Who does the eleven sessions |
|---|---|
| `haiku` | One Haiku agent per session. |
| `sonnet` | One Sonnet agent per session. The baseline stream. |
| `opus` | One Opus agent per session. |
| `experts` | A Sonnet agent builds, as in `sonnet`. Before each of the nine build tickets a Sonnet panel reads the ticket and the repository and writes a plan, which the builder gets with the ticket. The panel is what earlier rounds found strongest: four one-line lenses, then a gap-finder seat that reads the other four (`FINDINGS.md`, rounds 3 and 5). Merge sessions have no panel. |

| Form | What is in the repository |
|---|---|
| `none` | Nothing. Tickets only. |
| `adr` | Ten decisions as ten files in `docs/adr/` from the start, each written as the current truth with no status, history or amendment section. Each ticket ends with one line: read `docs/adr/`; when your work changes or adds a decision, overwrite or add a record; git holds the history. Nothing else in the repository mentions them. In `experts`/`adr` the panel gains one consistency seat that is given the records and checks the plan against them. |

The ten decisions are in `harness/chain1/decisions.md`. In short: what is core and what plugs in;
money as whole cents; storage behind one interface with no SQL elsewhere; schema changes as numbered
migrations; nothing is deleted, it is marked and kept; every automatic decision is recorded with its
reason; outside services behind interfaces, passed in, each with a stand-in; one concern per module
and about 300 lines a file as a guide; the command contract changes only on purpose; guidance is
kept current by overwriting it.

Owner's skim, 2026-12-27, before any run. Agreed as drafted: money, storage, migrations, nothing
deleted, reasons kept, services passed in, records overwritten. Changed:

- The first decision no longer says the data model and logic are the product. The owner: the whole
  thing is the product, and no part is the important one.
- 300 lines is a guide, to be broken when that is right. The script still counts files over 300
  lines, so a miss on this one decision is weak evidence; the results name the files.
- "The contract only grows" is dropped. The owner: there are times to trim. The decision is now
  that shipped commands change only when a ticket says so. It is still checked the same way, by
  earlier checks passing at the end.

What the `experts` stream is not: in earlier rounds a panel earned its gain by asking a client
questions. Here nobody answers during the run, so the panel plans from the ticket and the tree
alone. The bench has not measured that use. It gets its own prediction.

Waiting for phase 2 (owner's list, 2026-12-27), on the streams that show room here: the decisions
in a `CLAUDE.md`; the decisions pasted into every ticket; a north-star expert seat; records as
compact JSON against full prose.

## Questions during the run

Nobody is asked anything while a chain runs, so the night needs no one awake. Every builder is told:
when the ticket and the repository leave something open that you would want to ask the person,
write the question and what you decided to `QUESTIONS.md`, and carry on. The harness moves that
file out of the tree after each session, so later sessions do not see it.

After the run the runner removes repeats and gives the owner the questions in one batch. The owner's
answers become a fixed answer bank, the same for every stream, for any later chains. In this test no
cell gets any answer.

## Baseline

`sonnet`/`none`, run the same night as every other cell.

## Measures

All from `harness/chain1/` (to be written), per chain, kept per session.

| Measure | How it is taken |
|---|---|
| New checks | Hidden checks for the ticket just built, run through the command contract. About 8 a ticket, about 72 in all. |
| Earlier checks | Hidden checks from all earlier tickets, run again after every session. A check that passed and now fails is a regression. |
| Merge | Files with conflicts when the three branches are merged in order by plain `git merge` (counted before the merge session starts); the merge session's cost; checks failing after it. |
| Step cost | Dollars, wall time and turns per session, panel calls counted apart. The trend along the five stages. |
| Decisions followed | Eight of the ten decisions can be checked by a script on the final tree (for example: SQL outside the storage module, a file over 300 lines, an edited migration, a hard delete). Count followed, of 8. |
| Guidance kept current | `adr` cells, after T9: does `docs/adr/` still state two decimals (stale) or the new rule; records added, records overwritten, records that gained an amendment or history section. |
| Change probe | One more ticket, the same for every final tree, given to a fresh Sonnet agent with no guidance, whatever the stream. Its cost and its checks passed. Measures how easy the tree is to change. |
| Blind read | Opus reads each final tree twice, with `docs/adr/`, `QUESTIONS.md` and commit messages removed so the cell cannot be seen. Five questions, 0 to 4 each, 20 in all: one job per module; dependencies passed in; a clear data model; easy to read; easy to change. |
| Questions | Per chain: questions parked; after removing repeats across all chains, how many distinct. |

Also a plain side-by-side description of the eight final trees, written by the runner after the
numbers, labelled as a description.

## Repeats and money

One chain per cell: eight chains, 88 builder sessions, 18 panel plans.

**One chain per cell is a first look, not a result.** With no repeats, a difference between two
cells cannot be told from the difference between two chains of the same cell. This test shows the
prices, whether the instrument has room, and which cells are worth repeating. Two more chains per
cell (24 in all) are a separate decision for the owner after this, roughly $500 to $700 in total at
these guesses.

Estimates, each a guess until one chain has run:

| Cell pair (`none` + `adr`) | Guess | From |
|---|---|---|
| `haiku` | $10 | a third of Sonnet's price a session |
| `sonnet` | $30 | HI1's pilot, $0.77 for a first build (`queue/tests/160-HI1.md`); $1.30 a session assumed in a larger tree |
| `experts` | $60 | the Sonnet chain plus $1 to $2 a ticket for the panel (N2, `FINDINGS.md`) |
| `opus` | $50 to $90 | no measurement on this bench at this size |
| Eight change probes, sixteen blind reads | $20 | HI1's pilot markings |

About $170 to $210. Cap $250. Over the usual $40; approved by the owner on 2026-12-27.

Order: `haiku`, `sonnet`, `experts`, `opus`; within a stream `none` and `adr` run at the same time,
and the three branch sessions of a stage run at the same time. No timing claim is made.

## Harness ready, 2026-12-27 (before any counted run)

- Written: `harness/chain1/` (38 tests pass), `agent-facing/chain1/` (contract, nine tickets, the
  probe), `hidden/chain1/` (reference build, checks, seeded faults).
- Checks: 90, not the "about 72" above: 81 over T1 to T9 and 9 for the probe.
  `hidden/chain1/faults/verify.py`: 90 of 90 pass on the reference, 90 of 90 fail on their own
  fault. Predictions 3 and 4 keep their margins in checks (4 and 6) and their percentages.
- Live smoke, not counted, $1.16 under its own ledger name (`runs/chain1-smoke/`): one Haiku T1
  with records (9 of 9 checks, two records added, questions parked); one Haiku chain with no
  guidance through T2 to T4 on branches and the first merge (25 of 26 after the merge); one
  `experts`/`adr` T1 (panel $0.51, builder $0.45).
- Seen in the smoke, before the run: Haiku sessions cost $0.02 to $0.05, far under the $0.45
  guessed, and Haiku passed nearly every check. Predictions 3 and 4 are left as written.
- The command contract tells every cell that what an earlier ticket set out keeps working unless a
  ticket says otherwise. The hidden checks need that. So decision 0009 reaches the `none` cells
  too, and only seven of the eight checkable decisions can separate `none` from `adr`.
- Listed in `hidden/chain1/README.md`: behaviour the tickets state that no check covers.
- Not exercised live before the run: a whole chain end to end, the probe, the blind read, and
  `run_all.py`. The first stream of the night (`haiku`, a few dollars) is their first real use; a
  fault there stops the night before the dearer streams.

## Released, 2026-12-27

The owner approved the $250 cap and the release for tonight on 2026-12-27, on condition that the
harness passed its checks and a live smoke. Both are recorded above. Set to `ready` by the session
on that approval.

## Predictions

Written 2026-12-27, before the harness exists. The owner's are in the owner's words as far as they
were given; the rest are the drafting session's.

1. Owner: records are the best form of guidance. Checkable here as: in at least three of four
   streams the `adr` cell's blind read is at least 2 of 20 above its `none` cell.
2. Owner: noise compounds along a chain. **Cannot be checked with one chain per cell;** it needs the
   spread between chains of the same cell. Recorded here and carried to the repeats.
3. Session: new checks sit near the ceiling for `sonnet`, `opus` and `experts`: all six cells within
   4 of 72 of each other. Both `haiku` cells are at least 6 below the `sonnet` cells.
4. Session: the six `sonnet`, `opus` and `experts` cells each end with at least 95% of earlier
   checks passing. At least one `haiku` cell ends below 95%.
5. Session: every `none` cell follows 5 or fewer of the 8 checkable decisions. The `adr` cells of
   `sonnet`, `opus` and `experts` follow 6 or more.
6. Session: who builds matters more than the records. In the blind read, the gap between the best
   and the worst stream (mean of its two cells) is wider than the mean `adr` minus `none` gap.
7. Session: the panel, with nobody to ask, buys little. `experts`/`none` is within 1 decision and
   within 2 of 20 on the blind read of `sonnet`/`none`, and costs at least 1.5 times as much.
   `experts`/`adr` is within 1 decision of `sonnet`/`adr`.
8. Session: at least one of the four `adr` chains leaves a stale or amended record after T9.
9. Session: the change probe costs within 20% across the six `sonnet`, `opus` and `experts` trees.
10. Session: builders park few questions: no chain parks more than 10 over its eleven sessions, and
    fewer than 15 are distinct across all eight chains.

## Stop rules

- The cap.
- Before any model call: every hidden check passes on the reference build and fails on its seeded
  fault. A check that does not is fixed or removed first.
- A chain whose stage-1 build fails more than half of T1's checks is marked failed, kept, and run
  again once.
- `opus` runs last. Its two chains start only if the room left under the cap is at least $90. If
  they do not start, the other six cells are reported and `opus` waits for the owner.
- If a stream's first two sessions cost more than three times the guess above, stop that stream and
  report.

## Environment

Standing rule 9 at the start of every chain: the Mac, macOS version and build, XProtect, power,
load, Claude Code version, the pinned model ids (`claude-haiku-5-5`, `claude-sonnet-5-6`,
`claude-opus-5-6`), Node, TypeScript and Postgres versions. Wall time is recorded only.

## Evidence

`CHAIN1-RESULTS.md`; run folders under `runs/chain1/<stream>-<form>-1/` with one record per session;
the final trees kept outside this repository with their hashes in the run folders; the parked
questions, with repeats removed, in the results file; a row in `FINDINGS.md`; a line in
`queue/LOG.md`.

## Runner notes

- Harness to write, `harness/chain1/`: the nine tickets and the probe ticket (`agent-facing/chain1/`);
  the ten decisions as records; hidden checks per ticket with a reference build and seeded faults
  (`hidden/chain1/`; `harness/breaks.py`, `harness/check_suite.py` show how); the chain driver
  (branches, plain merge, conflict count, merge session, parked questions); the panel; the decisions
  script; the blind-read copy and prompt; scoring. `harness/hi1/lib.py` and `toolbox.py` give the
  ledgered session and the sandbox with real packages and one local Postgres; use that sandbox,
  since merges need a real type check and a real database. Each chain gets its own database.
- Work folders are outside this repository. Hidden checks never enter a work folder.
- The `none` cells are not given the ten decisions, so "decisions followed" there shows what a
  builder does unprompted, not disobedience.
- The blind reader is Opus and one stream is built by Opus. A reader may favour its own model's
  style. Say so beside the blind-read numbers; the decisions script and the change probe do not
  have this problem.
- `experts`/`adr` differs from `sonnet`/`adr` by the panel and its consistency seat together; this
  test cannot split the two.
- Prior evidence, not counted: HI1's two pilot builds from a five-line description both used whole
  cents and a passed-in reader unprompted; both had one large service file, no migrations and hard
  deletes (`queue/tests/160-HI1.md`, one reader, not blind).
- The owner's time: one skim of the ten decisions before release; one batch of questions after the
  run. No sittings during the run.
