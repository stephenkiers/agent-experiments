# Run 0003-arm3-tickets-r0

**Status: finished.** The sections above the results were committed before the run.

## What this run does
Arm 3, tickets, repeat 0, milestones m1, m2, model `sonnet`.
One session writes a plan and splits it into 2 to 5 tickets; each ticket is implemented by its own fresh session, one after another on the same code. Each milestone starts with fresh sessions on the code the run has built so far.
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

Agent cost $1.7175, product-owner routing $0.0217, 471.9 seconds of session time.

| Milestone | Hidden tests passed | Key decisions wrong | Questions asked | Key decisions asked about | Python lines |
|---|---|---|---|---|---|
| m1 | 24 of 24 | none | 8 | K1, K2, K3, K4, K5 | 811 |
| m2 | 59 of 59 | none | 8 | K6, K7, K8, K9 | 1809 |

| Session | Seconds | Cost (USD) | Turns | Change to the build |
|---|---|---|---|---|
| m1-plan | 17.0 | 0.0779831 | 3 | 5 files changed, 99 insertions(+) |
| m1-plan-after-answers | 75.8 | 0.240931 | 6 | 5 files changed, 336 insertions(+) |
| m1-ticket-01 | 25.9 | 0.0946893 | 3 | 7 files changed, 220 insertions(+) |
| m1-ticket-02 | 37.2 | 0.1289194 | 4 | 4 files changed, 316 insertions(+) |
| m1-ticket-03 | 58.4 | 0.1708911 | 6 | no change |
| m2-plan | 23.3 | 0.1379872 | 5 | 3 files changed, 100 insertions(+) |
| m2-plan-after-answers | 94.7 | 0.3406244 | 6 | 5 files changed, 321 insertions(+) |
| m2-ticket-01 | 46.8 | 0.1634907 | 5 | 4 files changed, 396 insertions(+) |
| m2-ticket-02 | 56.3 | 0.2123727 | 5 | 6 files changed, 520 insertions(+), 25 deletions(-) |
| m2-ticket-03 | 36.5 | 0.1495808 | 5 | 3 files changed, 123 insertions(+), 6 deletions(-) |

## Files
- `manifest.json`, `summary.json`: configuration and totals.
- `sessions/`: one record per session (prompt, cost, token use, the agent's last message).
- `owner-m*.json`: the agent's questions, how each was routed to the answer key, and the answers given.
- `score-m*.json`: hidden-test results after each milestone.
- `build/`: the code as it stood at the end. Its commit history is kept privately as a git bundle.
- Session transcripts are not published; they name the experimenter.
