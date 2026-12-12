# Run 0015-arm1-single-agent-r2

**Status: started.** This file is committed before the first session, then completed when the run ends.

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
