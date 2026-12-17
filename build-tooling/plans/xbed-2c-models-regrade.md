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
