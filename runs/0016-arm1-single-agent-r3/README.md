# Run 0016-arm1-single-agent-r3

**Status: finished.** The sections above the results were committed before the run.

## What this run does
Arm 1, single-agent, repeat 3, milestones m1, m2, m3, then 10 change rounds, model `sonnet`.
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

Agent cost $2.9415, product-owner routing $0.0322, 659.6 seconds of session time.

| Stage | Hidden tests passed | Earlier-stage tests failing | Key decisions wrong | Questions asked | Key decisions asked about | Python lines | Cost (USD) |
|---|---|---|---|---|---|---|---|
| m1 | 24 of 24 | 0 | none | 7 | K1, K2, K3, K4, K5 | 387 | 0.2035 |
| m2 | 59 of 59 | 0 | none | 9 | K6, K7, K8, K9 | 891 | 0.378 |
| m3 | 89 of 89 | 0 | none | 9 | K11, K12, K13, K14, K15 | 1276 | 0.4337 |
| r01 | 105 of 105 | 0 | none | 0 | none | 1424 | 0.266 |
| r02 | 113 of 113 | 0 | none | 0 | none | 1534 | 0.1692 |
| r03 | 121 of 121 | 0 | none | 0 | none | 1583 | 0.1627 |
| r04 | 129 of 129 | 0 | none | 0 | none | 1684 | 0.1723 |
| r05 | 136 of 136 | 0 | none | 0 | none | 1775 | 0.1782 |
| r06 | 141 of 141 | 0 | none | 0 | none | 1887 | 0.2083 |
| r07 | 147 of 147 | 0 | none | 0 | none | 1931 | 0.1287 |
| r08 | 155 of 155 | 0 | none | 0 | none | 2037 | 0.2275 |
| r09 | 162 of 162 | 0 | none | 0 | none | 2166 | 0.1821 |
| r10 | 173 of 173 | 0 | none | 0 | none | 2345 | 0.2313 |

| Session | Seconds | Cost (USD) | Turns | Change to the build |
|---|---|---|---|---|
| m1-build | 9.1 | 0.0413738 | 3 | 5 files changed, 96 insertions(+) |
| m1-build-after-answers | 47.5 | 0.1621393 | 4 | 11 files changed, 399 insertions(+) |
| m2-build | 13.0 | 0.0814613 | 4 | 3 files changed, 105 insertions(+) |
| m2-build-after-answers | 85.6 | 0.2965678 | 5 | 10 files changed, 534 insertions(+), 19 deletions(-) |
| m3-build | 14.5 | 0.0994915 | 4 | 3 files changed, 94 insertions(+) |
| m3-build-after-answers | 96.5 | 0.3341903 | 6 | 13 files changed, 442 insertions(+), 40 deletions(-) |
| r01-change | 54.3 | 0.2660158 | 9 | 9 files changed, 203 insertions(+), 38 deletions(-) |
| r02-change | 30.4 | 0.1691879 | 6 | 6 files changed, 129 insertions(+), 1 deletion(-) |
| r03-change | 28.1 | 0.1627105 | 6 | 5 files changed, 67 insertions(+), 1 deletion(-) |
| r04-change | 35.6 | 0.1723374 | 10 | 5 files changed, 119 insertions(+), 3 deletions(-) |
| r05-change | 32.9 | 0.1782108 | 7 | 5 files changed, 106 insertions(+), 1 deletion(-) |
| r06-change | 43.6 | 0.2082771 | 11 | 4 files changed, 143 insertions(+), 16 deletions(-) |
| r07-change | 24.8 | 0.1286652 | 7 | 5 files changed, 63 insertions(+), 5 deletions(-) |
| r08-change | 47.6 | 0.22749519999999998 | 10 | 5 files changed, 136 insertions(+), 14 deletions(-) |
| r09-change | 41.2 | 0.1820603 | 7 | 6 files changed, 162 insertions(+), 17 deletions(-) |
| r10-change | 54.9 | 0.231301 | 8 | 6 files changed, 208 insertions(+), 7 deletions(-) |

## Files
- `manifest.json`, `summary.json`: configuration and totals.
- `sessions/`: one record per session (prompt, cost, token use, the agent's last message).
- `owner-m*.json`: the agent's questions, how each was routed to the answer key, and the answers given.
- `score-*.json`: hidden-test results after each milestone and change round (all tests so far).
- `build/`: the code as it stood at the end. Its commit history is kept privately as a git bundle.
- Session transcripts are not published; they name the experimenter.
