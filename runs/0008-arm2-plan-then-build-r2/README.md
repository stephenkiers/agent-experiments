# Run 0008-arm2-plan-then-build-r2

**Status: finished.** The sections above the results were committed before the run.

## What this run does
Arm 2, plan-then-build, repeat 2, milestones m1, m2, model `sonnet`.
One session writes a plan without code; a fresh session implements it. Each milestone starts with fresh sessions on the code the run has built so far.
Product questions are answered by the scripted owner (`harness/owner.py`) with the exact wording of the
answer key. No session sees the hidden tests or their results.

## Why
Exploratory run made before the protocol is frozen. It measures what a run costs and how long it
takes, checks that the launcher works unattended, and gives a first look at whether the arms differ
after milestone 2. It does not count toward the final analysis.

## What to expect (written before the run)
Milestone 1 is unlikely to separate the arms (run 0001 passed everything). If the arms differ, it
should show in milestone 2: answer-key decisions missed, and milestone 1 tests broken by the new work.

## Results

Agent cost $1.0176, product-owner routing $0.0234, 284.0 seconds of session time.

| Milestone | Hidden tests passed | Key decisions wrong | Questions asked | Key decisions asked about | Python lines |
|---|---|---|---|---|---|
| m1 | 24 of 24 | none | 9 | K1, K2, K3, K4, K5 | 618 |
| m2 | 59 of 59 | none | 11 | K6, K7, K8, K9 | 1320 |

| Session | Seconds | Cost (USD) | Turns | Change to the build |
|---|---|---|---|---|
| m1-plan | 11.3 | 0.044565 | 3 | 5 files changed, 93 insertions(+) |
| m1-plan-after-answers | 38.5 | 0.12351729999999998 | 3 | 2 files changed, 129 insertions(+) |
| m1-build | 70.0 | 0.214505 | 5 | 15 files changed, 638 insertions(+) |
| m2-plan | 19.7 | 0.11175700000000002 | 5 | 3 files changed, 102 insertions(+) |
| m2-plan-after-answers | 57.3 | 0.23093770000000005 | 3 | 2 files changed, 144 insertions(+) |
| m2-build | 87.2 | 0.29231419999999997 | 5 | 14 files changed, 774 insertions(+), 55 deletions(-) |

## Files
- `manifest.json`, `summary.json`: configuration and totals.
- `sessions/`: one record per session (prompt, cost, token use, the agent's last message).
- `owner-m*.json`: the agent's questions, how each was routed to the answer key, and the answers given.
- `score-m*.json`: hidden-test results after each milestone.
- `build/`: the code as it stood at the end. Its commit history is kept privately as a git bundle.
- Session transcripts are not published; they name the experimenter.
