# Run 0012-arm3-tickets-r3

**Status: started.** This file is committed before the first session, then completed when the run ends.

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
