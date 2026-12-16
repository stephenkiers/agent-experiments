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


## Impact map (written before the build; check it against the code)

# Impact map: flow3 wave 2a, arm runs

## 1. Files to change

**`scripts/flow3/state.py`**
- `_create_lock(repo, issue)`: add an `arm` parameter. The plain flow must keep the lock file `.create-<issue>.lock`; an arm gets something like `.create-<issue>@<arm>.lock`. Update the module docstring too, which describes the per-issue lock (#678).
- `FlowDir.create(..., extra=None)`: add `arm=None`.
  - Use `cls.find(repo, issue, arm)` for the existing-flow check.
  - Build the path as `f"{issue}-{slug}@{arm}"`.
  - Narrow the killed-skeleton sweep. Today `repo_dir(repo).glob(f"{issue}-*")` would reach other arms' dirs and the plain dir.
  - Put the arm into the `FileExistsError` resume hint.
  - Add `arm` to the base `doc`, or keep relying on `extra["arm"]`. Either way the dir name and the `arm` key must agree.
- `FlowDir.find(repo, issue)`: add `arm=None`. When `arm` is None, skip names containing `@`. When `arm` is set, glob `f"{issue}-*@{arm}"`. `slugify` strips `@`, so a slug never contains one. That makes `@` a safe separator.
- New helper so the worktree stage and the "no flow" errors can list or read sibling arms: `FlowDir.arms(repo, issue)`, which returns the arm `FlowDir`s for one issue.
- `FlowDir.all()` needs no change. It already returns arm dirs, and its callers must expect that (see section 2).

**`scripts/flow3/gitops.py`**
- `worktree_path_for(repo_root, issue, slug)`: add `arm=None`. For an arm, return `<issue>-<slug>-<arm>`.
- `create_worktree(repo_root, path, branch, base_ref)`: no signature change; pass the sha as `base_ref`. It reuses an existing branch and ignores `base_ref` when it does, so a leftover arm branch silently ignores `--base-sha` (see section 4).
- Add a reachability helper, such as `is_ancestor(sha, ref, cwd)` built on `git merge-base --is-ancestor`.

**`scripts/flow3/steps/worktree.py`, `run(ctx)`**
- Read `ctx.flow.get("arm")`.
- Branch: `flow3/%d-%s-%s` for an arm. Worktree path: `worktree_path_for(..., arm)`.
- Base choice, in order:
  1. The stored `--base-sha`, checked as an ancestor of `origin/<base>` after `gitops.fetch`. Raise `FlowStop` when it is not.
  2. For an arm: the sibling arm's `data("worktree")["base_sha"]`.
  3. The fresh tip, as today.
- Pass the chosen sha to `create_worktree`.
- `base_sha = merge-base base_ref HEAD` would then record the sha itself, which is correct. Recording the requested sha explicitly is clearer.
- The "Did" record line and the journal should name the base sha and the arm.

**`scripts/flow3/engine.py`**
- `resume_command(flow)`: append ` --arm <arm>` when the flow has one. It feeds `driver.step` stop records, the `_dirty_refusal` text and `inbox._dead_driver_item`.
- `_run_flow`: just after `driver.step(...)` returns `Action("run_stage", stage="ship")` for a flow with `flow.get("arm")`:
  - replace the result with `FlowState(stage="done", status="done")` and `Action("finish")`
  - record the outcome, e.g. `flow.set("outcome", "arm-complete")` or `set_data("arm", {...})`
  - write an event (`flow.event("finish", stage=..., outcome="arm-complete")`) and a journal line ("Arm complete; worktree and branch kept")
  - leave `driver.step` pure.

  Both routes into ship go through this point: review→ship, and the fix→ship after the last round. `merge_decision update` and `resume --commit` at the merge stages also go there but cannot happen for an arm. The journal map at the end of the loop (`"finish": "Flow finished."`) needs an arm variant.
- Optional: `merge_command_refusal` and `resume_refusal` are untouched.

**`scripts/flow3/cli.py`**
- `_parser()`: add `--arm` (validated against `ARM_RE`) to `resume`, `answer`, `say`, `gate`, `merge`, `overrule`, `wait`, `stop-screen`, `abandon`, `merged-elsewhere`, `why`, and the internal `drive`. Add `--base-sha` to `run`/`start`.
- `_find(args, issue)`:
  - pass `getattr(args, "arm", None)` to `FlowDir.find`
  - the `FlowDir.all()` fallback filters only on `issue`; it must also match `f.get("arm") == arm`
  - every "no flow for issue" error should list the existing arms, using the new `FlowDir.arms`.
- `cmd_run`: validate `--base-sha` as hex, store it in `extra` (e.g. `base_sha_requested`), and pass `arm=arm` to `FlowDir.create`.
- `_detach(flow, args)`: today it builds `["drive", repo, issue] + args`. It must append `--arm <arm>`, or the detached child drives the plain flow. Its printed `wait` hint needs `--arm` too.
- `cmd_drive`: use `FlowDir.find(args.repo, args.issue, args.arm)`. Re-detach (`args.detach`) must forward `--arm`.
- `_run`: the `finish` branch prints "merged and done". It needs an arm-complete message. The `merge_gate` hint should carry `--arm`, though an arm never reaches it.
- `cmd_merge` and `cmd_merged_elsewhere`: refuse when `flow.get("arm")`, with exactly `arm flows never merge; pick the winner and ship its branch by hand`.
  - In `cmd_merge`, check before the `status != "merge_gate"` check.
  - `cmd_merged_elsewhere` calls `FlowDir.find(repo, args.issue)` directly, not `_find`. Change it to find by arm, then refuse.
- `_apply`: the hints (`answer %s`) should include `--arm`.
- `cmd_reply`: `#<issue>:` blocks cannot name an arm, and `_find(args, n)` resolves the plain flow. The single-waiting heuristic over `FlowDir.all(repo)` can pick an arm flow, and then `_find` returns the plain flow. Exclude arm flows from the heuristic, or refuse when the waiting flow is an arm.
- `cmd_abandon`: the "Running `run %d` again reuses them" hint should mention `--arm`.

**`scripts/flow3/inbox.py`**
- `build_row`: already sets `row["arm"]`; keep it.
- `_flow_line` (status): show the label beside the issue, e.g. `repo/name [arm]`. The name already ends in `@arm`.
- `item_for`: `see="%s gate %d"` and the render hints `answer %d`, `merge %d` should add `--arm`. A `done` arm flow produces no item.
- `render`: the per-item hint lines need the same.

**`scripts/tower/needs.py`, `queue`**
- `best` is keyed by `issue`, so a plain flow and an arm, or two arms, of one issue collide, and the first one wins.
- Key by `(issue, arm)` and carry `"arm"` in the entry. Set no `head`, and do not let an arm entry be `merge_gate`.
- Label: `#<issue> [<arm>]`.

**`scripts/tower/orchestrator.py`**
- `_flow_for(issue)` returns the newest row for the issue. An arm created after the plain flow becomes "the flow", and that breaks:
  - merge validation (`#N is not at its merge gate`) for the plain flow
  - `_questions`, which reads the arm's `questions.json`.

  Exclude rows with `arm`.
- `_lookup_states`: `merged = {issue for status == "done"}` must skip arm rows (line ~631).

**`tower-web/src/components/TicketRow.tsx`, `TicketHeader.tsx`, `routes/Board.tsx`**
- Show the `[arm]` label.
- `rowId`, `data-testid`, `fieldId` and the `running` set key on `${repo}-${issue}`. These collide when arm entries reach the UI.
- The merge buttons render only for `entry.kind === "merge_gate"`. An arm never gets there; add a guard on `entry.arm`.

**`docs/v3/USING.md`, "Running experiments" (line ~714)**
- Cover `--arm` on every command, `--base-sha`, sibling-base reuse, `arm-complete`, and the merge refusal text.
- Ship a winner by hand: `git -C <wt> push -u origin <branch>`, then `gh pr create`.

## 2. Callers and consumers elsewhere

**Read `status == "done"` and must not treat `arm-complete` as merged**
- `scripts/flow3/tickets.py`, `requirement_status`: done means `merged`, so a dependent would see its requirement as met.
- `scripts/flow3/tickets.py`, `next_to_launch` (line 793): `done` set and `has_flow`. A dependent ticket would launch off an arm that never merged.
- `scripts/flow3/tickets.py`, `_backfill_state` (line 373) and the rule-2 `flow_status(issue) == "done"` refusal (line 439): an arm-complete flow would mark the ticket done and refuse Tower adds.
- `scripts/tower/orchestrator.py`, `_update_epics` (via `requirement_status`) and `_lookup_states`.
- `scripts/tower/server.py`, `_link_infos`: a done flow wins per issue, so an arm would be shown as the issue's flow. `_with_links` passes flows into `requirement_status`.
- `scripts/tower/disk.py`, `_suggest`: `done` → `"remove"`. That would suggest deleting the arm worktree the plan says to keep.
- `scripts/flow3/ticket_metrics.py` (line ~294): counts a `finish` event as a finished ticket in `ticket-costs`. Either use a distinct kind or tag it with `outcome` and filter.
- `scripts/flow3/watch.py`, `_verdict`: returns `"done"`. That is fine, but `cmd_wait` must find the arm (`--arm`).

**Resolve a flow by issue**
- `scripts/flow3/epic_matcher.py` (lines 280, 324) and `scripts/flow3/epic_rulings.py` (line 324) call `FlowDir.find(repo, issue)`. With the default `arm=None` they stay on the plain flow, so epic answer reuse never reaches arms. That is acceptable, but confirm it is intended.

**Tower and Flow3CLI address flows by issue only**
- `scripts/tower/flow3cli.py`: `resume`, `commit_resume`, `release_resume`, `commit_release_resume`, `drive_answered`, `reply`, `answer_option` and `merge` pass no `--arm`, so a Tower action on an arm row would hit the plain flow. Keeping Tower minimal means filtering arm rows out of `needs.queue` action entries or carrying `arm`. If arm rows stay actionable, `commands.KINDS` and `validate` need an optional `arm` field.

**Read flow dirs and must tolerate `@` names**
- `scripts/tower/reader.py`: `_flow_dirs`, `snapshot`, `flow_detail` and `_flow_path` (check that its name validation accepts `@`), `worktree_path`, `merge_recap`.
- `scripts/tower/lineup.py`, `_flows_by_worktree`: keyed by worktree path, so distinct arm worktrees are fine.
- `scripts/flow3/inbox.py`, `collect`.

**Use the new `--arm` from engine-generated text**
- `record.stop_screen` and `record.write_stop` take `resume_command` from the stop.
- `inbox._dead_driver_item` calls `engine.resume_command`.

## 3. Existing tests that could break

**`tests/test_flow3_experiment_bed.py`, `r1_overlay_wins_and_is_stored`**
- It runs with `--arm a1`, then calls `FlowDir.find(repo, 1)` with no arm. That returns `None` once plain lookups ignore `@` dirs.
- Its later `resume <repo> 1 --config` has no `--arm`, so it now fails with "no flow" instead of "differs".
- `"arm: a1" in out` should still pass.
- Update all three to use `arm="a1"`.

**`tests/test_flow3_create_race.py`, line 136**
- Asserts `.create-{issue}.lock` exists. This breaks if the plain-flow lock name changes; keep the plain name unchanged.

**`tests/test_flow3_engine.py`, lines 107, 148 and 453**
- Compare `resume_command` exactly (`"python3 -m scripts.flow3 resume proj 6"`). This breaks if the plain form gains any suffix.
- Lines 64, 257, 284, 310 and 319 check `finish`/`done` on plain flows. These break if the ship interception tests the arm key loosely, e.g. `"arm" in doc` instead of a truthy value. `experiment_state` stores `arm: None` for overlay-only runs.

**`tests/test_flow3_inbox.py`, lines 202 and 344**
- Exact `resume_command` strings.
- The status line format breaks if `_flow_line` changes the `%-40s` column for plain rows.

**`tests/test_flow3_cli.py`**
- `status_of` uses `FlowDir.find` (line 69).
- Line 278 checks that `--merge finishes the flow` and that `"done" in out`.
- Tests that assert `_detach`/`drive` argv shape.
- Merge-refusal ordering: the arm check must not change error text for plain flows, e.g. `"is %s, not at the merge gate"`.

**`tests/test_flow3_worktree.py`, line 103**
- Asserts the branch starts with `flow3/%d-`. Plain flows are unchanged. A test that stubs `create_worktree` with the old 4-argument call is affected only if its signature changes.

**`tests/test_flow3_gitops.py`, lines 58–59**
- `worktree_path_for(clone, 7, "thing")` must stay `7-thing`.

**`tests/test_flow3_state.py`, line 44**
- `find` and `find(..., 8) is None`. Fine if the default stays `arm=None`.

**`tests/test_flow3_merged_elsewhere.py`, `tests/test_flow3_merged_elsewhere_review.py`, `tests/test_flow3_driver_merged_elsewhere.py`**
- Expected output for the "no flow" and plain paths. These break if the arm-list suffix is appended to the quiet or "nothing to do" line.

**Tower suites**
- `tests/test_tower_needs.py`: breaks if the entry shape or dedupe key changes; entries gain `arm`.
- `tests/test_tower_orchestrator.py`: `_flow_for` and merge validation.
- `tests/test_tower_reader*.py`, `tests/test_tower_server_merge_head.py`, `tests/test_tower_server_extra.py`: row keys.
- `tower-web` `TicketRow.test.tsx` and `Board.test.tsx`: `data-testid` and row keys.

## 4. The three steps most likely to go wrong

**1. The `FlowDir.create` skeleton sweep under a per-`(issue, arm)` lock (step 1)**
- After the change, two different arms hold different locks. The current sweep (`repo_dir(repo).glob(f"{issue}-*")`, then `_clear_killed_skeleton`) would see another arm's in-progress dir as a killed skeleton and delete it: that dir has its SUBDIRS but no `state.json` yet. The plain flow's create would do the same to arms.
- Restrict the sweep to dirs with the same arm suffix:
  - plain: names without `@`
  - arm: names ending in `@<arm>`
- Also make the duplicate check use `find(repo, issue, arm)`, not the plain `find`.
- Keep the plain lock filename exactly `.create-<issue>.lock`.

**2. Losing the arm at a process boundary (step 2)**
- Adding `--arm` to the argparse subcommands is not enough. `cli._detach` builds `["drive", repo, issue]`, and `cmd_drive` looks the flow up with `FlowDir.find(args.repo, args.issue)`.
- A detached `run --arm x`, `answer --arm x` (which detaches by default) or `resume --arm x --detach` would silently drive the plain flow, or fail with "no flow" when none exists.
- The same applies to:
  - `engine.resume_command`, printed in every stop and dead-driver item
  - the `cmd_drive --detach` re-launch
  - the `FlowDir.all()` fallback in `_find`, which matches on issue only.
- Thread the arm through all of these, and add a test that runs `answer --arm` detached and checks which flow dir received the `answered` event.

**3. Arm-complete as a fake "done" (step 5)**
- Writing `status="done"` makes every done-reader treat the arm as merged:
  - `tickets.requirement_status`, `next_to_launch` and `_backfill_state`
  - `orchestrator._lookup_states`
  - `server._link_infos`
  - `disk._suggest` (suggests removing the kept worktree)
  - `ticket_metrics` `finish` counting
  - `cli._run` printing "merged and done".
- Do the interception in `engine._run_flow` on the `run_stage` / `ship` action returned by `driver.step`. That catches both the review→ship and the fix→ship-after-last-round routes. Do not hook only `review`'s `stage_done`.
- Record `outcome: arm-complete` where those consumers can see it, and make them skip arm rows.
- Gate on a truthy `flow.get("arm")`, not on key presence: overlay-only runs store `arm: None`, and older flows lack the key.
- Separately, in the worktree stage, refuse or stop when the arm branch already exists and `--base-sha` (or the sibling's base) differs from its merge-base. `gitops.create_worktree` reuses an existing branch and ignores `base_ref`, so "same base" would otherwise fail silently.
