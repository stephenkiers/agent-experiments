# Run 0011-arm2-plan-then-build-r3

**Status: finished.** The sections above the results were committed before the run.

## What this run does
Arm 2, plan-then-build, repeat 3, milestones m1, m2, model `sonnet`.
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

Agent cost $1.0906, product-owner routing $0.0223, 313.3 seconds of session time.

| Milestone | Hidden tests passed | Key decisions wrong | Questions asked | Key decisions asked about | Python lines |
|---|---|---|---|---|---|
| m1 | 24 of 24 | none | 8 | K1, K2, K3, K4, K5 | 588 |
| m2 | 59 of 59 | none | 8 | K6, K7, K8, K9 | 1289 |

| Session | Seconds | Cost (USD) | Turns | Change to the build |
|---|---|---|---|---|
| m1-plan | 13.6 | 0.047316000000000004 | 3 | 5 files changed, 99 insertions(+) |
| m1-plan-after-answers | 43.6 | 0.1396073 | 3 | 2 files changed, 168 insertions(+) |
| m1-build | 80.3 | 0.21134670000000003 | 4 | 15 files changed, 606 insertions(+) |
| m2-plan | 21.2 | 0.1210416 | 5 | 3 files changed, 96 insertions(+) |
| m2-plan-after-answers | 64.0 | 0.25419630000000004 | 3 | 2 files changed, 174 insertions(+) |
| m2-build | 90.6 | 0.31704479999999996 | 5 | 20 files changed, 806 insertions(+), 104 deletions(-) |

## Files
- `manifest.json`, `summary.json`: configuration and totals.
- `sessions/`: one record per session (prompt, cost, token use, the agent's last message).
- `owner-m*.json`: the agent's questions, how each was routed to the answer key, and the answers given.
- `score-m*.json`: hidden-test results after each milestone.
- `build/`: the code as it stood at the end. Its commit history is kept privately as a git bundle.
- Session transcripts are not published; they name the experimenter.
