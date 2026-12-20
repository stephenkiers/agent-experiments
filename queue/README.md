# Test queue

A list of well-defined tests that run one at a time, in order, without anyone watching. Any agent
or person can add a test; every test is a file anyone can read; a runner takes the next one,
runs it, files the evidence and takes the next.

```
python3 queue/queue.py list      # every test, in run order, with its state
python3 queue/queue.py check     # every spec has what a runner needs
python3 queue/queue.py show ID   # one spec
```

## Adding a test

Write one file, `queue/tests/<order>-<id>.md`, and commit it. `<order>` is a three-digit number;
lower runs first. Copy `queue/TEMPLATE.md`. Run `queue.py check` before committing.

A test goes in the queue only when a runner could carry it out without asking anybody anything.
That means the spec states:

- **the question** in one or two sentences;
- **the arms**, and for each what exactly is different;
- **one named baseline**, run on the same day as the arms it is compared with;
- **the measures**, and where the scoring comes from;
- **repeats and money**: how many repeats, a cap in dollars, and what is dropped first if the money
  runs short (an arm is dropped whole and recorded as not run; it is never shrunk);
- **predictions**, written by the author before the test is queued. Wrong ones stay;
- **stop rules**: when the runner stops early and files what it has;
- **where the evidence goes**;
- **runner notes**: scripts to reuse, harness still to write, traps.

A spec is not edited once its test has started. A change after that is a new test.

### Front matter

| Field | Meaning |
|---|---|
| `id` | Short and unique. Also used as `BENCH_EXP`, so the cap counts this test's spend only. |
| `title` | One line. |
| `status` | `ready`, `held` (give `held_for`) or `draft`. Only `ready` tests are taken. |
| `held_for` | What a held test waits for, e.g. `owner approval of the budget`. Only the owner releases a hold, by editing the file. |
| `after` | Ids that must be `done` first (optional). |
| `cap_usd` | The most this test may spend on model calls. |
| `private` | `yes` if it uses a private repository or private replies. See below. |
| `models` | Which model does what, e.g. `sonnet experts, opus marker`. |
| `load` | `light` or `heavy` (optional). Heavy tests time builds and want a quiet machine. |
| `added_by` | Who or which session proposed it. |

### Private tests

This repository is public. A test that uses a private repository or a person's own replies still
gets a public spec, written neutrally: "a private project", no repository name, no issue numbers,
no personal paths, no code. The one exception is the name **Lotl**, the owner's own product, which
may appear (owner's decision, 2026-12-20); its test names, issue numbers, paths and code may not.
What a runner needs beyond that (which repository, where the materials
are) goes in a note of the same id in the private folder, which is not in git:
`private/queue/<id>.md` under the main checkout, or `$BENCH_PRIVATE_DIR/<id>.md`.

A private test's raw results stay in the private folder. Only neutral totals (counts, percentages,
dollars) come back into this repository.

## Standing rules every queued test inherits

1. Predictions before any run. One change against one named baseline.
2. Asking-only tests: five repeats. Builds: three. A difference under about 2 of 40 is noise.
3. Record cost, wall time and the words a person had to read.
4. Agents under test are sandboxed to their work folder (`harness/sandbox-settings.json`).
5. No Opus or Fable arm unless the spec's `models` line says so and the owner approved it. Opus as
   the client stand-in or the marker is the usual instrument.
6. A test that is dropped or stopped gets a written reason. Runs are never deleted.
7. An arm designed after seeing results is flagged as such.
8. A result that looks far out is rerun on a later day before it is believed.
9. Record the environment of every run, at its start, next to its results: the Mac (model, chip,
   cores, memory), the macOS version and build, the XProtect version, SIP, power, load, and the
   versions of every tool the test uses (Claude Code, models, compilers, runtimes). For tests that
   time anything, also run a load sampler for the whole run, so other work on the machine and any
   sleep show up next to the numbers. `experiments/devtools-exemption-speed/layers/env.py` and
   `sampler.py` do both; `analysis/environment/` holds the same record for older rounds. Results
   name the Mac and macOS version at the top, not in a footnote.

## State

`status` in the file is the author's intent. What happened (running, done, failed, stopped, spend)
is kept by `queue.py` in the repository's shared git folder, outside the tree, so all worktrees on
one machine agree and only one test runs at a time. `queue.py list` shows both. A claim left by a
runner that died (the machine restarted, or 24 hours passed) can be taken again; `queue.py release
ID` puts one back by hand.

Finished tests are also listed in `queue/LOG.md`, which is in git.

## Running the queue

See `queue/RUNNER.md`. In short: tell a session "run the test queue in planning-bench".
