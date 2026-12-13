# Chapter 1: does a single agent break on a well-specified app?

**Status: closed.** Runs 0001 to 0016. Nothing here compares ways of working; the chapter ended
before a comparison was worth running.

## What was asked

Does a heavier planning process (plan first, split into tickets, expert panels) leave an AI-built app
in better shape than one plain agent session per milestone, once changes pile up?

## What was built to find out

- An app brief, Code Duel, revealed in three milestones and then ten change rounds
  (`agent-facing/`).
- A scripted product owner that answers an agent's questions only with fixed wording from a hidden
  answer key of 15 decisions (`harness/owner.py`, `hidden/answer-key.md`).
- 173 hidden black-box tests and a reference build. The reference passes all of them; each of 48
  copies with one seeded bug fails its named test (`harness/check_suite.py`).
- A sandboxed runner that records every session, score and cost per run folder (`harness/`).

## What happened

| Runs | What | Result |
|---|---|---|
| 0001, 0002 | Pilot runs. 0001 was not sandboxed and is excluded. | Launcher and scoring fixed. |
| 0003 to 0012 | Sonnet, three ways of working (single agent, plan then build, tickets), milestones 1 and 2, three repeats each plus one trial. | Every run passed 59 of 59 tests with every key decision right. Cost $0.55 to $1.75 per run. |
| 0013 | Haiku, single agent, milestones 1 and 2. (The summary table lists it as sonnet; its manifest says haiku.) | 51 of 59, four key decisions wrong. It asked two questions. |
| 0014 to 0016 | Sonnet, single agent, milestones 1 to 3 and ten change rounds. Calibration probes with a break rule written down first. | 173 of 173 at every stage in all three. No break. About $3 per run. |

## What it shows

1. **On this app, the plainest process is already at the ceiling.** A single Sonnet session per
   stage passed everything through 13 stages, three times. No heavier process can score higher, so
   comparing them here would show nothing.
2. **The tests can tell builders apart.** Haiku failed eight tests, and every seeded bug is caught.
3. **Where Haiku failed, it had not asked.** Its wrong decisions were ones it never asked about. The
   Sonnet runs asked about nearly every key decision and were told the answer.

## Why the chapter was closed

The design answered a question nobody had: whether an agent can build a well-specified app without
breaking it. The brief was nearly complete, agents were told to ask, and the answer key held only
decisions any careful engineer asks about. The real question is different: **how do you build the
right product when the knowledge you start with is incomplete**, and some of what matters is only
discovered when someone asks the right question. Chapter 2 is designed around that.

## Limits

- Three repeats at most per condition; treat as direction.
- The tests see behaviour over HTTP only. Code quality was not measured.
- A build that never shows the secret after a loss is marked wrong on K1 as well as K5.
- Haiku's reported cost ($0.06) looks too low and is not relied on.
