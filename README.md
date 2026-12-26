# planning-bench

**This is where I test how AI coding agents should plan, ask and build. What I learn here goes into
[claude-helpers](https://github.com/stephenkiers/claude-helpers), my Claude Code setup for planning,
review and shipping.**

claude-helpers is the tool; this repo is the evidence behind it. When a finding here holds up, I
apply it there. Some experiments (R12, R13) were run directly on claude-helpers' own code. Every
result, and its source, is listed in [`FINDINGS.md`](FINDINGS.md).

## The question

A small, open benchmark of AI coding agents, asking one question:

> When a person has said only part of what they want, how close does an agent's build land to the
> product they wanted, and what moves it closer?

Each experiment uses a simulated client: a model that holds 40 hidden product decisions and answers
only what it is asked. An agent asks questions (or doesn't), builds the service, and hidden
behaviour checks count how many of the 40 decisions the build got right. Every run is recorded,
including failures, and predictions are committed before the runs they predict.

## What to take from this

1. **Building isn't the hard part; knowing what to build is.** Given only the short request, a build
   matched about 11 of 40 decisions. Given the full decision record, it matched 40 of 40.
2. **Asking helps, then plateaus.** One asker reached about 22, and a panel of five viewpoints about 28.
3. **People correct a concrete guess better than they answer a question.** Showing the client the
   developer's guesses, plus every name it was about to invent, reached about 35. That is the best
   way of working found so far.
4. **Persona prose adds nothing beyond a one-line viewpoint.** A stronger model doesn't replace a
   panel, and lenses picked per request did worse than a fixed set.
5. **Review after the build improves the code, not the fit.** It doubled the code and cost about 4×
   the build.
6. **How the client replies matters.** Letter-only answers put wrong values into the record, and
   answers in words did not. One closing "now or later?" question stopped scope from silently
   growing.
7. **On real tickets, match the process to the size.** One unattended agent won every small,
   fully specified ticket at a fraction of the cost. claude-helpers' full pipeline won every medium
   ticket with open decisions, at 13–29× the cost. Only the pipeline got the owner's answers on
   those, so the process and the answers can't be separated.

Read the limits before repeating any of this: the bench covers one or two small products, a
simulated client, and two to five repeats per arm, and the real-ticket experiment covers seven tickets. Each source file states its own limits.

## Run it yourself and add to the data

Fork the repo, run an experiment on your own machine, and send your results as a pull request.
Repeats from other machines are the most useful thing anyone can add. With Claude Code and `gh`
installed, paste this into Claude Code:

> Fork and clone https://github.com/stephenkiers/agent-experiments with `gh repo fork --clone`, then
> read its `CONTRIBUTING.md` and follow "For Claude" in it. Show me which experiments I could repeat
> or extend, with what each one costs, and wait for me to pick one and set a dollar limit before you
> run anything. Afterwards, compare my results with the published ones and help me open a pull request.

Free options are included (checking the checks, adding a source). Paid runs need an API-backed
`claude` login and usually cost $1–5 each. Details and PR rules: [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Where to look

| If you want… | Read |
|---|---|
| Every result in one line each | [`FINDINGS.md`](FINDINGS.md) |
| Every round's evidence and limits on one page | [`EVIDENCE.md`](EVIDENCE.md) |
| How a round was designed, what was predicted, and what happened | `CHAPTER-2-RUN-<N>.md` (one per round) |
| Chapter 1, which closed without an answer | [`CHAPTER-1.md`](CHAPTER-1.md) |
| The rules every run follows | [`PROTOCOL.md`](PROTOCOL.md), [`CHAPTER-2-PLAN.md`](CHAPTER-2-PLAN.md) |
| What is planned next | `NEXT-EXPERIMENTS.json`, `NEXT-EXPERIMENTS-2.json`, [`LATER.md`](LATER.md) |
| Related work by others (not evidence) | [`OUTSIDE-SOURCES.md`](OUTSIDE-SOURCES.md) |

## Layout

| Path | What it is |
|---|---|
| `agent-facing/` | Everything an agent under test is given (requests, contracts). |
| `hidden/` | Answer keys, hidden checks and reference builds. **Never given to an agent under test.** |
| `harness/` | Scripts that run arms, simulate the client, score builds and check the checks. |
| `runs/NNNN-*/` | Chapter 1 runs. |
| `runs/ch2/NNNN-*/` | Chapter 2 runs. Each has a `README.md`, `manifest.json`, the build and its scores. `runs/ch2/SUMMARY.md` is rebuilt from them. |
| `runs/r12/`, `runs/r13/`, `runs/slop/` | Data for the R12, R13 and Slop experiments. |
| `build-tooling/` | Scripts, plans, blind packets and raw results behind R12 and R13. |
| `analysis/` | Comparison tables, always regenerated from run folders. |
| `queue/` | The test queue: well-defined tests any session can add, run one at a time. Start with `queue/README.md`. |
| `experiments/pipeline-vs-single-agent/` | Outside the bench: a multi-stage pipeline against one unattended agent on real tickets, with every pair, cost, judge verdict and confounder. |
| `experiments/devtools-exemption-speed/` | Outside the bench: does a macOS security exemption speed up a local check gate? Hypothesis, decision rule, timings and harness. |

## How a run is recorded

Every run gets at least two commits:

1. **Before:** the run folder, with `README.md` (what is tested and what is expected) and
   `manifest.json` (arm, model, tool version, prompts, and the commit of the brief and checks).
2. **After:** the build, the questions and answers, scores, cost and time, and a results section
   added to the same README, including anything that went wrong.

Runs are never deleted. A failed or misconfigured run stays, with a note saying why it is left out
of the analysis.

## Running it

Requires Python 3 and the `claude` CLI. Builders run outside the repository, in
`~/planning-bench-work/` (override with `BENCH_WORK`), and spend real money under a per-round cap.

```
python3 harness/check_suite.py 10                  # chapter 1: the reference build passes 10 times, and every seeded bug is caught
python3 harness/score.py <build-dir> --milestone m2  # chapter 1: score a build
python3 harness/ch2/stage2.py <arm> <repeat> [source-run]  # chapter 2: one build (spends money)
```

Each chapter 2 round names its own runner script in `harness/ch2/`. Read the docstring at the top of
a runner before starting it; there is no dry-run mode.

## License

[CC0 1.0](LICENSE): public domain. Copy it, change it, apply it, use it commercially, train on it,
with no conditions. Credit or a link back is appreciated but not required; GitHub's "Cite this
repository" button gives a ready-made citation. Improvements and repeats are welcome as pull
requests (see [`CONTRIBUTING.md`](CONTRIBUTING.md)).
