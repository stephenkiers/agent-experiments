# Run 0001: pilot, single agent, milestone 1

**Excluded from analysis.** This run was a smoke test of the harness. It was not sandboxed and it
loaded the experimenter's personal Claude Code configuration. This folder was written after the run,
not before it; later runs record their intent in a commit before they start.

## What it tested

Whether the pieces work end to end: an agent reads the brief, may ask questions, gets answers from
the key, builds, and the hidden tests score the result.

## What was expected

No prediction was written down beforehand.

## What happened

| | |
|---|---|
| Sessions | 2 (one to ask questions, one to build) |
| Questions asked | 6, covering all five answer-key decisions (`QUESTIONS.md`, `ANSWERS.md`) |
| Hidden tests | 24 of 24 passed (`score.json`) |
| Key decisions | 5 of 5 right |
| Cost | $0.30 (`metrics.json`) |
| Session time | 49 seconds |
| Code written | about 270 lines of app code and 120 lines of its own tests (`build/`) |

## What it shows

- The harness works end to end.
- Milestone 1 alone will not separate the arms: the plainest arm got a perfect score.

## Problems with this run

- **Personal configuration leaked in.** The agent's questions each came with a suggested answer, a
  style that comes from the experimenter's own settings. About 100,000 cached input tokens per
  session also came from that configuration, so the cost is not representative.
- **Not sandboxed.** Nothing stopped the agent reading other folders, including `hidden/`. Nothing
  suggests it did, but that was not prevented.
- **No history of the build.** The agent did not commit its work, so the build is one snapshot.
- **Raw records are not published** for this run because they contain the experimenter's settings.
  `metrics.json` holds the numbers extracted from them.
- One answer went slightly beyond the key: question 4 also asked about surrounding spaces, which got
  "your call".
