# flow3 experiment bed, wave 2c: exact model IDs, version pinning, severity anchors and regrade

Epic tickets E7 and E8 (`~/.claude/plans/flow3-pluggable-stages.md`). Builds on wave 1 (on this branch):
`scripts/flow3/stage_options.py` (`STAGE_OPTION_SPECS`, `option(cfg, stage, name)`), flow state `arm`.
Defaults must leave today's behaviour unchanged.

Why: a model upgrade in September shifted how reviewers label severity (same kind of findings, lower labels).
Experiments compare arms that may run on different model versions, so every call must record the exact model,
an arm must be able to pin one, and findings need a second, fixed severity scale.

## Context

- `scripts/flow3/runner.py` — `build_argv` (382, `--model <alias>`), model chosen at 473
  (`spec.model or config.model_for(...)`), `CallResult` built at ~522, `_record` (~544) writes `meta.json` and the
  `call` event.
- `scripts/flow3/config.py` — `MODELS` role table, `model_for`, `stronger(model)` (escalation).
- `scripts/flow3/repoconfig.py` — `_MODELS = ("haiku","sonnet","opus","fable")` validates `models:` values.
- `scripts/flow3/types.py` — `CallResult`.
- Review findings: `scripts/flow3/schemas.py:120-135` (finding with `severity` critical/high/medium/low);
  `scripts/flow3/steps/review.py` and `steps/review_merge.py` (where findings are stored in the flow data);
  `prompts/flow3/reviewer.md`, `prompts/flow3/triage.md`.
- `scripts/flow3/cli.py` — subcommand registration pattern.

## Implementation steps

1. **Exact model IDs.** The CLI's JSON result carries `modelUsage` (an object keyed by exact model ID, e.g.
   `claude-sonnet-5-5`). Parse its keys in `runner.py` into `CallResult.model_ids: Tuple[str, ...]` (empty when
   absent; never fail the call over it). Write `model_ids` into `meta.json` and the `call` event. Check the fake
   provider used by tests and make it emit `modelUsage` so the path is exercised.
2. **Per-flow model summary.** At the end of each stage record, list the distinct exact model IDs used by that
   stage's calls with their roles (one line per model: `claude-x: plan_expert x5, plan_carl x1`).
3. **Pinning.** `models:` in flow.yaml (and overlays) accepts either an alias or a full model ID matching
   `^claude-[a-z0-9.-]+$`. `config.stronger(model)` maps a full ID to its family by the substring
   haiku/sonnet/opus/fable and returns the next stronger alias (an escalation leaves the pin; record that it did).
   `doctor` prints pinned roles.
4. **Severity anchors.** New file `prompts/flow3/severity_anchors.md`: one short definition per level
   (critical/high/medium/low) and two worked examples per level, written generically (no project names). Use
   these definitions: critical = data loss, security hole, or the feature broken for everyone; high = a real
   bug a user will hit, or a test that cannot fail on the code it claims to cover; medium = a bug on an edge path,
   a missing check that matters later, misleading docs; low = style, naming, minor clarity.
   Register `review.severity_anchors: bool` (default false). When true, the reviewer and triage prompts include
   the anchors file. Default off, so live reviews are unchanged.
5. **Regrade command.** `python3 -m scripts.flow3 regrade <repo> <issue> [--arm <label>] [--force]`:
   - Reads every review finding the flow stored (all rounds).
   - One call per batch of up to 15 findings, role `severity_grader` (add to `config.MODELS`, default `sonnet`;
     schema in `schemas.BY_ROLE`: list of `{id, severity, reason}` with reason at most 25 words). The prompt is a
     new `prompts/flow3/severity_grader.md` that includes the anchors file and each finding's title, detail,
     file and lens, but NOT the original severity (the grader must be blind to it).
   - Writes `<flow dir>/regrade.json`: `{grader_model_ids, anchors_sha256, findings: [{id, original, regraded,
     reason}]}`. Skips if present and anchors sha unchanged, unless `--force`.
   - Prints a 4x4 table original vs regraded and the share that moved down / up.
   - Read-only for the flow otherwise: never changes stage, state or findings.
6. **Docs.** `docs/v3/USING.md` "Running experiments": model pinning, where model IDs are recorded, `regrade`.

## Tests

- runner: `model_ids` parsed from `modelUsage`; absent `modelUsage` gives empty tuple; meta.json and event
  carry it.
- repoconfig: full model ID accepted; malformed refused; `stronger` from a pinned ID.
- review: anchors included only when the option is on.
- regrade: fake provider; blind prompt (original severity not in prompt text); output file shape; skip on
  rerun; `--force`.

## Verification

Run the check command in your instructions (minimum check) until green. Not the full suite.

## Done when

Every call records exact model IDs, a role can be pinned to a version, and `regrade` writes a blind second
severity for every finding of a flow.

## Open questions

None


## Impact map (written before the build; check it against the code)

# Impact map: flow3 experiment bed, wave 2c (model IDs, pinning, severity anchors, regrade)

## 1. Files to change

**`scripts/flow3/types.py`**
- `CallResult` (line 168): add `model_ids: Tuple[str, ...] = ()`.
  - It must have a default, because tests build `CallResult(...)` directly: `test_flow3_heal.py`, `test_flow3_rebuttal_paths.py` (×3), `test_flow3_spec_tests.py`.
  - It must also come after the last field that has no default.

**`scripts/flow3/runner.py`**
- `run()` (470): read `event.get("modelUsage")`, a dict keyed by model ID, into a sorted tuple. Pass it to `CallResult(...)` (523–536).
  - If the key is missing or is not a dict, the value is `()`. Never raise.
- `_record()` (550):
  - Add `"model_ids": list(result.model_ids)` to the `meta` dict. It goes in `meta.json` only, with no new file in the call dir.
  - Add `model_ids=` to the `flow.event("call", ...)` kwargs.
- `build_argv` (382): no change. A full ID passes through `--model` as it is.

**`scripts/flow3/config.py`**
- `MODELS`: add `"severity_grader": "sonnet"`.
- `LIMITS`: add a `severity_grader` entry, or accept `DEFAULT_LIMITS = (20, 600)` on purpose.
- `STRONGER`: add `"fable": "fable"`.
- `stronger(model)`:
  - Map a full ID to its family by looking for the substrings `haiku`, `sonnet`, `opus` and `fable`, then look that family up in `STRONGER`.
  - The fallback for a string it cannot parse must not downgrade opus or fable.
  - The result is always an alias, which means escalating leaves the pin.
- Add a small helper, e.g. `family_of(model)`. Both `stronger` and the doctor line need it.

**`scripts/flow3/repoconfig.py`**
- `_MODELS` (35) and the `models:` validation loop (443–450):
  - Accept an alias, or a full ID matching `^claude-[a-z0-9.-]+$`.
  - Keep the error text `"models.%s: must be one of ..."`, so `test_flow3_repoconfig.py:177` still matches on `models.reviewer`.
- Doctor: add a "pinned roles" line, e.g. `note models: reviewer=claude-opus-4-1-20250805`, printed only for roles whose value is a full ID.
  - Either add it in `_doctor_body` (1205) next to `experiment_lines(cfg)`, or append it inside `experiment_lines` only when a full ID is present.
  - Either way, a config with only aliases, or a default config, must still give `experiment_lines(...) == []`.
- Init template (996–1000): you may add a comment that full IDs are allowed. Test C8 needs the literal text `"stages:, skip:, stage_options:"` to stay as it is.

**`scripts/flow3/stage_options.py`**
- `STAGE_OPTION_SPECS["review"]`: add `"severity_anchors": OptionSpec(bool, False, ...)`.

**`scripts/flow3/steps/review.py`**
- In `run` (about 1614), read `severity_anchors = stage_options.flow_option(flow, ctx.cfg, STAGE, "severity_anchors")` and pass it down.
- Reviewer render (344), the Carl render in `_carl` (380) and the `_triage` render (480):
  - When the option is on, pass `severity_anchors=<text of prompts/flow3/severity_anchors.md, under its heading>`.
  - When it is off, pass `severity_anchors=""`.

**`prompts/flow3/reviewer.md` and `prompts/flow3/triage.md`**, and `review_carl.md` if Carl gets the anchors too
- Add a `{{severity_anchors}}` placeholder near the severity lines: reviewer.md:22, triage.md:72, review_carl.md:25.
- Put it on its own line with no heading of its own, so the prompt is unchanged when the value is empty. See section 4, item 2.

**`prompts/flow3/severity_anchors.md`** (new)
- One anchor block each for critical, high, medium and low.

**`prompts/flow3/severity_grader.md`** (new)
- Placeholders for the anchors and for the batch of findings. It must not mention the original severity.

**`scripts/flow3/schemas.py`**
- Add a grader schema, e.g. `_obj({"grades": _arr(_obj({"id": _STR, "severity": {"enum": [...4]}, "reason": _TEXT}))})`.
- Register it in `BY_ROLE` (590–623) as `"severity_grader"`.

**`scripts/flow3/regrade.py`** (new; or a `cmd_regrade` in cli.py)
- Find the flow with `FlowDir.find(repo, issue)`.
- Collect findings from `flow.data("review")["rounds"][*]["findings"]`.
- Build a blind view with id, lens, file, line, title, detail and suggestion only. It must not include `severity` or `bucket`.
- Send batches of up to 15 through `runner.run(CallSpec(role="severity_grader", ...), sink, cfg.models)`.
- Cut each reason to 25 words in the driver.
- Write `<flow>/regrade.json` as `{grader_model_ids, anchors_sha256, findings:[{id, original, regraded, reason}]}`.
- Skip when `regrade.json` exists and its `anchors_sha256` equals the current one, unless `--force` is given.
- Print a 4×4 original×regraded table.

**`scripts/flow3/cli.py`**
- `_parser()`: add a `regrade` subparser with positionals `repo` and `issue`, and options `--arm` and `--force`. Copy the `--arm` pattern at 183–192.
- `main()` dispatch chain (1663–1729): add the branch.
- Errors raise `CliError` or `ValueError`, which map to exit 1.

**`scripts/flow3/engine.py`**
- At `stage_done`, around 942–946: after `heal.end_stage(flow)` and before or after `flow.event("stage_end", ...)`, build the per-stage model summary.
  - Group the `call` events in `flow.events()` since the matching `stage_start` (923) by model ID, falling back to `model` when `model_ids` is empty. Count roles per model.
  - Append it with `record.write_step_record(flow, stage, [("Models", "claude-x: plan_expert x5, plan_carl x1")])`.
  - Only for stages that already wrote a record this run.

**`tests/flow3_fake_claude.py`**
- Add `"modelUsage": {<id>: {...}}` to the result dict (153–158), e.g. `claude-<alias>-fake` built from `--model`, or taken from an entry field `model_usage` documented in the docstring (17–30).
- Error modes `crash` and `empty` stay with no event.

**`docs/v3/USING.md`**
- "Running experiments" (714–754): document
  - full-ID `models:` values, and that escalation drops to an alias
  - the doctor pinned-roles line
  - `stage_options.review.severity_anchors`
  - `regrade`
  - `model_ids` in `meta.json`, the `call` event, and the step-record "Models" lines
- Update line 724 ("Today: `review.max_rounds` ... `review.light_path`").

## 2. Callers and consumers elsewhere

**Model escalation (`config.stronger`)**
- `heal.py:815` and `heal.py:832` (unit-shortfall) call `config.stronger(result.model)`.
  - `result.model` can now be a full ID.
  - Record the escalation from a pinned ID in the `_heal(ctx, "unit-shortfall", ..., model=stronger)` event, e.g. `from_model=result.model`.
- `steps/implement.py:877/891` (`base = config.model_for("fixer", ...)`, then `config.stronger(base)`): `base` can be a full ID.
- `steps/work.py:207–208` (`model = base if rnd<=1 else config.stronger(base)`): same.

**Model resolution**
- `config.model_for` returns the full ID unchanged.
- `runner.run` (473) and `build_argv` pass it to `--model`.
- `heal.py:450` calls `runner.run(current, ctx.flow, ctx.cfg.models)` and inherits it.

**Readers of `call` events**
- `state.cost_of(events)`: extra keys do no harm.
- `cli` `status`: no change.
- The engine model summary is a new reader.

**Readers of review findings, which regrade reads but must not write**
- Review rounds: `finding_summary.py:53`, `mergegate.py:97/106/124/156/176/198`, `steps/fix.py:101/479`, `steps/ship.py:60/78`, `tower/mergecard.py:120`.
- Ids follow `r<round>-<n>` (review.py) and are kept by `review_merge.py:140`.
- Severities may already be the dedupe-merged worst severity (`finding_dedupe.py:128`), so `original` is the post-dedupe value.

**Other readers**
- Stage options: `stage_options.flow_option` reads the snapshot stored in flow state at start.
  - Flows started before this change have no `severity_anchors` key. `flow_option` must fall back to the spec default, False.
- `schemas.BY_ROLE`: `work.worker_spec`, and the identity checks in plan and review_merge tests.
- `codepin.preload` (`PINNED_DIRS` holds `prompts/flow3`) pins the two new `.md` files automatically. A running driver sees them only after a restart.
- Overlay path: `repoconfig.merge_overlay` (656) → `parse`. The validation change covers `run --config` overlays with no extra work. `NOT_WIDENING` already holds `models` and `stage_options`, so no new field is added there.

## 3. Existing tests that could break, and how

**Runner tests**
- `tests/test_flow3_runner.py`
  - The exact call-dir file list `[argv.json, meta.json, output.json, prompt.md, raw.json, stderr.txt]` breaks if `model_ids` is written to its own file.
  - Line 359 asserts `fake.generate` output exactly. It breaks if `modelUsage` changes what `generate()` returns, rather than only the printed result event.
- `tests/test_flow3_runner_call_fields_blind.py`: hang mode prints no result event. `model_ids` must default to `()` there, not raise.
- Direct `CallResult(...)` construction in `test_flow3_heal.py`, `test_flow3_rebuttal_paths.py` and `test_flow3_spec_tests.py` gets a `TypeError` if `model_ids` has no default or sits before a field that has none.

**Config and doctor tests**
- `tests/test_flow3_repoconfig.py`
  - 177: `models: {reviewer: gpt}` must still raise on `models.reviewer`.
  - 178: an unknown role must still raise.
  - 191: `{"*": "haiku"}` must still parse.
  - A loose regex such as `claude-.*` would also let through strings like `claude-` alone, or values with spaces.
- `tests/test_flow3_experiment_bed.py`
  - C7 (164): `experiment_lines(parse(BASE)) == []` breaks if a models line is always emitted.
  - C4 (120–134): "unknown option refused" still uses `nope`, so it is fine.
  - C5 (142–144): no new `RepoConfig` field is needed. If one is added, C5 fails unless it is classified.
  - R1 (257–260) reads only `max_rounds` from the stored `stage_options` doc. A new default key is fine.
  - C8 needs the template text kept.

**Escalation tests**
- `test_flow3_heal.py` (around 991)
- `test_flow3_implement.py:278, 397–402` (judged fix on a stronger model than round 1)
- `test_flow3_work.py:206–214`
- `test_flow3_write_progress.py:154`

These assert `stronger("haiku")=="sonnet"`, `stronger("sonnet")=="opus"` and so on. They break if the alias path changes, or if an unknown-string fallback changes a value one of them relies on.

**Review tests**
- `tests/test_flow3_review.py`, `test_flow3_review_merge.py`, `test_flow3_review_rebuttal.py`, `test_flow3_north_star_review.py`
  - Each reviewer, Carl or triage render raises `KeyError` from `prompts.render` if a template gains `{{severity_anchors}}` and any call site does not pass it.
  - Fixtures that compare prompt text or `prompt.md` content break if default-off is not byte-identical.

**Record tests**
- `tests/test_flow3_record.py:32,37`: step-record names, and `body.startswith(...)`. They break if the model summary is written as the first section, or as a new file name.
- Engine/driver tests that count step-record sections or files: the per-stage summary adds a section to every stage's record and must not create a record for a stage that wrote none (merge_gate).

**Role-table identity tests**
- `test_flow3_plan.py:1062`, `test_flow3_plan_rebuttal.py:235–238, 574–580`, `test_flow3_plan_split_step.py:189–191`, `test_flow3_review_merge.py:445`. Only a risk if `severity_grader` reuses an existing schema object by identity or renames one.

**Other**
- `tests/test_flow3_codepin.py`: if it counts pinned prompt files, two new `.md` files change the count.
- `tests/test_flow3_cli.py`: a test that lists subcommands or help output.
- New suites must `import _test_harness` first (`tests/test_suites_import_harness.py`).

## 4. The three steps most likely to go wrong

**1. Step 3, `config.stronger` for full IDs and fable**
- Today `STRONGER.get(model, "sonnet")` sends every full ID, and `fable`, to sonnet. A flow pinned to `claude-opus-…` or to fable would silently escalate down to sonnet in `heal.py:815/832`, `implement.py:891` and `work.py:208`.
- The mistake to avoid: adding the regex to `repoconfig` while leaving `stronger` keyed on exact aliases.
  - Map the family by substring first.
  - Add `fable: fable`.
  - Make the unknown fallback no weaker than its input.
  - Record the pin-leaving escalation at the caller: the `_heal(..., model=...)` event and the runner `call` event. Don't log from inside the pure `stronger`.

**2. Step 4, the anchors placeholder in the review prompts**
- `prompts.render` raises `KeyError` on any unfilled `{{severity_anchors}}`. reviewer.md has `{{extra}}` already, and triage.md has none.
- The mistakes to avoid:
  - Adding the placeholder to a template while leaving any render site unchanged. The sites are reviewer at review.py:344 (both `reviewer` and `reviewer_mech` roles), `_carl` at 380 if review_carl.md changes, and `_triage` at 480.
  - Wrapping it in a fixed heading that stays when the option is off, so the default prompt changes.
  - Reading the option with `stage_options.option(cfg, ...)` instead of `flow_option(flow, cfg, "review", "severity_anchors")`. A resumed flow would then pick up a flow.yaml edited after it started.
- Default off must give byte-identical prompts. Put the placeholder on a line by itself, and make the "on" value carry its own heading and trailing newline.

**3. Step 5, regrade blindness, schema shape and "read-only"**
- Blindness:
  - Don't reuse `_finding_view` (review.py:416). It includes `severity`.
  - Also strip `bucket`, any `challenge`/`evidence` text, and the deferral-question text that names the severity.
- Schema: the top level must be an object, e.g. `{"grades": [...]}`. The runner rejects structured output that is not a dict.
  - `schemas.validate` has no maxLength or word count, so the 25-word cap is a driver truncation.
- Matching grades to findings: match by `id` (`r<round>-<n>`) across all rounds. Treat a missing or extra id in a batch as an error rather than shifting by position.
- Read-only: running grader calls through `flow.next_call_dir`/`flow.event` adds `call` events and cost to the flow, which changes `cost_of` and the stage model summaries.
  - Use a regrade-specific sink under `<flow>/regrade/`, or decide explicitly and document that those events are allowed. In either case, take `grader_model_ids` from `CallResult.model_ids`.
  - Never write `state.json` or `data["review"]`.
- The skip check compares `anchors_sha256`, the sha of `severity_anchors.md`, before any call is made. `--force` bypasses it.
