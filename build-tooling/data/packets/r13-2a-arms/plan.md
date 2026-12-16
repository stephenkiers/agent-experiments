# flow3 experiment bed, wave 2a: arm runs (the same ticket more than once)

Epic ticket E3 (`~/.claude/plans/flow3-pluggable-stages.md`). Builds on wave 1 (already on this branch):
`run --config <overlay> --arm <label>`, flow state keys `arm`, `config_sha256`, `config_resolved`.

Goal: two or more arms of one ticket run side by side from the same base commit, each with its own flow dir,
worktree and branch, and none of them can merge. A run without `--arm` behaves exactly as today.

## Context

- `scripts/flow3/state.py:167-250` — `FlowDir.create` (per-issue create lock, `<issue>-<slug>` dir, refuses a
  second flow for the issue), `FlowDir.find` (globs `<issue>-*`).
- `scripts/flow3/gitops.py:122` — `worktree_path_for` (`<issue>-<slug>` sibling of the repo root).
- `scripts/flow3/steps/worktree.py:40-60` — branch `flow3/<issue>-<slug>`, base ref.
- `scripts/flow3/cli.py` — `cmd_run`, `cmd_status` (1034), `cmd_merge` (1193), resume/answer/merge argument
  parsing (they take `<repo> <issue>`).
- `scripts/flow3/engine.py` — `MERGE_STAGES`, how ship and merge_gate are entered.
- `scripts/tower/` — `reader.py`, `tickets.py`, `lineup.py` read flow dirs; they must not break on arm dirs.

## Implementation steps

1. **Flow identity.** A flow is identified by `(issue, arm)`; `arm=None` is today's flow. Arm flow dir name:
   `<issue>-<slug>@<arm>`. `FlowDir.create(..., arm=None)` and `FlowDir.find(repo, issue, arm=None)`:
   - `find(arm=None)` must ignore `@` dirs (today's glob `<issue>-*` would match them — fix it).
   - `find(arm="x")` matches only `<issue>-*@x`.
   - The create lock becomes per `(issue, arm)`; a second create of the same arm is refused as today.
2. **CLI addressing.** Every command that takes `<repo> <issue>` (resume, answer, status filters, stop, wait,
   merge, merged-elsewhere, and any other) accepts `--arm <label>` and resolves with `find(..., arm)`. Where a
   command is given an issue that has arm flows but no plain flow, its "no flow" error lists the arms.
3. **Worktree and branch.** For an arm flow: worktree `<issue>-<slug>-<arm>`, branch `flow3/<issue>-<slug>-<arm>`.
4. **Same base.** `run --base-sha <sha>` (any flow, arm or not): the worktree stage cuts the branch at that
   commit instead of the fresh base tip, and records it. Refuse a sha not reachable from the configured base.
   The default for an arm flow when `--base-sha` is absent: if another arm of the same issue already exists,
   use its recorded base sha (so arms started minutes apart still share a base); else the fresh tip.
5. **No merge for arms.** An arm flow never ships or merges: when it would enter `ship`, it finishes instead
   with status `done` and outcome `arm-complete` (record it; worktree and branch kept). Implement in the engine
   (not the pure driver) or via a driver parameter `stop_before_ship: bool`; keep `driver.step` pure. `merge`,
   `merge --merge` and `merged-elsewhere` refuse an arm flow with: `arm flows never merge; pick the winner and
   ship its branch by hand`.
6. **Visibility.** `status` shows the arm label beside the issue. Tower readers treat an arm dir as its own
   row labelled `#<issue> [<arm>]` and offer no merge action for it (find where merge actions are offered and
   skip arm rows). Keep Tower changes minimal: label and no-merge only.
7. **Docs.** `docs/v3/USING.md` "Running experiments": add arms (`--arm`, `--base-sha`, arm-complete, no merge,
   how to ship a winner by hand: `git -C <wt> push` then open a PR yourself).

## Tests

- state: find ignores arm dirs for plain lookups; find by arm; two arms of one issue coexist; same arm twice
  refused.
- worktree: arm branch/worktree names; `--base-sha` honoured; second arm reuses the first arm's base sha.
- engine/cli: arm flow ends `arm-complete` instead of ship; merge commands refuse arm flows; `--arm` on resume
  and answer reaches the right flow; plain flow unchanged.
- tower: an arm dir is read without error and offers no merge.

## Verification

Run the check command in your instructions (minimum check) until green. Not the full suite.

## Done when

Two arms and a plain flow of the same issue can exist and be driven independently, and no arm can merge.

## Open questions

None
