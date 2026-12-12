# Run 0006-arm3-tickets-r1

**Status: finished.** The sections above the results were committed before the run.

## What this run does
Arm 3, tickets, repeat 1, milestones m1, m2, model `sonnet`.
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

Agent cost $1.6417, product-owner routing $0.0243, 421.2 seconds of session time.

| Milestone | Hidden tests passed | Key decisions wrong | Questions asked | Key decisions asked about | Python lines |
|---|---|---|---|---|---|
| m1 | 24 of 24 | none | 11 | K1, K2, K3, K4, K5 | 792 |
| m2 | 59 of 59 | none | 10 | K6, K7, K8, K9 | 1848 |

| Session | Seconds | Cost (USD) | Turns | Change to the build |
|---|---|---|---|---|
| m1-plan | 15.5 | 0.052522200000000005 | 3 | 5 files changed, 108 insertions(+) |
| m1-plan-after-answers | 64.2 | 0.18908950000000002 | 3 | 5 files changed, 290 insertions(+) |
| m1-ticket-01 | 20.9 | 0.08517179999999999 | 3 | 5 files changed, 219 insertions(+) |
| m1-ticket-02 | 34.7 | 0.127738 | 4 | 4 files changed, 370 insertions(+) |
| m1-ticket-03 | 49.3 | 0.1653895 | 7 | no change |
| m2-plan | 25.3 | 0.1550744 | 6 | 3 files changed, 108 insertions(+) |
| m2-plan-after-answers | 86.1 | 0.3529448 | 6 | 5 files changed, 358 insertions(+) |
| m2-ticket-01 | 33.8 | 0.1389572 | 5 | 2 files changed, 315 insertions(+) |
| m2-ticket-02 | 38.9 | 0.1535486 | 5 | 4 files changed, 351 insertions(+) |
| m2-ticket-03 | 52.5 | 0.2213055 | 5 | 6 files changed, 412 insertions(+), 15 deletions(-) |

## Files
- `manifest.json`, `summary.json`: configuration and totals.
- `sessions/`: one record per session (prompt, cost, token use, the agent's last message).
- `owner-m*.json`: the agent's questions, how each was routed to the answer key, and the answers given.
- `score-m*.json`: hidden-test results after each milestone.
- `build/`: the code as it stood at the end. Its commit history is kept privately as a git bundle.
- Session transcripts are not published; they name the experimenter.
