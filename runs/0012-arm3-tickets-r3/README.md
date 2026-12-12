# Run 0012-arm3-tickets-r3

**Status: finished.** The sections above the results were committed before the run.

## What this run does
Arm 3, tickets, repeat 3, milestones m1, m2, model `sonnet`.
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

Agent cost $1.7479, product-owner routing $0.0211, 451.4 seconds of session time.

| Milestone | Hidden tests passed | Key decisions wrong | Questions asked | Key decisions asked about | Python lines |
|---|---|---|---|---|---|
| m1 | 24 of 24 | none | 8 | K1, K2, K3, K4, K5 | 733 |
| m2 | 59 of 59 | none | 9 | K6, K7, K8, K9 | 1748 |

| Session | Seconds | Cost (USD) | Turns | Change to the build |
|---|---|---|---|---|
| m1-plan | 11.1 | 0.0547898 | 3 | 5 files changed, 99 insertions(+) |
| m1-plan-after-answers | 67.5 | 0.201095 | 3 | 5 files changed, 377 insertions(+) |
| m1-ticket-01 | 22.1 | 0.08940119999999999 | 4 | 7 files changed, 206 insertions(+) |
| m1-ticket-02 | 31.7 | 0.12082240000000001 | 4 | 3 files changed, 289 insertions(+) |
| m1-ticket-03 | 50.0 | 0.16000309999999998 | 5 | 5 files changed, 256 insertions(+) |
| m2-plan | 17.6 | 0.1336928 | 5 | 3 files changed, 113 insertions(+) |
| m2-plan-after-answers | 98.2 | 0.3526389 | 6 | 5 files changed, 476 insertions(+) |
| m2-ticket-01 | 42.8 | 0.1685585 | 6 | 4 files changed, 348 insertions(+) |
| m2-ticket-02 | 40.0 | 0.1875266 | 6 | 7 files changed, 210 insertions(+), 35 deletions(-) |
| m2-ticket-03 | 70.4 | 0.27941859999999996 | 5 | 7 files changed, 513 insertions(+), 9 deletions(-) |

## Files
- `manifest.json`, `summary.json`: configuration and totals.
- `sessions/`: one record per session (prompt, cost, token use, the agent's last message).
- `owner-m*.json`: the agent's questions, how each was routed to the answer key, and the answers given.
- `score-m*.json`: hidden-test results after each milestone.
- `build/`: the code as it stood at the end. Its commit history is kept privately as a git bundle.
- Session transcripts are not published; they name the experimenter.
