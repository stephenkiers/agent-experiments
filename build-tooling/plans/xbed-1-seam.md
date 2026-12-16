# flow3 experiment bed, wave 1: stage map, skip list, per-run overlay, stage_options

Part of the flow3 experiment-bed epic (`~/.claude/plans/flow3-pluggable-stages.md`, tickets E1, E2, E4).
This is the seam every later ticket builds on. Wave-2 builders will start from this branch and rely on the
exact contracts named under "Contracts other tickets rely on", so keep those names.

No behaviour change for a flow.yaml that sets none of the new keys and a run without the new flags.

## Context (read these first)

- `scripts/flow3/stages.py` — `STAGE_MODULES`, lazy registry, `FLOW3_STAGES` test seam.
- `scripts/flow3/driver.py:13-20` — hardcoded `_NEXT`; `step()` is pure (no I/O); review/fix branching below it;
  `MAX_REVIEW_ROUNDS` from `config.py`.
- `scripts/flow3/types.py:14-16` — `STAGES` tuple; `Action` validation at `types.py:368`.
- `scripts/flow3/record.py:49` — record numbering by `STAGES.index`.
- `scripts/flow3/repoconfig.py` — `_TOP_KEYS` (line 37), `RepoConfig` dataclass (115), `TRUST_WIDENING` /
  `NOT_WIDENING` (48-63; every RepoConfig field must be in one of them — there is a test for that),
  `parse` (335), `clamp_in_repo` (~514), `load` (541), doctor further down.
- `scripts/flow3/engine.py` — `driver.step` call at 839, ctx building, `MERGE_STAGES`.
- `scripts/flow3/cli.py` — `run` parser and `cmd_run` (954), `status` (206).
- `scripts/flow3/light_path.py:26` — review round count.
- `scripts/flow3/state.py` — flow state, `set`/`set_data`.
- Tests: `tests/test_flow3_*.py` (124 suites; find owners with `grep -l driver\\|repoconfig\\|stages tests/test_flow3_*`),
  `tests/flow3_fake_stages.py` (`STAGE_NAMES`, `REGISTRY`).
- Docs: `docs/v3/PLAN.md` §7 and §9, `docs/v3/USING.md`, `docs/v3/INTERFACES.md`.

## Implementation steps

1. **New stage name.** Add `"tests_after"` to `types.STAGES` between `"implement"` and `"review"`. Add it to
   `STAGE_MODULES` pointing at `scripts.flow3.steps.tests_after` (module does not exist yet; a later ticket adds
   it). Add it to `tests/flow3_fake_stages.py`. Record numbering in `record.py` follows `STAGES` — check no test
   hardcodes a record number for review/fix/ship; adjust them if they do.

2. **Default skip.** Define in `stages.py`:
   - `OPTIONAL_STAGES = ("spec_tests", "tests_after")` — the only stages that may be skipped.
   - `DEFAULT_SKIP = ("tests_after",)` — skipped unless a config says otherwise.
   - `MODULE_ALLOWLIST: Dict[str, Tuple[str, ...]]` — stage name -> module paths allowed for it. Initially each
     stage's current module, plus `"plan": (..., "scripts.flow3.steps.plan_askers")`,
     `"implement": (..., "scripts.flow3.steps.implement_single")`, `"tests_after": ("scripts.flow3.steps.tests_after",)`.
     Every allowed path must start with `scripts.flow3.` — assert it at import.

3. **Config keys.** In `repoconfig.py` add top keys `stages`, `skip`, `stage_options`:
   - `stages:` mapping stage name -> module path. Unknown stage name, or a module not in
     `MODULE_ALLOWLIST[stage]`, is a `ConfigError` naming the key. Never import arbitrary paths.
   - `skip:` list of stage names. A name not in `OPTIONAL_STAGES` is a `ConfigError`
     ("skip: <name> cannot be skipped; only spec_tests, tests_after"). An empty list means skip nothing
     (so `skip: []` turns `tests_after` on). Absent means `DEFAULT_SKIP`.
   - `stage_options:` mapping stage name -> mapping of option -> scalar/list. Validated against a registry
     `STAGE_OPTION_SPECS` in a new module `scripts/flow3/stage_options.py`: `{stage: {option: (type, default, help)}}`.
     Unknown stage or option is a `ConfigError`. Later tickets add their options to this registry; this ticket
     adds only the review options in step 6.
   - New `RepoConfig` fields: `stage_modules: Dict[str, str]` (resolved map, every stage present),
     `skip: Tuple[str, ...]`, `stage_options: Dict[str, Dict[str, Any]]` (with defaults filled in).
   - `stages` and `skip` are trust-widening: add them to `TRUST_WIDENING`; `clamp_in_repo` resets them to the
     defaults (current modules, `DEFAULT_SKIP`) and reports them as ignored. `stage_options` goes in `NOT_WIDENING`.
   - `doctor` prints one line each for a non-default stage map, skip list and stage_options. Doctor also
     refuses (error, not warn) a config whose stage modules fail to import.
   - `init` writes nothing new (defaults), but its template comment mentions the three keys in one line.

4. **Stage dispatch.** `stages._load(stage)` takes the module path from the config when given:
   add `resolve(stage, cfg_modules) -> StageFn`; the engine calls it with `ctx.cfg.stage_modules`. The
   `FLOW3_STAGES` test seam still wins over everything.

5. **Order from config.** Replace `_NEXT` in `driver.py` with an order computed from `types.STAGES` minus
   `skip`, keeping `step()` pure: add a parameter `skip: Tuple[str, ...] = stages.DEFAULT_SKIP` (import the
   constant without importing stage modules) and compute next-stage with a small pure helper
   `next_stage(stage, skip)` over `("worktree", "plan", "spec_tests", "implement", "tests_after", "review")`.
   `fix -> review` and the review/ship/merge branching stay as they are. The engine passes
   `flow`'s stored skip (step 7) on every `driver.step` call. Keep the existing tests green; add table tests for
   skip `()`, `("spec_tests",)`, `("tests_after",)`, `("spec_tests","tests_after")`.

6. **Review options (first stage_options).** Register in `STAGE_OPTION_SPECS["review"]`:
   - `max_rounds: int` (default `config.MAX_REVIEW_ROUNDS`, range 1-5)
   - `light_path: bool` (default true) — false means never take the light path.
   Use them: `driver.step` takes `max_review_rounds: int = MAX_REVIEW_ROUNDS` (engine passes the option);
   `light_path` reads the option where it decides `is_light` (pass the cfg value in from `steps/review.py`).

7. **Per-run overlay and arm label.** `run` gains `--config <path>` and `--arm <label>`
   (label: `[a-z0-9][a-z0-9-]{0,30}`).
   - The overlay is a YAML mapping with the same keys as flow.yaml; it is deep-merged over the repo's loaded
     config text (overlay wins key by key; lists replace), then parsed with the same validation. Because the
     overlay file lives outside the repo, trust-widening keys from it are honoured even when the base config
     is in-repo; refuse an overlay path inside the repo root.
   - At flow start, store in the flow state: `config_resolved` (the merged YAML text), `config_sha256`,
     `config_overlay` (path or null), `arm` (label or null), `stage_modules`, `skip`, `stage_options`.
   - On every later run/resume, the engine builds the RepoConfig from the stored `config_resolved` if present
     (not from the repo's current flow.yaml), so a flow keeps the config it started with. `resume --config` with
     a different sha is refused with a clear message; same sha is fine.
   - `status` shows `arm` and a short config sha when set.

8. **Recorded modules.** Every step record header (`record.write_step_record`) gains
   `module: <path>` and, when set, `arm: <label>` and `config: <sha12>`. The `call` event in `runner.py`
   gains `arm` when set (read from the flow state).

9. **Docs.** `docs/v3/USING.md`: a section "Running experiments" — stages, skip, stage_options, `--config`,
   `--arm`, with one overlay example. `docs/v3/PLAN.md` §7/§9: the new keys. `docs/v3/INTERFACES.md`: the
   contracts below. Fix the drift at `docs/v3/PLAN.md:378` (model overrides live in flow.yaml `models:`, not
   `.claude/flow3.json`). Keep docs plain and short.

## Contracts other tickets rely on (keep these names)

- `scripts/flow3/stage_options.py`: `STAGE_OPTION_SPECS` dict; `def option(cfg, stage: str, name: str) -> Any`
  returns the resolved value (default if unset). Later tickets register options by adding entries to
  `STAGE_OPTION_SPECS` in that file.
- `stages.MODULE_ALLOWLIST`, `stages.OPTIONAL_STAGES`, `stages.DEFAULT_SKIP`.
- `RepoConfig.stage_modules`, `.skip`, `.stage_options`.
- Flow state keys `arm`, `config_sha256`, `config_resolved`.

## Tests

- repoconfig: each new key valid/invalid; module outside allow-list refused; skip of a non-optional stage
  refused; in-repo clamp of `stages`/`skip`; `stage_options` unknown key refused; every RepoConfig field
  is in TRUST_WIDENING or NOT_WIDENING.
- driver: next-stage table for the four skip sets; `max_review_rounds` 1 and 3.
- engine/cli: `--config` overlay precedence; overlay inside repo refused; stored config used on resume;
  changed overlay on resume refused; `--arm` stored and shown by status; record header has `module`.
- Existing flow3 suites stay green.

## Verification

Run the check command given in your instructions (the minimum check) until green. Do not run the full suite
yourself; it runs once at integration.

## Done when

All steps above are implemented with tests, the minimum check is green, and a flow.yaml with no new keys
behaves exactly as before.

## Open questions

None
