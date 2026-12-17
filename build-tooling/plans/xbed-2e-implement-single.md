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
