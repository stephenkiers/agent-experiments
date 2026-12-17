# flow3 experiment bed, wave 2e: `implement_single` stage module

Epic ticket E11 (`~/.claude/plans/flow3-pluggable-stages.md`). Builds on wave 1 (on this branch): module path
`scripts.flow3.steps.implement_single` is already allowed for the `implement` stage in
`stages.MODULE_ALLOWLIST`; a flow selects it with `stages: {implement: scripts.flow3.steps.implement_single}`.
Options go in `scripts/flow3/stage_options.py`.

What it is: one implementer session builds the whole plan, instead of one Haiku session per unit. Optional
second pass on a stronger model reads the plan and the diff and fixes mismatches before review. The experiment
question is whether one Haiku from a full plan (plus an optional Sonnet correction) matches the per-unit
pipeline and the single Opus builder.

## Context

- `scripts/flow3/steps/implement.py` (1257 lines) — `ordered_units`, `_unit_prompt` (83), protected paths
  (`is_protected`), `_Stage` and `_body`/`run` (1222-1257), blocked cards, the fixer loop after the fast check,
  driver commits, heal escalation for unit shortfalls (`heal.py` ~731-823).
- `scripts/flow3/steps/work.py` — shared work-stage machinery used by implement and fix.
- `prompts/flow3/implementer.md` — the unit prompt.
- `scripts/flow3/config.py` — `MODELS` (`implementer: haiku`).
- Stage contract: `docs/v3/INTERFACES.md`.

## Implementation steps

1. **Reuse, don't copy.** Build `steps/implement_single.py` on implement.py's machinery: construct ONE synthetic
   unit from the plan — id `all`, steps = every unit's steps in `ordered_units` order with unit headings,
   files = the union, acceptance = all acceptance criteria — and run it through the same unit path so protected
   paths, allowed files, shortfall heals, the fast check, the fixer and driver commits all behave as today. If
   implement.py's functions need a small refactor to accept a synthetic unit or a model override, do that
   refactor in implement.py/work.py without changing their behaviour.
2. **Model.** Option `implement_single.model` (default `haiku`; alias or full model ID). Role name
   `implementer_single` in `config.MODELS` (default `haiku`) so `models:` can also set it; the option wins.
3. **Correction pass.** Option `implement_single.correct_with` (`none` default, or a model alias/ID). When set,
   after the build commit and before the fast check: one session, role `corrector` (add to `config.MODELS`,
   default `sonnet`), new prompt `prompts/flow3/corrector.md`: read the plan and the full diff; fix anything the
   plan asked for that is missing or wrong; do not refactor, do not touch tests unless the plan named them; list
   what was changed and why. Same allowed files as the build. Commit separately (`fix: correction pass`). It does
   not see review output.
4. **Record**: model(s) used, whether the correction ran and what it changed (files and its list), turns and
   cost per pass; `ctx.flow.set_data("implement_single", {...})` with the same fields.
5. **Docs**: `docs/v3/USING.md` "Running experiments": how to select the module, options, an overlay example
   (`stages: {implement: scripts.flow3.steps.implement_single}`, `stage_options: {implement_single: {model: haiku,
   correct_with: sonnet}}`).

## Tests

New suite `tests/test_flow3_implement_single.py` (import `_test_harness` first): fake provider builds all units
in one call; protected-path edit refused like implement; correction pass on and off; model option reaches the
argv; existing implement suites stay green (no behaviour change for the default module).

## Verification

Run the check command in your instructions (minimum check) until green. Not the full suite.

## Done when

Selecting `implement_single` builds the whole plan in one session with the same guards as `implement`, with an
optional correction pass.

## Open questions

None


## Impact map (written before the build; check it against the code)

# Impact map: `implement_single` (wave 2e)

## 1. Files to change

**`scripts/flow3/steps/implement_single.py` (new)**
- Must expose `run(ctx) -> StageResult`. `stages._load` and `repoconfig.stage_import_errors` look for that name.
- Builds on `implement._Stage`, either as a subclass or by injecting a role and model. It must not copy the module.
- Builds the synthetic unit `{"id": "all", "title", "files", "steps", "acceptance"}` after `_Stage.__init__` has run. By then `__init__` has removed protected files from `self.plan["units"]` in place, marked units satisfied by spec tests as `done_units`, and filled `self.hand_units`.
- Overrides `units()` so it runs `self.one_unit(synthetic, final=True)` once, with uid `all`.
- Puts the correction pass between the build and `_check_after`.
- Extends `finish()` to write the model and correction sections and to call `ctx.flow.set_data("implement_single", {...})`.
- Keeps `STAGE = "implement"` for `ctx.flow.data`, `questions.resolve` / `take_answers` / `peek_answers` and `record.write_step_record`.

**`scripts/flow3/steps/implement.py`**, a refactor with no behaviour change:
- `_unit_prompt` (line 83): hard-codes `work.protected_paths(ctx, role="implementer")`. Take the role as a parameter.
- `_Stage.one_unit` (517–571): hard-codes `"implementer"` in 4 places: `work.resume_worker` at 529–530 and 562–563, `worker_repair` at 556, and `work.run_unit_checked` at 545. It also has no model argument. Add a stage-level `role` and `model` (a class attribute or `__init__` keyword), defaulting to `"implementer"` and `None`.
- `_Stage.edits` (309–324): also uses `"implementer"`. Decide whether the test-edits call uses the single role or stays `implementer`, and do the same thing in both modules.
- `_Stage.units` (430–450): the override point. It might need a small hook such as `_unit_order()` or `_build_units()` so the subclass doesn't duplicate the `_hand_stop` and `_measure_last` logic.
- `_Stage.finish` (998–1025): needs a hook for extra sections before `record.write_step_record`. The record is written once per call, but `_append` appends if the file exists.
- `_body` / `run` (1222–1257): `run` builds `_Stage(ctx)` directly. Pass a stage factory or class (for example `run(ctx, stage_cls=_Stage)`, or a `_run_with(stage)` helper) so `implement_single.run` reuses the blocked-card and release `try/finally` unchanged. `_blocked_card` and `_settle_blocked_card` take a `stage: "_Stage"`, so a subclass instance is fine there.

**`scripts/flow3/steps/work.py`**
- `run_unit_checked` (542): add `model: Optional[str] = None` and pass it to `worker_spec`. The label stays `"unit-%s" % unit["id"]`, which gives `unit-all`.
- `resume_worker` (598): add `model` and pass it to `worker_spec`. Without it, a resume after questions falls back to `config.model_for(role, cfg.models)` and drops the option model.
- `worker_spec` already takes `model`. No change.

**`scripts/flow3/config.py`**
- Add `MODELS["implementer_single"] = "haiku"` and `MODELS["corrector"] = "sonnet"`.
- Add `LIMITS` entries for both. Without them `limits_for` falls back to `DEFAULT_LIMITS = (20, 600)`: 20 turns and 10 minutes is far too little to build a whole plan. Use at least the implementer's `(60, 1800)`, and probably more for the single build.

**`scripts/flow3/schemas.py`**
- Add `BY_ROLE["implementer_single"]`, which can be `IMPLEMENTER` (the `WORK` schema).
- Add `BY_ROLE["corrector"]`, either `WORK` or a new `CORRECTOR` schema with a `changes` list.
- Without these, `work.worker_spec` raises `KeyError` at `schemas.BY_ROLE[role]`.

**`scripts/flow3/stage_options.py`**
- Register `STAGE_OPTION_SPECS["implement_single"] = {"model": OptionSpec(str, ...), "correct_with": OptionSpec(str, "none", ...)}`.
- The `model` default needs care. See the second item in section 4.

**`prompts/flow3/corrector.md` (new)**
- Placeholders for the plan text, the diff, allowed files, protected paths and directions.
- Every `{{x}}` must be passed to `prompts.render`, which raises `KeyError` when a value is missing.

**`prompts/flow3/implementer.md`**
- Unchanged, or one wording note. It says "The unit: {{unit_id}}". The synthetic headings arrive inside `{{steps}}` as numbered lines.

**`docs/v3/USING.md`**
- The "Running experiments" section (around lines 713–760): the `stage_options:` bullet (line 724) lists only `review.*`. Add `implement_single.model` and `implement_single.correct_with`, plus the overlay example.

**`docs/v3/INTERFACES.md`**
- Line 444 ("Stages" list): mention the allow-listed alternative.
- Line 512 (data table): add the `data.implement_single` row.
- Line 530 (`work.py` helper signatures): add the new `model` parameters.

## 2. Callers and consumers elsewhere

- **`scripts/flow3/stages.py` `resolve` and `_load`**: these import the new module. The allow-list entry already exists at line 41. No change.
- **`scripts/flow3/repoconfig.py`**
  - `stage_import_errors` (line 719) and `experiment_lines` (line 733): doctor will now load the module and print `note stage_options: implement_single.model=…` for non-default values.
  - The `models:` parser (lines 443–450) accepts only roles in `config.MODELS` and aliases in `_MODELS = (haiku, sonnet, opus, fable)`. Adding the roles makes `models: {implementer_single: …, corrector: …}` valid. Full model IDs are possible only through the stage option.
- **`scripts/flow3/cli.py`** (around 1003): stores `cfg.stage_options` with defaults filled into every new flow's `state.json`. Every flow will now carry an `implement_single` block. `stage_options.flow_option` reads that stored value, so the stage must use `flow_option(ctx.flow, ctx.cfg, "implement_single", ...)`, as `review.py:1615` does, not `option()`.
- **`scripts/flow3/record.py` `_record_header`**: already prints `module: scripts.flow3.steps.implement_single` from the stored `stage_modules["implement"]`. This works only if the step record is written under stage `"implement"`.
- **`scripts/flow3/runner.py`**
  - `run` (line 473): resolves `spec.model or config.model_for(spec.role, cfg.models)`.
  - `build_argv` (line 382): passes `--model <model>` verbatim. This is what the "model option reaches the argv" test checks.
  - Line 570: writes a `call` event with `role`, `label`, `model`, `num_turns` and `cost_usd`. This is the reliable source for per-pass turns and cost. Sum the events by role (`implementer_single`, `corrector`) because `heal.write_call` returns only the last launch's `CallResult`, while continuations and escalations each launch separately.
  - Lines 419–420: set `FLOW3_ROLE` and `FLOW3_LABEL`, which `tests/flow3_fake_claude.py` `take_entry` matches on.
- **`scripts/flow3/heal.py`**
  - `write_call` (724–823): handles shortfall, continuation and escalation by `spec.writes`, not by role, so it works for both new roles.
  - Escalation uses `config.stronger(result.model)`. An unknown or full model ID escalates to `"sonnet"`, so a full Opus ID would be downgraded on a shortfall.
  - `blocked_stop(ctx, spec.role, ...)` records the role, which `_blocked_card` and `set_released(role=...)` then use.
- **`scripts/flow3/steps/work.py`**
  - `protected_paths(role)` and `allowed_with_released(role)`: a `resume --release` granted to role X is honoured only for role X. A release recorded for `implementer_single` will not reach the `corrector`, and the reverse holds too.
  - `work.protected_paths` (line 59) reads `data("implement").test_edits[].kept`, so the single stage must keep writing `data["implement"]` in the same shape.
- **`scripts/flow3/mergegate.py`** (206, 215): reads `data("implement").test_edits` and `.widened`. These must stay under key `implement`.
- **`scripts/flow3/ticket_metrics.py`** (273, 368): aggregates `call` events by role. The new roles appear as new rows. Check that nothing there assumes a fixed role set.
- **`tests/flow3_fake_claude.py`**: entries match on `role` and `label`. The new suite's scripted entries must use `role: implementer_single`, `label: unit-all`, and `role: corrector` with the corrector's label.

## 3. Existing tests that could break

- **`tests/test_flow3_implement.py`** (1439 lines): calls `implement.run` and `implement._Stage` directly (for example at 696–757 and 988), and scripts fake entries with `role="implementer"` and labels `unit-u1`, `fix-r1`, `fix-judged-u1-r1`, `fix-test-u1`. It breaks if:
  - the refactor changes the default role or the labels;
  - `_Stage.__init__` gains a required parameter;
  - `run(ctx)`'s signature stops working with one argument;
  - `resume_worker` or `run_unit_checked` reorder positional parameters. `one_unit` and the tests pass several positionally, so add `model` as a keyword-only or trailing parameter.
- **`tests/test_flow3_implement_progress.py`, `test_flow3_shape_propagation.py` (179, `implement.run`), `test_flow3_clean_tree.py`, `test_flow3_resume_commit_any_status.py`, `test_flow3_770_followups.py`, `test_flow3_review_fixes.py`**: same exposure through `implement.run` and the default labels and roles.
- **`tests/test_implement_ledger.py`, `test_tower_end_to_end.py`, `test_tower_orchestrator.py`, `test_tower_timeline.py`, `test_flow_stop_baseline.py`**: these reference implement, through stop text or labels. Wording changes in the stop messages of `_hand_stop` or `_blocked` would break baseline comparisons.
- **`tests/test_flow3_experiment_bed.py`**
  - C1 (around line 94): asserts `cfg.stage_options == stage_options.defaults()`. This still holds, since both gain the new stage.
  - C4 unknown-stage case uses `ship`. Still fine.
  - C7 (159–167): asserts that `experiment_lines` for `review.max_rounds=2` contains no `note stages:` line, and that a default config gives `[]`. This breaks if the new defaults don't round-trip as default through `non_default`. For example, a `model` default of `""` that `_check` would reject is fine only because defaults are never run through `_check`.
  - The line-105 case refuses `implement_single` for `plan`. Still fine.
- **`tests/test_flow3_plan_rebuttal.py` (235, 577), `test_flow3_plan_split_step.py` (190), `test_flow3_review_merge.py` (445)**: pin specific `MODELS`, `LIMITS` and `BY_ROLE` entries. Safe if the entries are only added to.
- **`tests/test_flow3_cli.py` and `test_flow3_record.py`**: may compare stored `stage_options` or state documents verbatim. Look for exact dict equality on `stage_options` that would now include `implement_single`.
- **`tests/test_suites_import_harness.py`**: the new suite must `import _test_harness` before any other project import.

## 4. The three steps most likely to be got wrong

1. **Where the synthetic unit is built, and under what stage key.**
   - Build it from `self.plan["units"]` after `_Stage.__init__` has filtered them: protected files dropped, spec-only units in `done_units`, `hand_units` known. Skip units already in `done_units`. Run `_hand_stop` for any unit in `self.hand_units` before the single build.
   - Building from `ctx.flow.data("plan")["plan"]` directly would put protected files in the allow-list. A unit left with no files would also produce an empty list, which `heal.write_call` reads as "any file except protected".
   - Keep `STAGE = "implement"` for `ctx.flow.data`, `questions.*` and `record.write_step_record`. If the new module uses `"implement_single"` as its stage key, the engine's answers for stage `implement` are never taken, `work.protected_paths` and `mergegate` lose `test_edits` and `widened`, and the step record goes to a non-existent position.
   - Write the experiment fields to the separate `set_data("implement_single", ...)` only.

2. **How the model is resolved.**
   - `stage_options.resolve` always fills in defaults, and `cli.py` stores them in the flow. If `implement_single.model` defaults to the literal `"haiku"`, the option always "wins", and `models: {implementer_single: sonnet}` or `models: {"*": ...}` can never take effect. That contradicts step 2 of the plan.
   - Use a sentinel default, such as an empty string or `"default"` that the stage recognises, meaning: use `config.model_for("implementer_single", ctx.cfg.models)`. Give `correct_with` the same treatment: `"none"` means off, and the `corrector` role model applies only when the option names no model.
   - Read options through `flow_option`.
   - Pass the resolved model to the first call, to `resume_worker` after answers, and to `worker_repair`. Today all three build specs with no model.
   - Note that `config.stronger` turns a full model ID into `"sonnet"` on escalation.

3. **Where the correction pass goes, and keeping it to one run.**
   - It goes after the build's write call and any question rounds in `one_unit`, and before `_check_after` / `_diagnose`. Spec tests and the fast check measure the corrected code.
   - The check-only block route in `_blocked` (line 671), which also calls `_check_after`, needs the same hook.
   - Store a marker such as `d["correction"] = {"done": True, "base", "commit"}` before parking or returning. Without it, re-entry through `_after_judge_answers` or `_measure_last` could re-run the pass. A guard against re-entry like that is what `edit_base` and `test_fix_base` do elsewhere in this file.
   - Run it through `heal.write_call` with role `"corrector"`:
     - `allowed = work.allowed_with_released(ctx, synthetic["files"], role="corrector")`
     - `protected = work.protected_paths(ctx, role="corrector")`
     - message `"fix: correction pass"`
     - `done_when=None`, so a no-op correction isn't treated as finished work.
   - Wrap it in `work.guard_blocked`, so a blocked corrector goes through `_blocked` or `_blocked_card` and not a crash.
   - Build the diff from `d["start_head"]..HEAD` with `work.cap`.
   - Record the changed files as `git diff --name-only <pre> HEAD`. Take the turns and cost from `call` events with `role == "corrector"`, not from the returned `CallResult`.
   - Never include review data in the prompt.
