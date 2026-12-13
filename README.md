# planning-bench

An open experiment: does a heavier planning and review process make an AI-built app cheaper to
change over time than a single agent does, and is the difference worth what it costs?

**Status: chapter 1 closed, chapter 2 in design.** Chapter 1 (runs 0001 to 0016) found that a single
agent did not break on a well-specified app, so the comparison it was built for could not show
anything. See `CHAPTER-1.md`. The question has changed to: how do you build the right product from
incomplete knowledge?

## Layout

| Path | What it is |
|---|---|
| `PROTOCOL.md` | The question, the arms, the measures and the rules. Frozen by a tagged commit before any run that counts. |
| `agent-facing/` | Everything an agent under test is given. |
| `hidden/` | Answer key, black-box tests and a reference build. Never given to an agent under test. |
| `harness/` | Scripts that score a build and check the tests themselves. |
| `runs/NNNN-<name>/` | One folder per run: what it tested, how it was configured, what happened, and its records. |
| `analysis/` | Scripts and tables that compare runs. Always regenerated from the run folders. |

## How a run is recorded

Every run has two commits at least:

1. **Before:** the run folder with `README.md` (what is being tested and what is expected) and
   `manifest.json` (arm, model, tool version, prompts, the commit of the brief and tests).
2. **After:** the build, questions and answers, scores, cost and time, and a results section added to
   the same README, including anything that went wrong.

Runs are never deleted. A run that failed or was set up wrongly stays, with a note saying why it is
excluded from analysis.

## Checking the tests

```
python3 harness/check_suite.py 10      # reference build passes 10 times; every seeded bug is caught
python3 harness/score.py <build-dir> --milestone m2   # score a build; m2 also runs the m1 tests
python3 harness/score.py <build-dir>   # score one build
```

## Limits to keep in mind

- One model family, one small app, one scripted product owner.
- `hidden/` is public in this repository. Agents under test run without web access and without
  access to this folder, but a future model could have seen it.
- Raw session transcripts are published only for runs made with a clean configuration. Earlier
  pilot runs publish extracted numbers only, and say so.
