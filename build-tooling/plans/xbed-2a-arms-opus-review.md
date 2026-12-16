# Fix pass

This branch already implements the plan below. An independent review of the branch found the problems listed under "Review findings". Fix those problems only. Do not redo or restructure work that is already done. If a finding is wrong, leave the code and say why in your report.

## Review findings

## 1. Plan steps missing or only partly done

- **Step 6:** "Tower readers treat an arm dir as its own row labelled `#<issue> [<arm>]` and offer no merge action for it."
  - `scripts/tower/reader.py:snapshot` puts arm rows in a new `out["arms"]` list, but nothing in `scripts/tower/` reads that key. The orchestrator, server, lineup and UI never show an arm, so there is no row in Tower at all.
  - The `label` and `merge: False` fields are set but nothing reads them.
  - `docs/v3/USING.md` says "Tower lists an arm as its own row, `#<issue> [<arm>]`, with no merge action". Tower does not do that.
- **Step 2:** "Every command that takes `<repo> <issue>` … accepts `--arm`", and "its 'no flow' error lists the arms."
  - `reply` (`cmd_reply`, with `#<issue>:` blocks) cannot address an arm flow.
  - `merged-elsewhere` with no plain flow prints `no flow for #N …; nothing to do` and exits 0. It does not list the arms, because it skips `_no_flow`.
  - The docs say "and the rest" as if every command takes `--arm`.
- **Step 4:** "if another arm of the same issue already exists, use its recorded base sha."
  - `steps/worktree.py:_sibling_base_sha` reads only `data("worktree").base_sha`. That value is written at the very end of the worktree stage, after install and the base check, unless the sibling was started with `--base-sha`.
  - A second arm started while the first is still in install or the base check, or after the first stopped in that stage, cuts from the fresh tip. The two arms then have different bases.
- **Tests section:** "`--arm` on resume **and answer** reaches the right flow." Only `resume` is tested; no test uses `answer --arm`.

## 2. Defects

- **`scripts/flow3/state.py:FlowDir.create` → `tickets.ensure(..., state="launched", source="flow3")`**: medium.
  - Creating an arm still writes the issue into the Tower ticket registry. If the issue has a queued Tower row, rule 6 flips it to `launched` and sets `launched_at`.
  - Tower's snapshot leaves arm dirs out of `flows`. So `orchestrator.tick` (line ~711) finds no flow for the issue and, after `LAUNCH_GRACE_SECS`, calls `tickets.launch_failed` ("no flow appeared"). That gives a false launch failure and retry or backoff on a ticket that only has arms.
- **`scripts/flow3/tickets.py:_iter_flows` / `_flow_status` / `backfill`**: medium.
  - These scan every flow dir, arm dirs included, by issue.
  - For an issue with only arm flows, `_flow_status` returns the arm's status. `backfill` records the issue as `done` once an arm is `arm-complete` (`_backfill_state`). A later Tower add is then refused with "issue N is already done", though nothing merged.
  - `tracked()` also counts arm dirs as the ticket having a flow.
- **Arm identity has two sources**: low.
  - `FlowDir.arm`, used by `find`, Tower and `issue_arg`, comes from the directory name.
  - The engine's ship interception, the worktree and branch naming, and `_refuse_arm` all read the `arm` key in state.
  - `FlowDir.create(arm=...)` never writes `arm` into state itself; it relies on the caller passing `extra`. Today only `cmd_run` creates arms, and it always passes `extra`.
  - Any other caller, or a state with the key missing, would get an `@arm` dir that ships, merges and uses the plain flow's worktree and branch. The A1 test creates exactly such flows (`create(..., arm="a")` with no `extra`).
- **`scripts/flow3/cli.py`, `--arm` on commands other than `run`**: low. The label is not checked against `ARM_RE`, so a typo just gives a "no flow" error. This is harmless.

## 3. New tests that do not test the new behaviour

- **`tests/test_flow3_arms.py:a5_tower_reads_arm_dir`, check "A5 the arm is not a flow row or merge gate"**: the arm flow is freshly created and never at `merge_gate`, so it could never be in `merge_gates` whether or not arms are excluded. The "no merge action" half is vacuous. The other check only asserts the `merge: False` field, which no consumer reads.
- **`a3_arm_completes_and_never_merges`, "A3 merge --merge refuses an arm"**: the arm is already `done`, so the test only shows the refusal happens before the status check. It is not a separate path from the `--send-back` case. This is minor; the refusal is still exercised.
- **`a1_state_identity`**: it makes arm flows with `FlowDir.create(..., arm=...)` and no `extra`, so `flow.get("arm")` is None. It never checks that `create` records the arm in state, which is what the engine and worktree depend on.


## Original plan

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
