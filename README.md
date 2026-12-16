# planning-bench

An open experiment in two chapters.

1. **Chapter 1 (closed):** does a heavier planning and review process make an AI-built app cheaper
   to change than a single agent does? It could not answer: a single agent did not break on a
   well-specified app (runs 0001 to 0016). See `CHAPTER-1.md`.
2. **Chapter 2 (first round of runs complete):** when a person has only said part of what they
   want, how close does an agent's build land to the product they wanted, and what moves it closer?
   Handed the full record of decisions, the builder matched 40 of 40. From the short request alone
   it matched about 11. Asking questions reached about 28, and the best way of working found so far
   reached about 35.

**Start with `EVIDENCE.md`.** It collects every chapter 2 measurement on one page, with what each
tested and how far it can be trusted.

## Layout

| Path | What it is |
|---|---|
| `EVIDENCE.md` | Chapter 2 on one page: every arm, its score, what is still missed, the limits. |
| `CHAPTER-2-PLAN.md`, `CHAPTER-2-RUN-1.md` | Chapter 2's design, then everything that was run, in order, with the predictions made beforehand. |
| `runs/ch2/` | Chapter 2 run folders, with `SUMMARY.md` rebuilt from them. |
| `LATER.md` | Experiments set aside for later. |
| `PROTOCOL.md` | The question, the arms, the measures and the rules. Frozen by a tagged commit before any run that counts. |
| `agent-facing/` | Everything an agent under test is given. |
| `hidden/` | Answer key, black-box tests and a reference build. Never given to an agent under test. |
| `harness/` | Scripts that score a build and check the tests themselves. |
| `runs/NNNN-<name>/` | One folder per run: what it tested, how it was configured, what happened, and its records. |
| `analysis/` | Scripts and tables that compare runs. Always regenerated from the run folders. |
| `experiments/pipeline-vs-single-agent/` | Outside the bench: a multi-stage pipeline against one unattended agent on real tickets, with every pair, cost, judge verdict and confounder. |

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

- One model family, one small product per chapter, one scripted product owner. Three builds per way
  of working in chapter 2.
- `hidden/` is public in this repository. Agents under test run without web access and without
  access to this folder, but a future model could have seen it.
- Raw session transcripts are published only for runs made with a clean configuration. Earlier
  pilot runs publish extracted numbers only, and say so.
