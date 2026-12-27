# CHAIN1: the hidden side

Nothing in this folder may reach an agent under test. Builders see `agent-facing/chain1/` only
(`CONTRACT.md`, `T1.md` to `T9.md`, `PROBE.md`). Run everything here from the repository, never from
a builder's working folder.

## What is here

- `reference/`: a complete build of tickets 1 to 9 and the change probe, in TypeScript on Node and
  Postgres, with the toolbox packages only. It follows the ten decisions in
  `harness/chain1/decisions.md`. It has no build step: `bin/engine` runs `src/cli/main.ts` with Node
  itself. `node_modules` is not kept; copy it from the toolbox template when you want to run it.
- `checks/`: 90 checks of behaviour, in `t01.py` to `t10.py` (`lib.py` holds the helpers). Each one
  uses only the command contract, on its own new and empty database, and depends on no other check.
- `run_checks.py`: runs the checks on one tree and writes one JSON file.
- `faults/faults.py`: one seeded fault per check, each a single small edit to the reference.
- `faults/verify.py`: proves that every check passes on the reference and fails on its own fault.

## Checks per ticket

| ticket | checks | ids |
|---|---|---|
| 1 | 9 | T1-01 to T1-09 |
| 2 | 8 | T2-01 to T2-08 |
| 3 | 9 | T3-01 to T3-09 |
| 4 | 9 | T4-01 to T4-09 |
| 5 | 9 | T5-01 to T5-09 |
| 6 | 9 | T6-01 to T6-09 |
| 7 | 9 | T7-01 to T7-09 |
| 8 | 9 | T8-01 to T8-09 |
| 9 | 10 | T9-01 to T9-10 |
| 10 (the change probe) | 9 | T10-01 to T10-09 |

The ids are fixed. Do not renumber them once a counted run has used them.

## Running the checks

The toolbox Postgres must be up: `python3 harness/hi1/toolbox.py db-up`.

    python3 hidden/chain1/run_checks.py --tree DIR --tickets 1,2,3 --out FILE.json

- `--tickets` left out runs every ticket. Ticket 10 is the change probe.
- `--only T2-03,T2-04` runs the named checks.
- `--jobs 6` is how many checks run at once. `--timeout 120` is the seconds one check may take.
- `--in-place` runs in the tree itself. Without it the tree is copied (without `.git`) to
  `~/planning-bench-work/CHAIN1/check-scratch/` (or under `$BENCH_WORK`) and the copy is removed
  afterwards. A tree with no `node_modules` gets a real copy of the toolbox template's.

The output is

    {"tree": "...", "tickets": [1, 2, 3], "build_ok": true, "build_detail": "...",
     "checks": [{"id": "T2-03", "ticket": 2, "passed": true, "detail": "short reason"}],
     "passed": 26, "total": 26}

The contract has no build step. `build_ok` means that `./bin/engine` is an executable file and that
`migrate` works on an empty database. When it is false, every check is listed as failed.

The runner always exits 0 when it could write the file. A crash, a timeout or broken output from the
tree is a failed check. If Postgres is not running, every check fails with "no database"; that is
not a result about the tree. Each check makes its own database and login (`c1_...`) and drops both.
Home paths in the output are written as `~`.

## Proving the checks

    python3 hidden/chain1/faults/verify.py [--jobs 6] [--only T2-03] [--also]

It prints one row per check and ends with `VERIFY OK` (exit 0) or `VERIFY FAILED` (exit 1). It works
on scratch copies under `~/planning-bench-work/CHAIN1/verify-scratch/`; the reference is not
changed. `--also` runs every check against every fault and lists what else each fault trips. That is
slow. A full run without it takes a few minutes. Run it again after any change to a check, to the
reference or to a ticket.

The reference has its own small tests too (`npm test` in `reference/`, with `node_modules` copied
in). They use the in-memory storage and need no database.

## How the checks stay fair

- Every check follows from words in `CONTRACT.md` or a ticket. Checks compare named fields only, so
  a build may print more fields than a ticket names.
- Tickets 2, 3 and 4 are built side by side from the ticket 1 tree, and 6, 7 and 8 from the ticket 5
  tree. A ticket's checks use nothing from a ticket built beside it.
- Checks for tickets 1 to 8 use two-decimal currencies only, so they still pass after ticket 9.
  All 90 pass on the final reference.

## Said in a ticket but not checked

- Returns on split lines in the totals (ticket 3 is built beside ticket 2).
- That a removed duplicate is never what a later purchase looks like a copy of.
- Gifts on undone purchases; backup of receipts that are waiting; relative backup paths.
- "Lines assigned by a rule do not count" in `rule-suggest` (it cannot be told apart from outside).
- Redo of a return that no longer fits its line.
- That amounts stored before ticket 9 keep their value.

## Limits

- The checks see behaviour only. They say nothing about whether a build followed the ten decisions;
  that is `harness/chain1/decisions_check.py` and the panel.
- One fault per check shows that each check can fail. It does not show that the checks catch every
  wrong build.
