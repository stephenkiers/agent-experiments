---
id: CHAIN1
title: Which standing guidance keeps code maintainable when eleven agents build and merge one project in turn
status: held
held_for: owner approval of the cap (over the usual $40) and of the guidance text; the harness is not written yet
cap_usd: 240
private: no
models: sonnet builders (pinned), opus blind reader
load: light
added_by: owner and a claude-code session, 2026-12-27
---

# CHAIN1: guidance that lasts across a chain of agents

Asked for by the owner on 2026-12-27, after HI1's pilot. HI1 scored one build once. The owner's
interest is what stays good after many changes by many agents, and which way of writing guidance
down keeps it good.

## Question

When one project is built by a chain of separate agents, with branches merged back in, does standing
guidance keep the code maintainable, and which form of it works best: a `CLAUDE.md`, decision
records in the repository, or the same text in every ticket? The owner would write guidance for
their own projects in the form that wins.

## The project and the chain

One made-up project, the same for every arm: an engine that records what each purchase contained and
who or what each item was for. The data model and the logic are the core. Reading receipts is a
part that is passed in. Stack given to every agent: TypeScript on Node, Postgres. A command-line
contract (commands and JSON shapes) is fixed in ticket T1 and repeated in every ticket for every
arm, so the hidden checks can run the same way on every build.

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

Every guided arm carries the same ten decisions, word for word where the form allows. Only where the
words live differs.

| Arm | What is different from the baseline |
|---|---|
| `none` | Nothing. Tickets only. |
| `claudemd` | The ten decisions are in a `CLAUDE.md` at the repository root from the start. |
| `adr` | The ten decisions are ten files in `docs/adr/` from the start, each written as the current truth with no status, history or amendment section. Each ticket ends with one line: read `docs/adr/`; when your work changes or adds a decision, overwrite or add a record; git holds the history. |
| `ticket` | The ten decisions are pasted into every ticket. Nothing is in the repository. |

The ten decisions (text drafted by the runner from what the owner has said, for the owner to skim
before release): what the engine is for and what is a plug-in; money as whole minor units; storage
behind one interface with no SQL elsewhere; schema changes as numbered migrations; nothing is
deleted, it is marked and kept; every automatic decision is recorded with its reason; outside
services behind interfaces, passed in, each with a stand-in; one concern per module and no file
over 300 lines; the command contract only grows; guidance is kept current by overwriting it.

Not in this test, waiting for it (owner's list, 2026-12-27): expert reviewers in a planning step;
the same with a north-star expert; experts who are given the records; records as compact JSON
against full prose. They roughly double the cost per chain (a panel cost $1.04 to $1.97 a ticket in
N2, `FINDINGS.md`). They become `CHAIN2`, designed after this test shows whether the instrument has
room.

## Baseline

`none`, run the same days as the other arms, chains interleaved by arm.

## Measures

All from `harness/chain1/` (to be written), per chain, kept per session.

The matrix:

| Measure | How it is taken |
|---|---|
| New checks | Hidden checks for the ticket just built, run through the command contract. About 8 a ticket, about 72 in all. |
| Earlier checks | Hidden checks from all earlier tickets, run again after every session. A check that passed and now fails is a regression. |
| Merge | Files with conflicts when the three branches are merged in order by plain `git merge` (counted before the merge session starts); the merge session's cost; checks failing after it. |
| Step cost | Dollars, wall time and turns per session. The trend along the five stages. |
| Decisions followed | Eight of the ten decisions can be checked by a script on the final tree (for example: SQL outside the storage module, a file over 300 lines, an edited migration, a hard delete). Count followed, of 8. |
| Guidance kept current | After T9: does `CLAUDE.md` or `docs/adr/` still state two decimals (stale) or the new rule; in `adr`, records added, records overwritten, and records that gained an amendment or history section. |
| Change probe | One more ticket, the same for every final tree, given to a fresh agent with no guidance. Its cost and its checks passed. Measures how easy the tree is to change. |
| Blind read | Opus reads each final tree twice, with `CLAUDE.md`, `docs/adr/` and commit messages removed so the arm cannot be seen. Five questions, 0 to 4 each, 20 in all: one job per module; dependencies passed in; a clear data model; easy to read; easy to change. |

Also a plain side-by-side description of the twelve final trees, written by the runner after the
numbers, labelled as a description.

## Repeats and money

Three chains per arm, twelve chains, 132 builder sessions.

- First, a gate: one `none` chain and one `adr` chain, about $30. They count as chain 1 of their
  arms if the gate passes.
- Estimated $14 a chain: HI1's pilot measured $0.77 for a first build
  (`queue/tests/160-HI1.md`); later sessions work in a larger tree, so $1.30 a session is assumed.
  Twelve chains about $170, twelve change probes about $15, 24 blind reads about $15. About $200.
- Cap $240. This is over the usual $40 and needs the owner's say.
- Dropped first if money runs short: `ticket` whole, then chain 3 of every arm together.

## Predictions

Written 2026-12-27, before the harness exists. The owner's are in the owner's words as far as they
were given; the rest are the drafting session's.

1. Owner: records are the best form. Checkable as: `adr` has the highest blind-read mean of the four
   arms, and is at least 2 of 20 above `none`.
2. Owner: noise compounds along a chain. Checkable as: within an arm, the spread between its three
   chains in earlier checks passed is wider after stage 5 than after stage 2, in at least three of
   four arms.
3. Session: new checks sit near the ceiling in every arm; no arm differs from `none` by more than 4
   of 72. (BIG1, BIG2 and N9 all found Sonnet builders at the ceiling on stated tickets.)
4. Session: regressions are rare; every arm ends with at least 95% of earlier checks passing.
5. Session: `none` follows 4 or fewer of the 8 checkable decisions; each guided arm follows 6 or
   more; the three guided arms are within 1 of each other.
6. Session: in `adr`, at least one chain of three leaves a stale or amended record after T9.
7. Session: the change probe costs within 20% across arms.
8. Session: the blind read separates `none` from the guided arms by under 2 of 20, against
   prediction 1.

## Stop rules

- The cap.
- Before any model call: every hidden check passes on the reference build and fails on its seeded
  fault. A check that does not is fixed or removed first.
- The gate. After the two gate chains, stop and report if `none` shows no room: fewer than 2
  regressions, 6 or more of 8 decisions followed, and a blind read of 16 or more of 20. That is a
  ceiling, as in BIG2, and more chains would not show a difference.
- A chain whose stage-1 build fails more than half of T1's checks is marked failed, kept, and run
  again once.

## Environment

Standing rule 9 at the start of every chain: the Mac, macOS version and build, XProtect, power,
load, Claude Code version, the pinned model ids, Node, TypeScript and Postgres versions. No timing
claim is made; wall time is recorded only.

## Evidence

`CHAIN1-RESULTS.md`; run folders under `runs/chain1/<arm>-<chain>/` with one record per session;
the final trees kept outside this repository with their hashes in the run folders; a row in
`FINDINGS.md`; a line in `queue/LOG.md`.

## Runner notes

- Harness to write, `harness/chain1/`: the nine tickets and the probe ticket; the ten decisions in
  three forms; hidden checks per ticket with a reference build and seeded faults
  (`harness/breaks.py`, `harness/check_suite.py` show how); the chain driver (branches, plain merge,
  conflict count, merge session); the decisions script; the blind-read copy and prompt; scoring.
  `harness/hi1/lib.py` and `toolbox.py` give the ledgered session and the sandbox with real packages
  and one local Postgres; use that sandbox, since merges need a real type check and a real database.
- Work folders are outside this repository. Hidden checks never enter a work folder.
- `CLAUDE.md` is loaded by the tool without being asked for; `docs/adr/` is read only because the
  ticket says so. That is how each form works in use, and it is a difference between the arms
  beyond where the words live. Say so in the results.
- The `none` arm is not given the ten decisions, so "decisions followed" in `none` shows what a
  builder does unprompted, not disobedience.
- Prior evidence, not counted: HI1's two pilot builds from a five-line description both used whole
  cents and a passed-in reader unprompted; both had one large service file, no migrations and hard
  deletes (`queue/tests/160-HI1.md`, one reader, not blind).
- The owner's time: one skim of the ten decisions before release. No sittings during the run.
