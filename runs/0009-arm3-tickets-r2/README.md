# Run 0009-arm3-tickets-r2

**Status: finished.** The sections above the results were committed before the run.

## What this run does
Arm 3, tickets, repeat 2, milestones m1, m2, model `sonnet`.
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

Agent cost $1.6002, product-owner routing $0.0206, 430.4 seconds of session time.

| Milestone | Hidden tests passed | Key decisions wrong | Questions asked | Key decisions asked about | Python lines |
|---|---|---|---|---|---|
| m1 | 24 of 24 | none | 9 | K1, K2, K3, K4, K5 | 681 |
| m2 | 59 of 59 | none | 11 | K6, K7, K8, K9 | 1618 |

| Session | Seconds | Cost (USD) | Turns | Change to the build |
|---|---|---|---|---|
| m1-plan | 13.3 | 0.04702490000000001 | 3 | 5 files changed, 102 insertions(+) |
| m1-plan-after-answers | 69.7 | 0.1902194 | 3 | 5 files changed, 371 insertions(+) |
| m1-ticket-01 | 15.9 | 0.06584960000000001 | 3 | 5 files changed, 115 insertions(+) |
| m1-ticket-02 | 25.2 | 0.10015009999999999 | 4 | 4 files changed, 236 insertions(+) |
| m1-ticket-03 | 48.2 | 0.1714402 | 5 | 6 files changed, 333 insertions(+) |
| m2-plan | 19.7 | 0.1300289 | 5 | 3 files changed, 119 insertions(+) |
| m2-plan-after-answers | 99.4 | 0.3512887 | 7 | 5 files changed, 463 insertions(+) |
| m2-ticket-01 | 37.7 | 0.1690836 | 5 | 10 files changed, 256 insertions(+), 50 deletions(-) |
| m2-ticket-02 | 55.0 | 0.1677273 | 5 | 4 files changed, 402 insertions(+) |
| m2-ticket-03 | 46.3 | 0.2073647 | 5 | 5 files changed, 333 insertions(+), 6 deletions(-) |

## Files
- `manifest.json`, `summary.json`: configuration and totals.
- `sessions/`: one record per session (prompt, cost, token use, the agent's last message).
- `owner-m*.json`: the agent's questions, how each was routed to the answer key, and the answers given.
- `score-m*.json`: hidden-test results after each milestone.
- `build/`: the code as it stood at the end. Its commit history is kept privately as a git bundle.
- Session transcripts are not published; they name the experimenter.
