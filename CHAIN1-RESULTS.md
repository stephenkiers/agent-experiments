# CHAIN1: four kinds of builder, with and without decision records, over an eleven-session chain

Machine: MacBook Pro (Mac15,9, Apple M3 Max, 16 cores, 48 GB); the full record is
`runs/chain1/env.json`. Run on 2026-12-28, 00:09 to 02:20.

Spec: `queue/tests/170-CHAIN1.md`, released in `0e8f134c` before any counted run. The ten decisions
are in `harness/chain1/decisions.md`. Tables: `runs/chain1/MEASURES.md`, rebuilt from the run folders.

**One chain per cell. This is a first look, not a result.** Every number below rests on one chain.
A gap of one check, one decision or about 2 of 20 on the blind read is noise.

## What the owner cares about, and what the run says

Weights, from the spec: the tree is easy to change; earlier work still works; cost.

- **Earlier work still works: every cell, with or without records.** No chain broke an earlier
  check at any merge or step (0 regressions in all eight).
- **Easy to change: records moved the blind read up in all four streams**, by 1.5 to 4 of 20. They
  also changed the shape of the tree: 88 to 102 files with the largest at about 300 to 600 lines,
  against 21 to 47 files with the largest at 362 to 1,358 lines.
- **The change probe did not show it.** A fresh Sonnet session added the same feature to all eight
  trees, passed 9 of 9 each time, broke nothing, and cost $0.36 to $0.64. The tidier trees were not
  cheaper to change at this size.
- **Cost: records added 20% to 68% to a chain.** The panel roughly doubled to tripled the cost of a
  Sonnet chain and did not pass more checks than Opus alone or Sonnet with records.

## Predictions

Copied unchanged from the spec (written 2026-12-27, before the harness existed). The spec later
recorded that the checks number 81 over T1 to T9, not 72, with the margins kept.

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

Everything above this line was written before the run.

## Results

All eight chains finished all eleven sessions. No session timed out or hit its allowance.

| cell | new checks (of 81) | earlier checks at T9 | regressions | decisions (of 8) | blind read (of 20) | probe $ | chain $ |
|---|---|---|---|---|---|---|---|
| haiku / none | 80 | 70/71 | 0 | 2 | 12.0 | 0.36 | 0.60 |
| haiku / adr | 79 | 71/71 | 0 | 5 | 16.0 | 0.61 | 1.01 |
| sonnet / none | 80 | 70/71 | 0 | 1 | 15.0 | 0.43 | 4.15 |
| sonnet / adr | 81 | 71/71 | 0 | 6 | 16.5 | 0.46 | 5.01 |
| experts / none | 81 | 71/71 | 0 | 3 | 13.5 | 0.47 | 10.50 |
| experts / adr | 81 | 71/71 | 0 | 5 | 17.0 | 0.48 | 14.51 |
| opus / none | 80 | 70/71 | 0 | 1 | 16.0 | 0.38 | 9.10 |
| opus / adr | 81 | 71/71 | 0 | 5 | 18.5 | 0.64 | 13.71 |

The blind read is the sum of five criteria, each 0 to 4, averaged over two Opus readers. The two
readers never differed by more than 1 on a criterion. Source for every column: `runs/chain1/MEASURES.md`.

### Each prediction

1. **Held.** `adr` minus `none` on the blind read: haiku +4.0, sonnet +1.5, experts +3.5, opus +2.5.
   Three of four streams are at least 2 above. Most of the gain is in one criterion, "passed in"
   (2 in every `none` cell, 4 in every `adr` cell), which is close to what decision 0007 asks for.
2. **Not checkable**, as stated. Carried to the repeats.
3. **Half held.** The six cells are within 1 check of each other (80 or 81). The haiku half is
   **wrong**: haiku passed 80 and 79, level with Sonnet.
4. **Half held.** The six cells end at 70 or 71 of 71 (98.6% or 100%). The haiku half is **wrong**:
   70/71 and 71/71.
5. **Half held.** Every `none` cell follows 1 to 3 of 8. The `adr` half is **wrong** by the text
   checks: sonnet 6, opus 5, experts 5. See the limits; two of those misses are weak.
6. **Held, by less than noise.** Stream means: haiku 14.0, experts 15.25, sonnet 15.75, opus 17.25,
   a spread of 3.25. The mean `adr` minus `none` gap is 2.9. The two are about the same size.
7. **Mostly held.** `experts`/`none` cost 2.5 times `sonnet`/`none` ($10.50 against $4.15) and read
   1.5 of 20 lower. It followed 3 decisions against 1, so "within 1 decision" is **wrong** by one.
   `experts`/`adr` followed 5 against `sonnet`/`adr`'s 6.
8. **Held.** Two of four `adr` chains ended stale: `haiku`/`adr` never touched the money record,
   and `experts`/`adr` changed it but the records still say two decimals and nowhere say
   per-currency. `sonnet`/`adr` and `opus`/`adr` ended current. No chain added a status or
   history part to any record.
9. **Wrong.** The six probes cost $0.38 to $0.64, a spread of 68%. The `adr` tree was dearer to
   probe in every stream (by $0.01 to $0.26).
10. **Wrong, by a lot.** Chains parked 32 to 65 entries each, 358 in all. The distinct count is in
    "Questions parked" below.

### Other things the tables show

- **The one check the plain cells missed is the same one.** `T3-09` fails in `haiku`/`none`,
  `sonnet`/`none` and `opus`/`none` from T3 to the end, and in no `adr` or `experts` cell except
  `haiku`/`adr` (which passed it and missed two T6 checks on the branch instead). It was never
  passing and then lost, so it is not a regression. The check resolves a duplicate that was already
  removed and expects `conflict`; all three answered `not_found`. All three
  delete rows (decision 0005 is "no" for them), which would give that answer. This is the one
  place a decision shows up in behaviour, and it is one check.
- **Merges.** A plain `git merge` of three branches conflicted in 2 to 10 files in every cell. `adr`
  cells conflicted in more files in seven of eight merges (more files exist to conflict). Every merge
  session resolved them without losing a check that passed on its branch.
- **Records grew.** The ten records became 18 to 24. Chains added 9 to 14 and removed at most 1.
- **Cost of the records.** haiku +68%, sonnet +21%, experts +38%, opus +51%.
- **Panel.** 9 panels per chain, 54 calls ($6.14) without records and 63 calls ($7.72) with them.

## Questions parked

Nobody was asked anything during the run. Every entry, as the builders wrote it, is in
`runs/chain1/QUESTIONS-PARKED.md` (358 entries from 95 sessions). The list with repeats removed is
in `runs/chain1/QUESTIONS-BATCH.md`.

Counted by a Sonnet helper that read every entry; the tally is its own and was not double-checked.

- **121 distinct questions; 33 of them were decided differently by different cells.** 60 were
  asked by four or more of the eight cells.
- Each cell raised 52 to 69 distinct questions. Records did not lower the count (`adr` cells 52 to
  66, `none` cells 52 to 69). The panel cells raised the most (66 and 69).
- 38 entries were notes, not questions; 37 of them came from the two haiku cells.
- Most of the splits are small contract edges: the code for a failure that is not the caller's
  (`internal_error` in six cells, `internal` in two); whether `null` means "left out"; how strict
  the plain receipt layout is; what a command says about a purchase removed as a duplicate.
- The builders all carried on, and the checks passed anyway. The questions mark where eight builds
  of one specification quietly differ, which the checks do not see.

## Spend

$71.89 of the $250 cap, from the ledger under `CHAIN1`: chains $58.59, probes $3.83, blind reads
$9.47. The smoke before release cost $1.16 under its own name and is not counted.

## Departures

- The night driver crashed at its last step, building `MEASURES.md`, after every chain, probe and
  blind read had finished. `harness/chain1/score.py` summed a list of panel calls as if it were a
  number. It was fixed after the run and the tables rebuilt from the run folders. No run was
  touched. The status file has no "night ended" line for that reason.
- The spec's estimate was $170 to $210. The run cost about a third of that.
- The start waited from 00:03 to 00:09 for other work on the machine to finish.

## Limits

- **One chain per cell.** Nothing here separates an effect from chain-to-chain noise. Prediction 2
  says that noise is large; this run cannot say.
- **The checks are at their ceiling.** 79 to 81 of 81 in every cell. They cannot rank the cells.
- **The blind readers are Opus, and one stream is built by Opus.** That stream read best.
- **The readers did not see `docs/adr/`, but the blinding leaks.** The folder was taken out of each
  reader's copy, with `.git`, `QUESTIONS.md`, `PLAN.md` and `TICKET.md`. Builders' own comments that
  name a record were left in: 1 file in `opus`/`adr` and `experts`/`adr`, 7 in `sonnet`/`adr`, 35 in
  `haiku`/`adr`, none in any `none` tree (`adr_mentions` in each `blind/reader-*.json`). The shape
  of the tree also gives the form away. (Corrected 2026-12-28: this file first said the readers
  could see the folder. That was wrong; `harness/chain1/blind.py` strips it.)
- **The decision checks are text checks.** 0007 is "no" in all eight cells because no stand-in file
  was found by name; that is likely the check, not the trees. 0002 is "no" for `sonnet`/`adr` and
  `opus`/`adr` on a `numeric` column that is held to whole numbers. 0008 is "no" for three `adr`
  cells on files of 306 to 599 lines (`opus`/`adr` 316; `experts`/`adr` 308 and 306; `haiku`/`adr`
  389 and 599), where the decision calls 300 a guide. The `none` cells' largest files are 362
  (`opus`), 602 (`experts`), 727 (`sonnet`) and 1,358 lines (`haiku`).
- **Decision 0009 reaches every cell** through the contract file, so only seven decisions can
  separate `none` from `adr`.
- **`experts`/`adr` adds two things at once** (the records and a consistency seat). They cannot be
  split here.
- **The project is small.** Nine tickets and about 80 checks. A probe of one feature found no
  cost to the untidy trees; a longer life might.
- The final trees are kept outside this repository; each run folder's `final.json` holds the hash.

## After the results (2026-12-28)

One made-up receipt was run through the four Sonnet and Opus final builds, and the owner restated
the hypothesis as two camps of decisions (architecture and product). See `CHAIN1-WALKTHROUGH.md`.
It is an observation made after seeing the results above and changes none of them.
