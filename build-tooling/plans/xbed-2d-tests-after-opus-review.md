# Fix pass

This branch already implements the plan below. An independent review of the branch found the problems listed under "Review findings". Fix those problems only. Do not redo or restructure work that is already done. If a finding is wrong, leave the code and say why in your report.

## Review findings

## 1. Plan steps missing or only partly done

- **Step 3:** "any change to an existing tracked file is reverted and journaled as `edit to existing file reverted: <path>`". This holds only for files inside the allowed test directories (`_revert_existing`). An edit outside them, such as `src/a.py`, is caught by `heal.write_call`'s out-of-bounds check instead. That path reverts the file but never writes the required journal line, spends a second "rule restated" launch, and stops the flow with `protected` if it happens again (see Defect 1).
- **Step 3:** "Allowed paths: new files only". `_allowed_dirs` passes whole directories such as `tests/`, so `write_call` lets the author edit and commit existing test files. They are only put back afterwards, in a separate commit. The plan's "new files only" is enforced after the fact, not as an allowed-paths limit.
- **Step 2:** "the diff from the flow's base sha to HEAD". The prompt gets only the changed file names and a `git diff {{base}} HEAD` hint, not the diff itself. Also, `_base_sha` prefers `north_star.merge_base` (the live merge base) over the flow's recorded `base_sha`.
- **Tests:** "driver order with `skip: [spec_tests]` runs implement → tests_after → review". The new suite has no such test. Only the wave‑1 `tests/test_flow3_experiment_bed.py` covers stage order.

## 2. Defects

1. **`tests_after.py` `_write` / `_repair` (with `heal.write_call`): medium.** An author edit to a non-test file outside the allowed directories is reverted by `write_call` and retried with a second model launch. A repeat in that retry raises `FlowStop("protected")` instead of reverting, journalling and continuing. The `reverted` record and the journal miss these edits.
2. **`tests_after.py` `_run_base`: medium.** The scratch `git worktree add --detach` at base has no installed dependencies (`node_modules`, build outputs). In such repos every new test fails on base, counts as "red", and is never dropped as hollow. So `require_red_on_base` silently passes everything. A setup failure cannot be told apart from a real red, because `red[f] = not run.ok`.
3. **`tests_after.py` `_finish`: low.** `dropped_extra` (files over `max_files`) is saved in state, but `_finish` overwrites the flow data without it and leaves it out of the step record. Drops over the cap appear only in the journal, though step 7 asks for every drop to be recorded.
4. **`tests_after.py` `_run_base`: low.** `record.check_output_path(ctx.flow, "tests-base", base)` gives the same path for every file, so each file's base-run output overwrites the one before. Only the last file's evidence is kept.
5. **`tests_after.py` `_verify_head`, waiting re-entry: low.** If the stage is re-entered while the card is still open, `questions.take_answers` raises a `RuntimeError` instead of returning `needs_human` again. This is the same pattern spec_tests uses, but nothing here guards it.
6. **`tests_after.py` `_write`, crash re-entry: low.** State is saved with `phase="write"` before `write_call`. A crash after the call has committed but before the next save leads to a second write call on re-entry, and that call's files add to the first call's. This breaks the module docstring's promise that a recorded call is never repeated.

## 3. New tests that do not test the new behaviour

- **"the prompt carries the acceptance text and the base":** it checks only the acceptance text, not the base sha.
- **"an edit to an existing test file is put back and journalled":** it checks the `reverted` list but never the journal line `edit to existing file reverted: …`.
- **"a test that fails or cannot import on the base is red":** it calls the private `_run_base` directly. It never runs the stage, so it does not show that an import-failing new test is kept through `run()`.


## Original plan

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
