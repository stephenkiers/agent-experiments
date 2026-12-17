# Fix pass

This branch already implements the plan below. An independent review of the branch found the problems listed under "Review findings". Fix those problems only. Do not redo or restructure work that is already done. If a finding is wrong, leave the code and say why in your report.

## Review findings

## 1. Plan steps missing or only partly done

- **Step 2:** "Option `implement_single.model` … Role name `implementer_single` in `config.MODELS` … the option wins."
  - Partly done. In `build_model`, the option only wins when its value differs from `haiku`. If a flow sets `model: haiku` and `models: implementer_single: sonnet`, the build runs on sonnet. The docs describe this, but it contradicts "the option wins".
  - The build calls also still go out under role `implementer`. `implementer_single` is only used to look up the model and the limits.
- **Step 3:** "role `corrector` (add to `config.MODELS`, default `sonnet`)".
  - Partly done. In `correct_model`, any `correct_with` value other than `none` is returned as given. The `config.model_for(CORRECT_ROLE, …)` fallback can never be reached.
  - So `models: corrector` has no effect, and the `corrector: sonnet` default in `MODELS` is never used. USING.md still says "role `corrector`, default `sonnet`".
- **Step 4:** "turns and cost per pass".
  - Partly done. `_pass_record` records only the final `CallResult`. Continuations, the shortfall escalation, the protected-path retry and the resume after answers all return only the last attempt. Earlier attempts' turns and cost are dropped, and `model` shows the escalated model rather than the configured one.

## 2. Defects

- **`implement_single._SingleStage._after_build` — failures in the correction pass are not handled like build failures. Severity: medium-high.**
  - `heal.write_call` for the corrector can raise `heal.Blocked` or `FlowStop` (blocked, protected edits twice, unit-shortfall). Nothing catches these in `_after_build`. On the build path, `one_unit` sends `heal.Blocked` through `self._blocked(...)`, which handles cards and the check-only `needs: shell` case (#778). The corrector skips all of that.
  - Unit `all` is not marked done and `d["pending"]` is empty. On resume, `one_unit` goes into the `else` branch and runs the whole build session again on top of the committed build, then runs the correction again.
- **`_after_build`, corrector `needs_answers` — questions are silently dropped. Severity: medium.**
  - `prompts/flow3/corrector.md` tells the corrector it may return `needs_answers`. `write_call` returns normally in that case, the result is committed and recorded, and the questions never become cards.
  - The `elsewhere` list the prompt asks for is also thrown away.
- **`_SingleStage.units` — hand-edit units stop before anything is built. Severity: medium.**
  - Every unit that names only protected files calls `_hand_stop` before `super().units()` runs.
  - The default stage stops for these units in dependency order, after the units they depend on are built. Its own comment says the flow "never asks for an edit ahead of its deps".
  - In this module, a hand unit that depends on other units asks the human to edit before those units exist.
- **`_after_build` — the corrector's allowed files differ from the build's. Severity: low.**
  - `allowed_with_released(..., role=CORRECT_ROLE)` and `protected_paths(ctx, role=CORRECT_ROLE)` are called with role `corrector`. The build used role `implementer`.
  - A `resume --release` that was released to `implementer` stays protected for the corrector, and its edits are reverted. The plan asks for "Same allowed files as the build".
- **`build_model` / `heal.write_call` — escalation with a full model ID goes down to sonnet. Severity: low.**
  - Full model IDs are now allowed for the builder. `config.stronger()` maps any unknown model to `sonnet`.
  - So `model: claude-opus-5-5` drops to sonnet on a shortfall retry.
- **`_after_build` — the diff is cut off with no warning. Severity: low.**
  - `work.cap(diff, 60000)` truncates large builds. The corrector is told it is reading "the full diff".
- **`_SingleStage.finish` — misleading builder line when nothing was built. Severity: low.**
  - If every unit was already done or handed to the human, the record still says "Builder: haiku, 0 turns, $0.00." for a session that never ran.

## 3. New tests that do not test the new behaviour

- **"an edit to a protected path is reverted and the work lands without it"** (`s-protected`): `docs/x.md` is outside the unit's allowed files, so it would be reverted even if `docs/` were not protected. The test does not separate protected-path handling from the allowed-files check. Nothing tests a unit that names a protected file (the hand-unit path or the "owed" path).
- **"the corrector is held to the same allowed files"** (`s-correct-bad`): only checks a file outside the allowed list. It does not check that the corrector gets the build's released files, so the role mismatch above goes unnoticed.
- **"the module is allowed for the implement stage"**: checks the wave-1 allowlist entry, not anything this change added.
- **"the options are registered"**: only checks the option names. No test selects the module through `stages:` / the stage loader.
- **"models: implementer_single applies while the option is at its default"**: confirms the "option wins only when not `haiku`" behaviour rather than the plan's rule. No test covers `models: corrector`.
- **Error paths:** no test covers a corrector that blocks, asks questions or runs out of turns, or re-entry after a correction failure.


## Original plan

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
