# flow3 experiment bed, wave 2d: `tests_after` stage module

Epic ticket E10 (`~/.claude/plans/flow3-pluggable-stages.md`). Builds on wave 1 (on this branch): the stage name
`tests_after` exists between `implement` and `review`, is in `stages.DEFAULT_SKIP`, and its module path
`scripts.flow3.steps.tests_after` is already in `stages.MODULE_ALLOWLIST`. A flow enables it with
`skip: [spec_tests]` (tests after instead of tests first) or `skip: []` (both). Options go in
`scripts/flow3/stage_options.py` (`STAGE_OPTION_SPECS`, `option(cfg, stage, name)`).

What it is: after the code is written, a separate session writes regression tests for the behaviour the plan
settled, the way a developer adds tests after a change. It may only ADD tests: the owner's main problem with
generated tests is agents rewriting too many existing ones. And each new test must prove it tests the change by
failing on the code before the change.

## Context

- Contract for a stage module: `run(ctx) -> StageResult("done" | "needs_human")` or raise `FlowStop`;
  re-entrant via `ctx.flow.set_data`/data reads; questions only via `questions.resolve` with `schemas.QUESTION`;
  model calls via `heal.call` / `heal.write_call` with a `CallSpec`; records via `record.write_step_record` and
  `record.journal`. `docs/v3/INTERFACES.md` describes it.
- Closest existing module: `scripts/flow3/steps/spec_tests.py` (348 lines) — test-file targeting (`_target`,
  `_test_files`), protected rows, how it runs named tests (`_how_run`), `_finish`, re-entry. Copy its shape, not
  its red-first logic.
- `scripts/flow3/heal.py` `write_call` — a write call with an allowed-paths list and revert of disallowed edits.
- `scripts/flow3/checks.py` — running the configured test template (`check.tests` with `{files}`/`{names}`) and
  the fast check.
- `scripts/flow3/gitops.py` — worktree helpers, commits by the driver.
- `scripts/flow3/scratch.py` — scratch dirs.
- `prompts/flow3/test_author.md` — the spec-first author prompt, for tone.

## Implementation steps

1. **Module** `scripts/flow3/steps/tests_after.py` with `run(ctx)`.
2. **Inputs**: the plan (acceptance criteria, settled decisions, names), the diff from the flow's base sha to
   HEAD, the list of existing test files touching the changed modules.
3. **Write call**: role `test_author_after` (add to `config.MODELS`, default `sonnet`; schema in
   `schemas.BY_ROLE`: `{summary, files: [path], behaviours: [{behaviour, test}]}`); new prompt
   `prompts/flow3/test_author_after.md`: write regression tests for the settled behaviour; prefer behaviour over
   implementation detail; at most `max_files` new files; never edit or delete existing test files; one test per
   behaviour; no tests of things the plan did not settle.
   Allowed paths: new files only, under the repo's test locations (derive like spec_tests does). After the call,
   any change to an existing tracked file is reverted and journaled as `edit to existing file reverted: <path>`.
4. **Run the new tests** on HEAD with the configured test template. If any fail: up to 2 repair calls resuming
   the same session, limited to the new files. Still failing: a card through `questions.resolve`: "New test
   <name> fails on the new code. Either the test is wrong or the code is." Options: `drop` (recommended: drop the
   failing tests and continue), `keep` (commit them failing so review and fix see them; journal it),
   `stop` (needs_human). Re-entrant on the answer.
5. **Red on base** (option `require_red_on_base: bool`, default true): create a detached scratch worktree at the
   flow's base sha, copy the new test files in, run them there. A test that PASSES on base does not test the
   change: one repair call asking to make it exercise the new behaviour, re-check both sides; still passing on
   base: drop it and journal `hollow test dropped: <name>`. Remove the scratch worktree in a `finally`.
   If the base cannot run the tests at all (import error, collection error), that counts as red.
6. **Commit** the kept files with the driver's commit helper, message `test: regression tests after implement`.
7. **Record**: files written, behaviours covered, tests dropped as hollow, tests dropped as failing, edits
   reverted, cost. Also store `ctx.flow.set_data("tests_after", {...})` with the same counts (the A/B report reads
   it later).
8. **Options** (register under `tests_after`): `require_red_on_base: bool = true`, `max_files: int = 5`.
9. **Docs**: `docs/v3/USING.md` "Running experiments": what the stage does, how to turn it on, options.

## Tests

Fake-provider tests in a new suite `tests/test_flow3_tests_after.py` (import `_test_harness` first, like every
suite): happy path commits new tests; edit to an existing test reverted; failing test → card → drop / keep;
hollow test (passes on base) dropped after one repair; base that cannot import counts as red; re-entry after
the card resumes without a second write call; driver order with `skip: [spec_tests]` runs implement →
tests_after → review.

## Verification

Run the check command in your instructions (minimum check) until green. Not the full suite.

## Done when

With `skip: [spec_tests]`, a flow writes tests after implement, keeps only tests that pass on the new code and
fail on the old, and never edits an existing test.

## Open questions

None


## Impact map (written before the build; check it against the code)

# Impact map: flow3 wave 2d, `tests_after` stage module

## 1. Files to change

**New: `scripts/flow3/steps/tests_after.py`**
- Add `STAGE = "tests_after"` and `run(ctx) -> StageResult`, modelled on `scripts/flow3/steps/spec_tests.py`:
  - Copy its early return on `"skipped"`.
  - Copy how `_save`/`_finish` use `ctx.flow.set_data(STAGE, state)`.
  - Copy how `_in_base` gets the base sha (`north_star.merge_base(ctx)`, else `ctx.flow.data("worktree")["base_sha"]`).
  - Copy how `_how_run` resolves commands (`repoconfig.tests_command_for` + `fill_tests_command`).
- Read options with `stage_options.flow_option(ctx.flow, ctx.cfg, "tests_after", "require_red_on_base")` and `"max_files"`. Use `flow_option`, not `option`; review.py:1615 does the same.
- Persist these in `set_data("tests_after", …)` before the first model call: `start_head` (`gitops.head_sha`), phase, session id, written files, the failing and hollow lists, and the repair count per test.
- The write call is `heal.write_call(ctx, work.worker_spec(ctx, "test_author_after", prompt, label), allowed, protected, "test: regression tests after implement")`. `protected` must include:
  - `repoconfig.always_protected(ctx.cfg)`
  - `ctx.cfg.protected_paths`
  - `ctx.flow.data("spec_tests").get("files", [])`, the flow's `"protected"` list (`work.protected_paths(ctx, "test_author_after")` gives all of these).
- After the call, diff `start_head..HEAD` with `--name-status`:
  - Paths that existed at `start_head` (M/D/R): restore with `git checkout <start_head> -- <path>`, commit, and journal `edit to existing file reverted: <path>` via `record.journal`.
  - New paths (A): keep, and cap them at `max_files` in the driver.
- Run on HEAD one file at a time, through `checks.run(..., agents_dir=...)` with the command from `fill_tests_command(template, ctx.worktree, [file])`.
  - On failure: up to 2 repair calls via `work.resume_worker(...)` in the same session.
  - Then park a drop/keep/stop card via `questions.resolve(ctx, STAGE, [card])` and return `StageResult("needs_human")`.
- Red-on-base check, only when `require_red_on_base` is true:
  - Open `scratch.scratch_dir("flow3-tests-after-", repo_root, sweep_first=False)` and run `gitops.git(["worktree","add","--detach",str(wt),base_sha], repo_root)` inside it.
  - Copy in the new test files and run each one with `fill_tests_command(template, wt, [file])`.
  - Exit 0 means hollow: one repair call, then drop it and journal `hollow test dropped: <name>`.
  - Any non-zero exit, including an import or collection error, counts as red.
  - Run `git worktree remove --force` in a `finally` (the `scratch_dir` exit also prunes).
- Finish with `record.write_step_record(ctx.flow, STAGE, rows)` and `ctx.flow.set_data("tests_after", {files, behaviours, dropped, reverted, red_on_base, start_head, phase:"done"})`.

**New: `prompts/flow3/test_author_after.md`**
- Placeholders must match the `prompts.render("test_author_after", …)` call exactly: plan, diff (`gitops.diff(wt, base_sha, "HEAD")`), the list of existing tests, and `max_files`. A missing placeholder raises.
- State the rule "new files only; never edit an existing file".
- The output must match the schema exactly (`additionalProperties: False`).

**New: `tests/test_flow3_tests_after.py`**
- Must `import _test_harness` first.
- Use the fake provider (`FLOW3_CLAUDE_BIN`, `FLOW3_FAKE_SCRIPT`, `FLOW3_FAKE_LOG` from `tests/flow3_fake_claude.py`) in the `Box` / `with_tests` / `expect_stop` style of `tests/test_flow3_spec_tests.py`.

**`scripts/flow3/config.py`**
- Add `MODELS["test_author_after"] = "sonnet"`.
- Add `LIMITS["test_author_after"]`. Without it, `DEFAULT_LIMITS` (20 turns, 600 s) applies, against `test_author`'s (40, 1200). Pick deliberately.

**`scripts/flow3/schemas.py`**
- Add `TEST_AUTHOR_AFTER = {type: object, required: [summary, files, behaviours], properties: {summary: str, files: [str], behaviours: [{behaviour: str, test: str}]}, additionalProperties: False}`.
- Register it in `BY_ROLE` (around line 590): `"test_author_after": TEST_AUTHOR_AFTER`.

**`scripts/flow3/stage_options.py`**
- Add to `STAGE_OPTION_SPECS["tests_after"]`:
  - `require_red_on_base: OptionSpec(bool, True, …)`
  - `max_files: OptionSpec(int, 5, …, range)`, with a lower bound of at least 1.

**`scripts/flow3/stages.py`**
- Line 26: drop the comment "Added by a later ticket; until then … not available". The map entry, `OPTIONAL_STAGES` and `DEFAULT_SKIP=("tests_after",)` stay as they are.

**`docs/v3/USING.md`, "Running experiments" (around line 722)**
- Describe the stage, both options, the journal lines, the card, the red-on-base rule and the commit message.

**`docs/v3/INTERFACES.md:444-453`**
- Remove "comes with a later ticket; until then a flow that runs it stops with 'not available'".
- Also check `docs/v3/PLAN.md:381` and `:713` for the same claim.

## 2. Callers and consumers

**Stage loading and the driver**
- `scripts/flow3/stages.py` `resolve` / `_load`: today the ImportError turns into FlowStop("runner", "not available"). Once the module exists it loads, so check that the module imports cleanly.
- `scripts/flow3/driver.py` `next_stage` / `_LINE`: no change. It already places `tests_after` between `implement` and `review` and skips it while the stage is in the flow's skip list.
- `scripts/flow3/engine.py` `flow_skip`: no change. The stage only runs when a flow's pinned skip list leaves it out (`run --config` overlay, `skip: []`).

**Config and doctor**
- `scripts/flow3/repoconfig.py`:
  - The `models:` key validation (around line 446) checks against `config.MODELS`, so a repo that sets `models.test_author_after` fails until the key exists.
  - `stage_import_errors` (719) now imports the module whenever a repo stops skipping it.
  - `experiment_lines` (733) and `stage_options.non_default` show non-default `tests_after` options.
  - The init template (around line 1001) mentions experiments. Update the wording only if it says the stage is unavailable.
- `scripts/flow3/stage_options.py` `resolve`: its error text lists the registered stages, so `tests_after` appears there.

**Worker plumbing**
- `scripts/flow3/steps/work.py`:
  - `worker_spec` → `schemas.BY_ROLE[role]` and `config.model_for(role)`. Both raise KeyError without the new keys.
  - `resume_worker` → `allowed_with_released` and `protected_paths(ctx, role)`.
  - `require_spec_commands` / `uncovered_spec_files` raise FlowStop("config") if a by-pattern `check.tests` has no command for a new file. Call this before writing or running.
- `scripts/flow3/heal.py`:
  - `write_call` → `require_clean`, `path_violations`, `commit`.
  - `commit` → `gitops.commit_all(paths=None)` commits everything in the worktree.
- `scripts/flow3/questions.py`:
  - `resolve`, `_decide_alone`: the `must_ask` short-circuit is at line 1566.
  - `take_answers` raises RuntimeError if cards are still open at re-entry.
  - `answers_for_prompt`.
- `scripts/flow3/checks.py` `run` and `check_shape.lane_for`: single-file runs go to the short lane, which is shared with spec-test runs.

**Downstream readers**
- `scripts/flow3/steps/review.py`: reviews a diff that now includes the `test: regression tests after implement` commit.
- `scripts/flow3/mergegate.py`:
  - `_tests_added` (`test_guard.run_guard`, inform-only) counts the new tests against the per-ticket caps.
  - `_last_check` keys on `data("spec_tests").files` only, so nothing changes there.
  - Nothing reads `data("tests_after")` yet. The later A/B report will, so keep the stored keys stable and documented.
- `scripts/check-minimum.py` selector: maps `steps/tests_after.py` → `tests/test_flow3_tests_after*.py`. config.py, schemas.py and stage_options.py own no suite, so they pull in up to `REFERENCE_LIMIT` suites that reference them.

## 3. Existing tests that could break

**`tests/test_flow3_experiment_bed.py`**
- C1 (`cfg.stage_options == stage_options.defaults()`): still passes as long as the defaults come from the new specs. It breaks if the defaults are hard-coded in two places.
- C4 (unknown stage `ship` refused): fine, unless the change registers more stages than `tests_after`.
- R1 (overlay stores `stage_options`): any fixture that asserts the exact stored dict now also gets `tests_after: {require_red_on_base: True, max_files: 5}`. Check the literal comparisons.
- D1/D2 (`next_stage` table) and line 307 (`doc.get("skip") == ["tests_after"]`): unaffected, as long as `DEFAULT_SKIP` is unchanged.
- Any case that expects the "not available" FlowStop when `tests_after` is unskipped will now load the real module. Grep found none, but recheck before merging.

**`tests/test_flow3_spec_tests.py`**
- Validates `BY_ROLE["test_author"]` (line 487). Unaffected unless `TEST_AUTHOR` is edited instead of a new schema being added.

**`tests/test_flow3_codepin.py`**
- Swaps `PROMPT_DIR` and preloads prompts. A new prompt file missing from a pinned or preloaded set, or a placeholder mismatch, fails here.

**`tests/test_flow3_integration.py`**
- Counts step records. It only changes if a fixture runs with `skip: []`; otherwise `tests_after` is skipped and writes no record.

**Repoconfig and doctor suites**
- The `models:` validation and `experiment_lines` output change if a fixture compares the full experiment-line text with non-default options.

**Suites that read single `MODELS`/`BY_ROLE` keys**
- `test_flow3_plan_rebuttal`, `test_flow3_plan_split_step`, `test_flow3_review_merge`, `test_flow3_plan`. Adding keys doesn't break them, and no suite asserts the exact key set.

## 4. The three steps most likely to be got wrong

**1. Reverting edits to existing tests (`heal.write_call`)**
- The mistake is trusting `allowed`/`protected` to block edits to existing test files. `heal.commit` → `gitops.commit_all(paths=None)` commits every change. If `allowed` is a test directory or glob, an edit to an existing file in that directory is not a violation and gets committed.
- `gitops.revert_paths` restores to HEAD, which is the post-commit state, so it is the wrong tool here.
- Do this instead:
  - Diff `start_head..HEAD` with `--name-status`.
  - For each M/D/R path present at `start_head` (`heal.in_head(wt, p, rev=start_head)`), run `git checkout <start_head> -- <p>`. A pure add of a new file is fine.
  - Commit the restore and journal `edit to existing file reverted: <p>` once per path.
- Don't put the existing tests in `protected` instead. A second violation there raises FlowStop("protected") rather than journaling and continuing.
- Do put the spec_tests files (the flow's `"protected"` list) in `protected`, because `skip: []` runs both stages.

**2. The red-on-base run in the scratch worktree**
- Three mistakes to avoid:
  - Calling `repoconfig.fill_tests_command(template, ctx.worktree, files)` for the base run. It expands `{files}` to absolute paths under its worktree argument, so the "base" run actually tests HEAD. Pass the scratch `wt`.
  - Running all new files in one command. A single `check.tests` template, or the `check_fast` fallback when `has_tests(cfg)` is false, can't judge per test. Run one file per `checks.run`. If no per-file command exists, record `red_on_base: "unjudged"` rather than calling everything red or hollow.
  - Treating only assertion failures as red. Any non-zero exit (import or collection error, missing module on base) is red; only exit 0 is hollow. Also treat `CheckRun.timed_out` as red/unjudged, never hollow.
- Wrap the scratch worktree in `scratch.scratch_dir(..., sweep_first=False)` with a `finally` that removes the worktree registration. Pass `agents_dir=scratch.agents_dir(tmp)`.
- The hollow-test repair call happens back in the ticket worktree, so the base files you copied must never be written there.

**3. Re-entry on the drop/keep/stop card**
- The mistake is re-running the write call when the driver re-enters the stage after the human answers. That makes a second commit and new files.
- Before parking, persist `phase: "waiting"`, `start_head`, files, failing tests, session id and repair counts via `set_data`.
- On re-entry:
  - Branch on `phase == "waiting"`.
  - Read the answer with `questions.take_answers(ctx, "tests_after")`, by option id (`drop` / `keep` / `stop`).
  - Map `stop` to `FlowStop("human", …)`. `cls` must be in `types.STOP_CLASSES`.
  - Map `drop` to removing the file in a new commit and journaling it.
- Build the card the way `steps/common.py:114` and `review.py:551` do: `must_ask: True`, `kind: "risk"`, `reversible`, `recommended`, and at least two options each with `id`/`label`/`consequence`.
- Without `must_ask`, `_decide_alone` can auto-answer the card through principles, the resolver or the epic matcher.
- The planned schema has no `status`, so `work.needs_answers` and `write_call`'s partial/blocked handling never fire. Don't rely on them for the max-turns case; check `CheckRun` and file existence yourself.
