# Protocol (draft, not frozen)

## Question

When an app is built and then changed many times by AI agents, does the process used at the big
decisions change how well the app holds up, and at what cost in money, time and human attention?

## What is believed going in

1. A single agent builds a small, well-specified piece of work correctly. (Pilot run 0001 agrees.)
2. Differences between processes appear later: when new milestones land on existing code and when
   many small changes pile up.
3. Reviewers that work without seeing each other catch more than one session covering the same
   angles in turn, but cost more. Whether the gain is worth the cost is the open question.

Each of these can turn out false. The experiment is built so that a "no difference" result is
visible and publishable.

## The app

Code Duel, a code-breaking game for children (see `agent-facing/BRIEF.md`), served over HTTP, in
Python with the standard library only.

- **Milestone 1:** practice mode against the computer. *(written)*
- **Milestone 2:** two players on two devices, session identities, a lobby, turn-based duels, many
  duels at once. *(written)* Its answer key includes one decision (K10) that was already settled in
  milestone 1, to see whether earlier answers are carried forward.
- **Milestone 3:** accounts and saved games that survive a restart. *(written)* From here on the
  hidden tests kill the server without warning and start it again on the same data folder.
- **Change rounds:** a fixed script of small changes applied after milestone 3, one at a time
  (`agent-facing/rounds/`). The first ten are written: hard mode, hints, forfeit, rematch, stats,
  leaderboard, logout, private duels, owned practice games, account deletion. Each round is one fresh
  plain session, the same in every arm, with no questions allowed. The rounds are the measuring
  instrument: the arms differ only in how the milestones were built, and the rounds show how well the
  resulting code takes change. After every round the build is scored against every hidden test so far
  (173 after round 10).

Milestones and changes are revealed one at a time. Each build continues from its own earlier code.

## Arms

Arms differ only in how the **milestones** are planned and built. Each arm adds one thing to the arm
above it.

| Arm | Process at each milestone |
|---|---|
| 1. Single agent | One session, no written plan |
| 2. Plan, then build | Adds a written plan in the same session |
| 3. Tickets | Adds a split into tickets, one agent per ticket, merged |
| 4. Blind panel plan | Adds planning by several experts who cannot see each other |
| 5. Panel plan and panel review | Adds an expert review of each piece of work before it merges |
| 6. Goal check after merge | Arm 3 plus one short session after each merge that compares the code with the goal and may order a cleanup |

The **change rounds** are done the same way in every arm: one plain agent per change, no planning
process. They are the measuring instrument.

## The scripted product owner

Agents may ask product questions once per milestone (`agent-facing/HOW-TO-ASK.md`). Answers come
only from `hidden/answer-key.md`, in its fixed wording. Anything not on the key gets "Your call."

## Measures

Recorded for every session and every round:

- **Hidden tests passed**, including tests for earlier milestones (regressions).
- **Key decisions right or wrong**, and whether the agent asked about each.
- **Questions asked that were not on the key** (human attention spent for nothing).
- **Cost in dollars and tokens, and wall time.**
- **Cost of each change round** in tokens and lines touched. A rising trend is the sign of rot.
- **Structure**, as supporting evidence only: file sizes and number of files touched per change.

## Controls

- Same model, same brief, same milestone and change text, same answer key for every arm.
- Every session runs sandboxed: it can read and write only its own build folder, has no web access,
  and loads none of the experimenter's personal configuration.
- The harness commits the build after every session, so each round can be diffed.
- At least three builds per arm. One build shows nothing.
- The hidden tests are checked before use: a reference build must pass repeatedly and each seeded
  bug must be caught (`harness/check_suite.py`).

## Calibration probes

Before the arms are compared, the plainest way of working (arm 1, one session per milestone) is run
through milestone 3 and the ten rounds to see whether and where it breaks. These runs are marked
`"purpose": "calibration"`, are never compared with anything, and are used only to size the
experiment.

**Break, defined before the probes ran:** the first stage at which a hidden test that passed at the
previous scoring fails, and stays failed at the next two scorings. A regression in the last two
stages cannot be confirmed and is reported as unconfirmed. `harness/breaks.py` applies the rule.

If the probes do not break, the rounds are too easy or too few for this model, and the experiment
needs harder rounds, more rounds or a weaker model before a comparison of arms can show anything.

The hidden tests are checked the same way as before: `harness/check_suite.py` runs them against a
reference build (must pass every time) and against 48 copies of it with one seeded bug each (each
must fail its named test).

## Before this protocol is frozen

- Use the calibration probes to decide how many change rounds are needed, and write them.
- Fix the comparisons and the decision rule in advance.
- Confirm the sandbox with a test run that tries to read outside its folder.
- Measure the cost of one full build of the cheapest arm and one of the most expensive.

## Known weaknesses

- A small app may not rot within 30 changes. If so, the finding is limited to apps of this size.
- The answer key rewards asking. An arm that asks everything looks good on decisions and bad on
  human attention; both numbers must be read together.
- The person running the experiment built one of the processes being tested.
