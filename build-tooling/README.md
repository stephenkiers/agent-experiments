# Build tooling for R12 and R13

This folder holds everything used to run R12 ("which model should build from a detailed plan?") and
R13 ("can Opus be used only where it pays?"): the plans the builders got, the scripts that launched,
checked, graded and cleaned up after them, the grader prompts, the blind packets and their keys, and
the raw results. The write-ups are `../R12-RESULTS.md` and `../R13-RESULTS.md`. The designs and decision
rules (fixed before the runs) are in `../NEXT-EXPERIMENTS-2.json`, ids R12 and R13.

The code under test is flow3, part of the public `claude-helpers` repo. The tickets are an epic that
makes flow3's stages swappable (`plans/flow3-pluggable-stages.md`).

## Anonymization

The scripts and data are as they ran, with two changes. The home directory is written as `~` or
`Path.home()`, and the account name as `USER` or `OWNER`. Nothing else was edited. The raw logs of
each check (about 46 MB) are left out; the per-check summaries in `data/results/check2/` are kept.

## Layout

| Path | What it is |
|---|---|
| `plans/xbed-<ticket>.md` | The plan each builder got. Wave 1 is `1-seam`; wave 2 is `2a`–`2e`; wave 3 is `3a`, `3b` |
| `plans/xbed-<ticket>-opus-map.md` | R13 opus-map arm: the base plan with the Opus impact map appended |
| `plans/xbed-<ticket>-opus-review.md` | R13 opus-review arm: the Opus review of the R12 Sonnet diff, which Sonnet then fixed |
| `plans/flow3-pluggable-stages.md` | The epic the tickets come from |
| `scripts/launch-wave.sh` | Starts one unattended builder per ticket and model from the integration branch's tip |
| `scripts/wait-wave.py` | Waits until every builder in a wave has written its report or lost its tmux pane |
| `scripts/r13.py` | Runs the three new R13 arms per ticket, at most a few builders at once |
| `scripts/check2.py` | Re-runs each arm's minimum check on its final commit, `N` at a time (`N=1` was used) |
| `scripts/grade.py` | `cost`, `hollow` and `packet` for one ticket (see below) |
| `scripts/r13-grade.py` | For one R13 ticket: cost, hollow, the blind five-arm packet and one headless Opus grader call |
| `scripts/cleanup.py` | Removes a finished builder's worktree and keeps its branch |
| `prompts/grader-prompt-r12.md`, `prompts/grader-prompt-r13.md` | The blind grader prompts (three arms, then five) |
| `data/runs.jsonl` | One row per builder: ticket, arm, base commit, branch, run dir, plan, start time |
| `data/packets/<ticket>/`, `data/packets/r13-<ticket>/` | What each grader saw: the plan and the shuffled diffs labelled A, B, C… |
| `data/keys/` | Which label was which arm. Kept apart from the packets, and never shown to the grader |
| `data/results/<ticket>.{cost,grade,check}.json` | R12: cost per arm, the grader's verdict, the builders' own checks |
| `data/results/r13-<ticket>.json`, `.raw.txt` | R13: key, cost, hollow tests and grade; the grader's raw reply |
| `data/results/check2/` | The serial re-runs of every arm's minimum check |
| `logs/` | Logs of the R13 run, the R13 grading and the worktree cleanup |

The scripts ran from one folder that held `runs.jsonl`, `packets/`, `keys/` and `results/` side by
side. To run them again, put `scripts/*` and the contents of `data/` in one folder. They expect a
`claude-helpers` checkout at `~/Repositories/claude-helpers/worktrees/main`, the plans in
`~/.claude/plans/`, and the `cowboy-coder` builder from `claude-helpers` with its `--model` option.

## How a ticket was run

1. **Plan.** Each ticket got a detailed plan: context with file and line pointers, numbered steps,
   tests, verification and "done when". All arms of a ticket got the same plan and the same base commit.
2. **Build.** `launch-wave.sh` starts one unattended builder (`cowboy-coder`) per arm, each in its own
   worktree and branch. Each builder commits locally, runs the repo's minimum check, and writes a
   report. It never pushes.
3. **Re-check.** `check2.py` re-runs every arm's minimum check on its final commit, one at a time.
   A suite that failed was then run alone, on the arm and on the base commit, to tell a real failure
   from one caused by load.
4. **Cost.** `grade.py cost` reads the token use from the builder's own transcripts and prices it at
   the published rates (read 2026-12-15, in the script header).
5. **Hollow tests.** `grade.py hollow` runs each test file the arm added against the base code. A
   suite that passes there does not test the new behaviour.
6. **Blind grading.** `grade.py packet` (R12) or `r13-grade.py` (R13) builds a packet: the plan plus
   every arm's diff, shuffled with a fixed seed and labelled by letter, with arm and model names
   scrubbed. One Opus grader per ticket reads the packet (for R13, with read-only tools only) and reports steps done or
   partial, defects by severity (knock-on effects included), hollow and duplicate tests, scope, edits
   needed to merge, a ranking and a winner. For R13 the map and review text were not shown.
7. **Cleanup.** `cleanup.py` removes a worktree only once the builder's report exists, the serial
   check has a result, `git status` is clean and, for an R12 Sonnet worktree, the R13 review arm has
   been built from it. It runs `git worktree remove` without `--force` and keeps every branch.

## Decisions made with this tooling, and why

- **Opus builds from detailed plans.** R12: Opus won 4 of 5 tickets at 3.3× Sonnet's cost, with
  Sonnet losing mainly on knock-on effects. R13: no cheaper arm met the rule set before the run (picked
  over or tied with Opus on 5 of 7 tickets, at no more than 60% of Opus's cost). The best one, a Sonnet
  build followed by an Opus review, won 2 of 5 at 66% of the cost.
- **Checks run one at a time.** With 15 builders at once, most checks timed out or failed from load
  and passed when run alone. Every reported check result comes from the serial re-run.
- **The grader is blind and separate from the builders.** A builder's own report was not reliable.
  Haiku reported DONE on work the grader found partly done, and Sonnet reported only a timeout on a
  diff that left a suite failing.
- **A builder's worktree goes once its results are in, and its branch stays.** Each worktree was about
  54 MB. The branch is enough to grade again or merge.
- **Wave 3 was built by Opus only.** Once R13 settled it, there was nothing left to compare.

## Limits

One run per arm per ticket. The grader is Opus and may favour Opus-style code. The R13 arms ran on a
quieter machine than the R12 arms. Sonnet against Sonnet (R13's `sonnet-rerun`) is the only noise
estimate: about 2 plan steps.
