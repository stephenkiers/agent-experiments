# Working in this repository

This file is for agents **working on** the bench: designing rounds, running them, and writing them
up. It is not for agents **under test**. Those run in `~/planning-bench-work/` (or `$BENCH_WORK`)
and in temp directories, outside this tree, so they never load this file. Keep it that way: never
point a builder, asker, client or judge at a directory inside this repository.

If you are working in someone's **fork** to add results, follow "For Claude" in `CONTRIBUTING.md`.

## Reviewing a contributed pull request

Contributed runs live in `runs/contrib/<handle>/`. Check the PR against the rules in
`CONTRIBUTING.md`: changes only in that folder, nothing scrubbed out that the harness wrote, and the
same arm and prompts as the published runs (compare `manifest.json`). If it holds up, add the
contributor's repeats to the round's result and to `FINDINGS.md`, naming them as an outside repeat.

## This repository is public

It is pushed to a public GitHub repository. Before every commit:

- No home paths (`/Users/...`); write `~` or `Path.home()`. No account names, email addresses or
  private project names. Strip them from logs, tracebacks and session records before they are added.
  One exception, decided by the owner on 2026-12-20: **Lotl**, the owner's own product, may be named
  (for example "measured on Lotl's check"). Its test names, issue numbers, paths, code and logs
  still stay out.
- `private/` is gitignored on purpose (spend ledgers, raw logs, scrub terms). Don't copy anything
  out of it into a tracked file.
- `*.local.md` files are local notes and are not committed.
- After a run, grep the new run folders for the terms in `private/scrub-terms.txt` before committing.

## Rules that protect the results

1. **Predict before you run.** A round's design, arms, decision rule and predictions go into its
   `CHAPTER-2-RUN-<N>.md` (or `NEXT-EXPERIMENTS*.json` entry) and are committed before the first
   counted run. Results are appended afterwards. Wrong predictions stay in.
2. **Never delete or rewrite a run.** A failed, stopped or misconfigured run keeps its folder, with
   a note saying why it is left out. Anything decided after seeing results is labelled as such.
3. **Keep `hidden/` hidden.** Nothing under `hidden/` (answer keys, decision records, checks,
   reference builds) may reach an agent under test, through a prompt, a copied file or a working
   directory. `agent-facing/` is the only material they get.
4. **Stay under the money cap.** Every round has a dollar cap. The harness enforces it through
   the ledger (`harness/ch2/common.py`, `room()` and `charge()`). Don't raise a cap without the owner.
5. **Derived files are rebuilt, not edited.** `runs/ch2/SUMMARY.md` and `analysis/` are regenerated
   from the run folders. If a summary and a run folder disagree, the run folder is right.
6. **Treat a difference under about 2 of 40 as noise,** and say how many repeats a number rests on.

## When a round finishes

In the same commit as the results:

- Append the results to the round's `CHAPTER-2-RUN-<N>.md` (or `R<N>-RESULTS.md`), checking each
  prediction.
- Add or update its row in `FINDINGS.md`: one line, the verdict in bold, the repeats, the source.
- Set the `status` of the experiment in `NEXT-EXPERIMENTS*.json`, if it has one there.
- When a finding is later applied in claude-helpers, add a line to "Applied in claude-helpers" in
  `FINDINGS.md`, with the commit or PR there.
- If the headline in `README.md` ("What to take from this") changes, update it there too.

## Writing style

Plain words, short sentences, numbers with their repeats. Name the file a number comes from. Don't
claim more than the runs show; the limits sections are part of the result.

## Don't touch a running round

A round in progress writes to `runs/ch2/STATUS-*.md` and to its run folders. Don't edit, move or
commit those files until the round's runner has exited.
