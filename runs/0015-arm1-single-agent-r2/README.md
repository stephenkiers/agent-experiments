# Run 0015-arm1-single-agent-r2

**Status: finished.** The sections above the results were committed before the run.

## What this run does
Arm 1, single-agent, repeat 2, milestones m1, m2, m3, then 10 change rounds, model `sonnet`.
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

Agent cost $3.1679, product-owner routing $0.03, 732.2 seconds of session time.

| Stage | Hidden tests passed | Earlier-stage tests failing | Key decisions wrong | Questions asked | Key decisions asked about | Python lines | Cost (USD) |
|---|---|---|---|---|---|---|---|
| m1 | 24 of 24 | 0 | none | 8 | K1, K2, K3, K4, K5 | 413 | 0.2181 |
| m2 | 59 of 59 | 0 | none | 9 | K6, K7, K8, K9 | 962 | 0.3529 |
| m3 | 89 of 89 | 0 | none | 10 | K11, K12, K13, K14, K15 | 1402 | 0.4543 |
| r01 | 105 of 105 | 0 | none | 0 | none | 1535 | 0.2657 |
| r02 | 113 of 113 | 0 | none | 0 | none | 1647 | 0.2325 |
| r03 | 121 of 121 | 0 | none | 0 | none | 1710 | 0.1918 |
| r04 | 129 of 129 | 0 | none | 0 | none | 1776 | 0.189 |
| r05 | 136 of 136 | 0 | none | 0 | none | 1840 | 0.1993 |
| r06 | 141 of 141 | 0 | none | 0 | none | 1906 | 0.2104 |
| r07 | 147 of 147 | 0 | none | 0 | none | 1944 | 0.1278 |
| r08 | 155 of 155 | 0 | none | 0 | none | 2048 | 0.2541 |
| r09 | 162 of 162 | 0 | none | 0 | none | 2129 | 0.2422 |
| r10 | 173 of 173 | 0 | none | 0 | none | 2315 | 0.2299 |

| Session | Seconds | Cost (USD) | Turns | Change to the build |
|---|---|---|---|---|
| m1-build | 10.4 | 0.042934099999999996 | 3 | 5 files changed, 99 insertions(+) |
| m1-build-after-answers | 50.2 | 0.1751565 | 4 | 11 files changed, 428 insertions(+) |
| m2-build | 13.7 | 0.0801608 | 4 | 3 files changed, 113 insertions(+) |
| m2-build-after-answers | 77.5 | 0.2727002 | 4 | 8 files changed, 616 insertions(+), 56 deletions(-) |
| m3-build | 17.7 | 0.11715719999999999 | 8 | 3 files changed, 98 insertions(+) |
| m3-build-after-answers | 90.3 | 0.3371363 | 4 | 14 files changed, 491 insertions(+), 33 deletions(-) |
| r01-change | 54.4 | 0.26570089999999996 | 8 | 8 files changed, 195 insertions(+), 45 deletions(-) |
| r02-change | 55.7 | 0.2325351 | 14 | 5 files changed, 134 insertions(+), 4 deletions(-) |
| r03-change | 42.1 | 0.19176230000000002 | 11 | 5 files changed, 85 insertions(+), 5 deletions(-) |
| r04-change | 40.1 | 0.1890154 | 9 | 4 files changed, 84 insertions(+), 3 deletions(-) |
| r05-change | 36.4 | 0.1992858 | 11 | 5 files changed, 80 insertions(+), 2 deletions(-) |
| r06-change | 39.5 | 0.2104025 | 9 | 4 files changed, 92 insertions(+), 11 deletions(-) |
| r07-change | 24.7 | 0.1278122 | 5 | 5 files changed, 56 insertions(+), 4 deletions(-) |
| r08-change | 59.9 | 0.25405279999999997 | 11 | 4 files changed, 134 insertions(+), 14 deletions(-) |
| r09-change | 57.9 | 0.242226 | 9 | 5 files changed, 118 insertions(+), 21 deletions(-) |
| r10-change | 61.7 | 0.22985770000000003 | 8 | 7 files changed, 228 insertions(+), 20 deletions(-) |

## Files
- `manifest.json`, `summary.json`: configuration and totals.
- `sessions/`: one record per session (prompt, cost, token use, the agent's last message).
- `owner-m*.json`: the agent's questions, how each was routed to the answer key, and the answers given.
- `score-*.json`: hidden-test results after each milestone and change round (all tests so far).
- `build/`: the code as it stood at the end. Its commit history is kept privately as a git bundle.
- Session transcripts are not published; they name the experimenter.
