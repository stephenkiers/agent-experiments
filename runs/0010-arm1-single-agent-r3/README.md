# Run 0010-arm1-single-agent-r3

**Status: finished.** The sections above the results were committed before the run.

## What this run does
Arm 1, single-agent, repeat 3, milestones m1, m2, model `sonnet`.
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

Agent cost $0.5762, product-owner routing $0.0173, 149.7 seconds of session time.

| Milestone | Hidden tests passed | Key decisions wrong | Questions asked | Key decisions asked about | Python lines |
|---|---|---|---|---|---|
| m1 | 24 of 24 | none | 7 | K1, K2, K3, K4, K5 | 378 |
| m2 | 59 of 59 | none | 7 | K6, K7, K8, K9 | 796 |

| Session | Seconds | Cost (USD) | Turns | Change to the build |
|---|---|---|---|---|
| m1-build | 10.2 | 0.043550000000000005 | 3 | 5 files changed, 97 insertions(+) |
| m1-build-after-answers | 50.8 | 0.1708952 | 5 | 11 files changed, 392 insertions(+) |
| m2-build | 14.9 | 0.0813172 | 4 | 3 files changed, 97 insertions(+) |
| m2-build-after-answers | 73.8 | 0.2804035 | 7 | 10 files changed, 459 insertions(+), 32 deletions(-) |

## Files
- `manifest.json`, `summary.json`: configuration and totals.
- `sessions/`: one record per session (prompt, cost, token use, the agent's last message).
- `owner-m*.json`: the agent's questions, how each was routed to the answer key, and the answers given.
- `score-m*.json`: hidden-test results after each milestone.
- `build/`: the code as it stood at the end. Its commit history is kept privately as a git bundle.
- Session transcripts are not published; they name the experimenter.
