# Adding to the dataset

Anyone can fork this repo, run experiments on their own machine, and send the results back as a
pull request. Repeats from other machines, accounts and CLI versions are some of the most useful
data this bench can get: every result in [`FINDINGS.md`](FINDINGS.md) rests on 3 to 5 repeats from
one machine.

## The easy way: ask Claude

With [Claude Code](https://claude.com/claude-code) and the GitHub CLI (`gh`) installed, paste this
into Claude Code:

> Fork and clone https://github.com/stephenkiers/agent-experiments with `gh repo fork --clone`, then
> read its `CONTRIBUTING.md` and follow "For Claude" in it. Show me which experiments I could repeat
> or extend, with what each one costs, and wait for me to pick one and set a dollar limit before you
> run anything. Afterwards, compare my results with the published ones and help me open a pull request.

Nothing runs and no money is spent until you choose an experiment and a limit.

## Ways to contribute

| Kind | What it is | Cost |
|---|---|---|
| **Repeat** | Rerun an existing arm exactly as it was run. Tells us whether a result holds on another machine. | Most runs cost $1–5 in API usage |
| **Extend** | Run an arm from `NEXT-EXPERIMENTS.json`, `NEXT-EXPERIMENTS-2.json` or `LATER.md` that has not been run yet. Write the predictions first (see `CLAUDE.md`). | Depends on the round; set a cap |
| **Be the client** | Answer an asking run yourself, as the product's owner, instead of the simulated client. The bench's biggest open question is whether its simulated client behaves like a real person (N14, R11). | Your time |
| **Add a source** | A paper, post or measurement that bears on the question. It goes in `OUTSIDE-SOURCES.md`, marked unverified. | Free |
| **Check the checks** | Run `python3 harness/check_suite.py 10`. It costs nothing and confirms the chapter 1 checks still pass. Report anything that fails. | Free |

## Rules for a pull request

By opening a pull request you agree that your contribution is released under
[CC0 1.0](LICENSE), like the rest of the repo.

1. **Your runs go in `runs/contrib/<your-github-handle>/`.** The harness numbers runs within
   `runs/ch2/`, so numbers from different forks clash. After your runs finish,
   `git mv runs/ch2/NNNN-<name> runs/contrib/<handle>/NNNN-<name>` for each one you made.
2. **Keep everything the harness wrote**, failed or stopped runs included: `README.md`,
   `manifest.json`, scores, sessions and the build. Add a note to a run's README if it went wrong.
3. **Don't edit anything outside your own folder,** apart from `OUTSIDE-SOURCES.md` and a short
   results section in your PR description. The maintainer updates `FINDINGS.md` after reviewing.
4. **Don't change `hidden/`, `agent-facing/` or `harness/` in a results PR.** A harness fix is
   welcome, but as its own PR, because it changes what every later run measures.
5. **Scrub before you push.** No home paths, emails, account names or API keys. The harness already
   writes `~` for your home directory; check the session records anyway with
   `grep -rn -E "/Users/|/home/|@" runs/contrib/<handle>/`.

## What each run records

The harness saves an `environment` block with every run and model call (`harness/envrecord.py`):

- **Claude:** CLI version, model asked for and model ids that answered, effort, context window,
  pinned auto-compact window, compaction count, peak context, tool list, hashes of the system
  prompt and tool definitions, CLI flags, and the repo sandbox settings file if one was passed.
- **Machine:** OS, CPU count, load, date.
- **Environment variables:** names of `CLAUDE*`, `ANTHROPIC_*` and `BENCH_*` variables. Values only
  for a short non-secret list. Never tokens, emails, account names or home paths.
- **Codex calls:** model and reasoning effort.

Sessions no longer inherit `CLAUDE*` or `ANTHROPIC_*` variables from your shell, except the ones
needed to log in. To pin the auto-compact window, set `BENCH_COMPACT_WINDOW=<tokens>` or pass
`--compact-window` to `run_session.py`. Unset means the CLI's own default.

Every session also starts with `CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1`
([documented](https://code.claude.com/docs/en/advisor)), recorded as `advisor_tool_disabled`. The CLI
offered its advisor tool even under `--restricted`: nearly every matched transcript from before this
names an advisor model, with no calls to it (`analysis/environment/summary.json`).

### Runs from before this was recorded

`python3 harness/environment_backfill.py` rebuilds what it can from run folders and local
transcripts into `analysis/environment/`. Each entry keeps `recorded` (written at the time) apart
from `recovered` (rebuilt later). Long shared values are in `shared-values.json`. The transcripts are
only on the maintainer's machine, so don't rerun it from a fork: it would overwrite these files.

It cannot recover:

- the OS version and the launching shell's variables; load and CPU count only where a manifest has them;
- the context window, except where a call's record kept `modelUsage`;
- the auto-compact setting (only hinted at by the size at which a session compacted);
- anything from the transcript for calls that could not be matched to one;
- the model and reasoning effort of past codex calls (they ran without saving a session);
- calls that left no call record under `runs/`;
- the text that hooks, skills or `CLAUDE.md` added outside the system prompt (not in the hash).

## For Claude

You are helping someone outside the project add to this dataset from their own machine. Read
`README.md`, `FINDINGS.md` and `CLAUDE.md` first. The rules in `CLAUDE.md` apply to you too.

1. **Check the setup.** Python 3, the `claude` CLI logged in, `gh` logged in, and the clone being a
   fork (`git remote -v`). Make a branch, `contrib/<handle>-<short-name>`.
2. **Offer choices; don't pick.** List three to five options from the table above. For a repeat or
   an extension, name the round file, the runner in `harness/ch2/`, and the usage line at the top of
   the runner. Estimate the cost from `cost_usd` in the `summary.json` of past run folders for that
   arm. Include at least one free option. Wait for the user to choose.
3. **Agree a dollar limit before running anything paid.** Pass it as `BENCH_CAP=<dollars>` and use
   a private ledger: `BENCH_LEDGER=private/contrib-spend.jsonl`. Builders work in
   `~/planning-bench-work/` (or `BENCH_WORK`). Tell the user roughly how long it will take.
4. **Run it, then report plainly.** Show the user their numbers next to the published ones from the
   round file: the same arm, the same measure, and the repeats behind each. Say whether the
   difference is inside the noise (about 2 of 40). Say what went wrong, if anything. Don't round a
   miss into a match.
5. **Talk it through.** Ask what the user noticed and whether they want to run more. If they acted
   as the client, ask how the agent's questions felt compared with how they would really answer.
6. **Prepare the pull request** only when the user asks. Follow "Rules for a pull request" above,
   run the scrub check, show the user the full list of files to be pushed, and open the PR with
   `gh pr create` against `stephenkiers/agent-experiments`. Fill in the PR template. Never push to
   or open a PR against any other repository.
