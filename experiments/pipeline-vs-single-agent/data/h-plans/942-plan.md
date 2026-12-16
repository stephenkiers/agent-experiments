# #942 — flow3: record changed lines, cost, active time and check time per ticket

## Goal

Each flow gets one stats row: changed lines, spend, active time, time waiting on a person, check minutes
(queue wait separate). `python3 -m scripts.flow3 stats` prints one line per ticket. The point is to compare
small and large tickets later, so the numbers must survive worktree cleanup.

## What already exists (read these first)

- `<home>/.claude/flow3/<repo>/<flow>/events.jsonl` is the flow's event log. Shapes seen in a real flow:
  - `call`: `cost_usd`, `duration_ms`, `role`, `model`.
  - `check`: `mode`, `ok`, `duration_secs`, `queue_wait_secs`, `lane`.
  - `check_reused`: a reused check (no time spent).
  - `transition`: `event`, `stage`, `to_stage`, `status` (`running`, `waiting_human`, `merge_gate`, `stopped`,
    `parked`, `done`, ...). Every status change is a transition, with `ts`.
  - `driver_start`, `stage_start`, `stage_end`, `park`, `stop`, `merge_gate`.
- `state.cost_of(events)` in `scripts/flow3/state.py:132` sums call cost.
- `inbox.build_row` in `scripts/flow3/inbox.py:104` builds the status row; `cmd_status` in
  `scripts/flow3/cli.py:1026` prints it. Follow the same `collect` → render pattern and the same
  `--repo-root` / `--json` flags.
- `state.json` has `base`, `branch`, `worktree`, `repo_root`, `pr`, `issue`, `title`, `created`.

## Design

1. **Record changed lines at the merge gate.** When a flow reaches the merge gate (where the `merge_gate`
   event is written; grep for it), also append a `diffstat` event: `files`, `insertions`, `deletions`,
   and split `test_insertions` / `test_deletions` for paths under `tests/` or matching `test_*` / `*_test.*`
   / `*.test.*`. Compute with `git diff --numstat <merge-base of origin/base and HEAD>..HEAD` in the
   worktree. Binary files (`-`) count as files only. Failure to compute writes nothing and never stops the
   flow. Write a new one each time the gate is reached again (a send-back); the stats use the newest.

2. **New module `scripts/flow3/stats.py`**, pure over an events list plus the state doc:
   - `cost_usd`: `state.cost_of(events)`.
   - `model_secs`: sum of `call.duration_ms` / 1000.
   - Time by status: walk `transition` events in order; each interval runs from one transition's `ts` to the
     next (the last open interval ends at the last event's `ts`, not now, so a dead flow does not grow).
     Before the first transition, time counts from `created`. Report `active_secs` (`running`),
     `waiting_human_secs` (`waiting_human`, `merge_gate`, `parked`) and `stopped_secs` (`stopped` and
     anything else), and `wall_secs` (first to last event).
   - `check_secs`: sum of `check.duration_secs`; `check_queue_secs`: sum of `queue_wait_secs`;
     `checks`: count; `checks_reused`: count of `check_reused`.
   - `lines`: the newest `diffstat` event, or, when there is none and the flow's branch still exists in
     `repo_root`, the same numstat computed live against `origin/<base>` (mark `lines_source: "live"`);
     otherwise `null`.
   - `cards`: number of human reply files is not reliable; instead count cards from the flow's question
     batches if a helper exists (`questions.py`), else omit. Do not invent a source.
   - `outcome`: the flow's status (`done` with the PR, `merge_gate`, `stopped`, ...).
   - `stats_for(flow) -> dict` and `collect(repo_scope) -> list` mirroring `inbox.collect`'s discovery
     (reuse its flow-listing helper rather than re-walking the directory).

3. **CLI** `stats` subcommand in `scripts/flow3/cli.py` with `--repo-root` and `--json`. The text view is one
   line per flow, sorted by `created`:

   ```
   #1053 merge_gate   +412/-38 (tests +260/-4)  $9.81  active 1h02m  waiting 46m  checks 6m10s (+12s queue, 29 runs)
   ```

   Then a totals line. Missing values print `-`.

4. **Docs**: one short paragraph in `docs/v3/USING.md` beside `status`, naming the command and what each
   column means. Keep it short.

## Tests

New suite `tests/test_flow3_stats.py` (must `import _test_harness` first). Build events lists by hand:

1. Cost and model seconds sum over `call` events; non-numeric cost skipped.
2. Status intervals: running → waiting_human → running → merge_gate gives the expected active and waiting
   seconds; time before the first transition counts from `created`; the last interval ends at the last event.
3. Check minutes and queue wait sum separately; `check_reused` counted, not timed.
4. The newest `diffstat` wins over an older one.
5. The numstat parser splits test and non-test paths and treats binary rows as files only.
6. The CLI `stats --json` over a temp `FLOW3_HOME` with one flow dir prints the row (follow how
   `tests/test_flow3_inbox.py` builds a flow dir).
7. The merge-gate path writes a `diffstat` event in a real temp git repo (follow the existing tests that
   drive a flow to the gate; if that is too heavy, test the function that writes the event directly with a
   temp repo and a FlowDir).

## Checks

`ruff check .`, `python3 -m mypy` (`scripts/flow3/` is already in `mypy.ini`), the new suite,
`tests/test_flow3_inbox.py`, and the suites that cover the merge-gate path you touched. Then the minimum check.

## Commit

`feat(flow3): per-ticket stats — changed lines, cost, active, waiting and check time (#942)`

Closes #942.
