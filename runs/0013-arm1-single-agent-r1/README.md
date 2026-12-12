# Run 0013-arm1-single-agent-r1

**Status: finished.** The sections above the results were committed before the run.

## What this run does
Arm 1, single-agent, repeat 1, milestones m1, m2, model `haiku`.
One session builds the milestone. Each milestone starts with fresh sessions on the code the run has built so far.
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

Agent cost $0.0571, product-owner routing $0.0008, 918.1 seconds of session time.

| Milestone | Hidden tests passed | Key decisions wrong | Questions asked | Key decisions asked about | Python lines |
|---|---|---|---|---|---|
| m1 | 22 of 24 | K4 | 2 | K1, K2 | 420 |
| m2 | 51 of 59 | K4, K6, K7, K10 | 0 | none | 1088 |

| Session | Seconds | Cost (USD) | Turns | Change to the build |
|---|---|---|---|---|
| m1-build | 12.7 | 0.0034111800000000006 | 3 | 5 files changed, 79 insertions(+) |
| m1-build-after-answers | 759.0 | 0.01987293 | 1 | 8 files changed, 431 insertions(+) |
| m2-build | 146.4 | 0.03377993 | 20 | 8 files changed, 750 insertions(+), 13 deletions(-) |

## Files
- `manifest.json`, `summary.json`: configuration and totals.
- `sessions/`: one record per session (prompt, cost, token use, the agent's last message).
- `owner-m*.json`: the agent's questions, how each was routed to the answer key, and the answers given.
- `score-m*.json`: hidden-test results after each milestone.
- `build/`: the code as it stood at the end. Its commit history is kept privately as a git bundle.
- Session transcripts are not published; they name the experimenter.
