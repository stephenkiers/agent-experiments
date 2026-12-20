# Running the queue

For a session asked to "run the test queue". You are the runner: you take tests one at a time and
hand each to a background agent. You do not run two tests at once.

## Loop

1. `git pull --ff-only` in your checkout, so you see tests other sessions have added.
2. `python3 queue/queue.py check`. Skip invalid specs; say which in your final report.
3. `python3 queue/queue.py claim --runner <a name for this session>`.
   - Exit 2 with "nothing is ready": the queue is drained. Go to the final report.
   - Exit 2 with "... is running": another runner has the machine. Stop; do not start a second test.
4. Start **one background agent** with the brief below, and wait for it.
5. When it reports, check what it says against the files: the results file exists, the spend ledger
   for that `BENCH_EXP` is under the cap, and for a public test `git log` shows the results commit.
6. `python3 queue/queue.py finish ID --result done|failed|stopped --spend X --note "one line"`.
   Add one line to `queue/LOG.md` (date, id, result, spend, where the results are) and commit it.
7. Go to 1. A failed or stopped test does not stop the queue, unless it failed for a reason that
   would fail every test (no model access, disk full, the harness itself broken).

Stop the loop when the owner asks. Stop only processes you or your agents started.

## Brief for the agent that runs one test

Give it the spec's path, the private note's path if the spec says `private: yes`, and these rules:

- Read the whole spec first, then `queue/README.md` "Standing rules". If the spec cannot be carried
  out as written, do not improvise a different test: write down why and report `stopped`.
- Set `BENCH_EXP=<id>` and `BENCH_CAP=<cap_usd>` for every model call, so the harness's ledger
  refuses to pass the cap. Hold a session's full limit against the cap while it runs.
- Record the environment before the first run (standing rule 9): run
  `experiments/devtools-exemption-speed/layers/env.py` into the results folder, and for a timed test
  start `sampler.py run` there for the whole test. Put the Mac and macOS version at the top of the
  results file.
- Before the first run, copy the spec's predictions into the results file unchanged. Add your own
  only if marked as the runner's.
- Reuse the harness under `harness/` where the spec's runner notes point. Harness you write goes in
  `harness/` for a public test and beside the private note for a private one.
- Agents under test run sandboxed to their work folder. They get only what the spec says they get.
- Record every departure from the spec as it happens: a killed session, a changed limit, an arm not
  run. Never delete a run.
- Public test: write the results into the file the spec names, add the short section to
  `EVIDENCE.md`, commit, and push. Before pushing, search what you are about to push for private
  repository names, issue numbers and personal paths, **read the search result**, and only then push.
- Private test: results stay in the private folder. Nothing but neutral totals goes in this
  repository, and nothing at all goes in if the spec does not ask for it. Never modify the private
  repository itself; work on a scratch copy.
- Finish with a report: the finding in one sentence, the table, each prediction held or wrong,
  spend against the cap, departures, limits.

## What the runner never does

- Release a `held` test. Only the owner does, by editing the spec.
- Raise a cap, add an Opus or Fable arm, or change a spec after its test has started.
- Push anything from a private test.
- Start a test marked `load: heavy` while the machine is plainly busy with other work (load average
  well above the number of cores); wait and look again, and say so in the log if you waited.

## Final report to the owner

Lead with three lists: finished (with the one-sentence finding and spend), needs the owner (held
tests and what each waits for), and failed or stopped (with the reason). Then the per-test detail.
