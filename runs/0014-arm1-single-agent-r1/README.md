# Run 0014-arm1-single-agent-r1

**Status: finished.** The sections above the results were committed before the run.

## What this run does
Arm 1, single-agent, repeat 1, milestones m1, m2, m3, then 10 change rounds, model `sonnet`.
One session builds the milestone. Each milestone starts with fresh sessions on the code the run has built so far.
Each change round is one fresh session given one change request (`agent-facing/rounds/`), with no
questions allowed. After every stage the build is scored against all hidden tests so far.
The run stops before a stage once the agent cost so far has reached $3.30.
Product questions are answered by the scripted owner (`harness/owner.py`) with the exact wording of the
answer key. No session sees the hidden tests or their results.

## Why
Calibration run. It is not part of any comparison between arms and does not count toward the final
analysis. Its purpose is to find out whether, and where, the plainest way of working breaks down as
change rounds pile up, so the real experiment can be sized: how many rounds it needs, and whether this
model breaks at all on this app.

## What to expect (written before the run)
**Break, defined before the run:** the first stage at which a hidden test that passed at the previous
scoring fails, and stays failed at the next two scorings. A regression in the last two stages cannot be
confirmed and is reported as unconfirmed. `harness/breaks.py` applies this rule to `summary.json`.

Earlier Sonnet runs passed all 59 milestone 1 and 2 tests in every arm. If this run does not break in
ten rounds either, that is itself the finding: the rounds are too easy or too few for this model, and
the next lever is harder rounds, more rounds, or a weaker model.

## Results

Agent cost $3.0462, product-owner routing $0.0388, 707.2 seconds of session time.

| Stage | Hidden tests passed | Earlier-stage tests failing | Key decisions wrong | Questions asked | Key decisions asked about | Python lines | Cost (USD) |
|---|---|---|---|---|---|---|---|
| m1 | 24 of 24 | 0 | none | 7 | K1, K2, K3, K4, K5 | 396 | 0.3273 |
| m2 | 59 of 59 | 0 | none | 9 | K6, K7, K8, K9 | 901 | 0.3898 |
| m3 | 89 of 89 | 0 | none | 8 | K11, K12, K13, K14, K15 | 1274 | 0.4435 |
| r01 | 105 of 105 | 0 | none | 0 | none | 1382 | 0.2026 |
| r02 | 113 of 113 | 0 | none | 0 | none | 1465 | 0.1572 |
| r03 | 121 of 121 | 0 | none | 0 | none | 1544 | 0.1898 |
| r04 | 129 of 129 | 0 | none | 0 | none | 1623 | 0.1897 |
| r05 | 136 of 136 | 0 | none | 0 | none | 1721 | 0.1745 |
| r06 | 141 of 141 | 0 | none | 0 | none | 1824 | 0.1748 |
| r07 | 147 of 147 | 0 | none | 0 | none | 1874 | 0.1233 |
| r08 | 155 of 155 | 0 | none | 0 | none | 2000 | 0.1884 |
| r09 | 162 of 162 | 0 | none | 0 | none | 2130 | 0.2345 |
| r10 | 173 of 173 | 0 | none | 0 | none | 2343 | 0.2509 |

| Session | Seconds | Cost (USD) | Turns | Change to the build |
|---|---|---|---|---|
| m1-build | 9.4 | 0.0681231 | 3 | 5 files changed, 83 insertions(+) |
| m1-build-after-answers | 72.0 | 0.2592089 | 8 | 13 files changed, 419 insertions(+) |
| m2-build | 15.4 | 0.08325080000000001 | 5 | 3 files changed, 82 insertions(+) |
| m2-build-after-answers | 89.5 | 0.30650360000000004 | 6 | 10 files changed, 559 insertions(+), 32 deletions(-) |
| m3-build | 14.3 | 0.1172099 | 5 | 3 files changed, 63 insertions(+) |
| m3-build-after-answers | 91.9 | 0.3262809 | 5 | 13 files changed, 440 insertions(+), 38 deletions(-) |
| r01-change | 48.9 | 0.20256330000000003 | 7 | 10 files changed, 170 insertions(+), 40 deletions(-) |
| r02-change | 31.3 | 0.15716540000000004 | 7 | 7 files changed, 109 insertions(+), 2 deletions(-) |
| r03-change | 34.3 | 0.1898284 | 8 | 5 files changed, 100 insertions(+), 2 deletions(-) |
| r04-change | 35.9 | 0.18968859999999999 | 10 | 5 files changed, 99 insertions(+), 3 deletions(-) |
| r05-change | 29.5 | 0.174465 | 10 | 6 files changed, 119 insertions(+), 1 deletion(-) |
| r06-change | 32.1 | 0.1748484 | 9 | 7 files changed, 136 insertions(+), 11 deletions(-) |
| r07-change | 27.8 | 0.12326140000000001 | 5 | 6 files changed, 70 insertions(+), 4 deletions(-) |
| r08-change | 52.8 | 0.18839319999999998 | 8 | 5 files changed, 167 insertions(+), 18 deletions(-) |
| r09-change | 55.2 | 0.2344549 | 11 | 7 files changed, 191 insertions(+), 39 deletions(-) |
| r10-change | 66.9 | 0.25090709999999994 | 11 | 9 files changed, 254 insertions(+), 11 deletions(-) |

## Files
- `manifest.json`, `summary.json`: configuration and totals.
- `sessions/`: one record per session (prompt, cost, token use, the agent's last message).
- `owner-m*.json`: the agent's questions, how each was routed to the answer key, and the answers given.
- `score-*.json`: hidden-test results after each milestone and change round (all tests so far).
- `build/`: the code as it stood at the end. Its commit history is kept privately as a git bundle.
- Session transcripts are not published; they name the experimenter.
