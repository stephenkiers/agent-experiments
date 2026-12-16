# Epic: flow3 as an experiment bed (pluggable stages, recorded arms, new plan/implement/test modules)

Written 2026-12-15. Source: planning-bench chapter 2 findings, the owner's review history, and a read of
`scripts/flow3/`. Experiments that will judge these changes: `planning-bench/NEXT-EXPERIMENTS.json` and
`NEXT-EXPERIMENTS-2.json` (R1, R2, R7, R8, R9).

## Goal

Make flow3's stages swappable per repo and per run, so that new stage designs can be A/B tested on real tickets
without touching the current ones. Then add three new stage modules beside the current ones:
`plan_askers`, `implement_single`, `tests_after`. The current stages stay the default until the experiments say
otherwise. Review is not replaced; it only gains configurable options.

## Non-goals

- No change to the default flow for any repo until an A/B says so.
- No change to review's lenses or prose (review has earned its place; 52% of 1,217 reviews found a critical or high).
- No new flow (no flow4).

## What exists (evidence)

- Registry: `scripts/flow3/stages.py:18-27` maps name to module; each module has `run(ctx) -> StageResult`.
  Only override is the test seam `FLOW3_STAGES` (`:29,54-63`), which swaps the whole registry.
- Order is fixed: `driver.py:14-20` (`_NEXT`), review/fix branching `:74-79`, round cap `:67-71`; stage names
  closed in `types.py:14-16`, `Action` rejects others (`types.py:368`); record files numbered by position
  (`record.py:49`).
- `flow.yaml` top-level keys are closed: `repoconfig.py:37-45`; plan keys `_PLAN_KEYS = ("split_over_units",)`.
  Model roles from `config.py:11-49`, limits `:55-91`, schemas `schemas.BY_ROLE` (`schemas.py:590`).
- Plan stage `steps/plan.py` (1,780 lines): selector seats 3-7 personas from `reviewers/index.yaml`, Nick and
  Carl always; each expert gets full persona prose (`common.persona_text`, `steps/common.py:65`); Opus synthesis,
  debate rounds, audit, `validate_plan` (`:99`), split offer, confirm card. Output `_PLAN` (`schemas.py:147-170`)
  is read by implement, spec_tests, review, ship, mergegate, heal, questions, plan_interfaces.
- Implement: Haiku units in dependency order behind a test-first `spec_tests` stage; spec_tests is skipped
  only when the plan sets `untestable_reason` (`spec_tests.py:283`).
- Splitting tickets already exists: `plan.split_over_units` and `plan_split_step.py`.

## Contract every new stage module must meet

- Return `StageResult("done" | "needs_human")` or raise `FlowStop(cls, reason)`.
- Re-entrant: keep progress in `ctx.flow.set_data(stage, ...)`, resume on `phase == "done"`.
- Ask only through `questions.resolve(ctx, stage, qs, repair=...)` with `schemas.QUESTION` cards; resume with
  `open_batch` / `take_answers` after a park.
- Model calls only through `heal.call` / `heal.write_call` with a `CallSpec` whose role is in `config.MODELS`
  and `schemas.BY_ROLE`.
- Write the step record with `record.write_step_record`, journal with `record.journal`.
- A plan replacement writes `data.plan = {"phase": "done", "plan": <_PLAN>}` and passes `validate_plan`.
- An implement replacement keeps protected paths and allow-lists, commits through the driver, leaves
  `data.implement` with a phase.

## Tickets

Three layers. Layer A is the seam: nothing experimental runs well without it. Layer B makes the current
stages tunable and observable, so most experiments need no new module. Layer C adds the new modules.

Order: E1 alone first. Then E2-E8 in parallel (E2 before E3). Then E9-E11. E12 last.

### Layer A: the seam

#### E1. Stage map and skip list
- `flow.yaml` gains `stages:` (stage name -> module name) and `skip:` (stage names). Add both to `_TOP_KEYS`
  in `repoconfig.py`; `doctor` reports them.
- **Security rule:** a module value must be in an allow-list under `scripts.flow3.steps.` declared beside
  `STAGE_MODULES`; any other import path is refused, so a `flow.yaml` can never run arbitrary code. Both keys
  are trust-widening: the in-repo `.claude/flow.yaml` cannot set them.
- `stages._load` resolves `ctx.cfg.stages[name]` before `STAGE_MODULES`.
- Replace `_NEXT` (`driver.py:14-20`) with `types.STAGES` minus `skip`. Only optional stages may be skipped
  (`spec_tests`, and `tests_after` from E10); doctor refuses skipping worktree, plan, implement, review, ship, merge.
- Add stage name `tests_after` between implement and review, skipped by default (no behaviour change).
- Every step record and the flow state carry `module:` for the stage that ran.
- Tests: driver, engine, repoconfig/doctor, in-repo trust, fake stages; allow-list refusal, skip refusal.
- Docs: `docs/v3/PLAN.md` §7/§9, `USING.md`, `INTERFACES.md`; fix the drift at `PLAN.md:378`.

#### E2. Per-run config overlay and arm label
- `python3 -m scripts.flow3 run <repo> <issue> --config <overlay.yaml> --arm <label>`. The overlay merges over the
  repo's flow.yaml with the same validation; trust-widening keys are allowed because the overlay is outside the repo.
- The resolved config (full, after merge), its hash, the overlay path and the arm label are written to the flow
  state and shown by `status`. Resume reuses the stored resolved config; a changed overlay on resume is refused.

#### E3. Arm runs: the same ticket more than once
- Today one issue has one flow (`state.py:181-191`), one branch `flow3/<issue>-<slug>`. An arm run gets its own
  flow dir (`<issue>-<slug>@<arm>`), worktree and branch (`flow3/<issue>-<slug>-<arm>`), so two arms of one
  ticket run side by side from the same base sha (`--base-sha` pins it for both).
- Arm runs never merge: they stop after review (or after `tests_after`), keep the worktree, and the merge
  command refuses an arm flow. Ship is skipped. Picking the winner and shipping it is a human step.
- Tower and `status` show the arm label.

### Layer B: tune and observe the current stages

#### E4. `stage_options` framework plus review options
- `stage_options:` in flow.yaml, validated per stage, shown by doctor, recorded with the resolved config.
- First options: `review.max_rounds` (default `MAX_REVIEW_ROUNDS`), `review.light_path` (on/off, threshold),
  `review.carl` (`last` | `off`).

#### E5. Plan seat controls for the current plan stage
- `stage_options.plan`: `always` (default `[north star nick]`), `never`, `extra_fixed` (e.g. Scope Creep Steve, the two-years-out seat),
  `carl` (`last` | `parallel` | `off`), `selector_count` (default 3-7), `debate_rounds` (on/off: rebuttal and
  stance rounds). Replaces the hardcoded `ALWAYS_SEATED` and Carl rules in `steps/plan.py:40-44,259-360`.
- Lets the Nick, Carl and Steve experiments run on the existing stage, without `plan_askers`.

#### E6. One-line viewpoints and a persona-text toggle
- Add `viewpoint:` (one sentence, at most about 25 words) to every plan- and review-context entry in
  `reviewers/index.yaml`, Scope Creep Steve's viewpoint is the two-years-out angle (no new persona). Test: present, one line, under the limit.
- `stage_options.plan.persona` and `stage_options.review.persona`: `prose` (default) | `oneline`.
  `common.persona_text` returns the viewpoint line in `oneline` mode. The selector still reads `useWhen`.

#### E7. Exact model IDs recorded, and version pinning
- The runner records the alias only (`runner.py:473,524,563`). Parse the exact model ID(s) from the CLI JSON
  output and store them on every `call` event and step record.
- `models:` accepts a full model ID as well as an alias (`repoconfig._MODELS` today accepts aliases only), so an
  arm can pin a model version and a model upgrade is visible in the records.

#### E8. Severity anchors and an offline regrade
- A short anchoring file (two or three worked examples per severity) used by the triage prompt.
- `python3 -m scripts.flow3 regrade <flow>`: one fixed grader call per review finding, using the anchors, writes
  `regraded_severity` beside the original. Read-only for the flow; used by the A/B report so arms that ran on
  different models compare on one scale.

#### E9. Answered-card export
- `python3 -m scripts.flow3 cards export [--repo R] [--since D] --out <path>`: every answered card as JSONL
  (ticket title and body, question, options, recommendation, the owner's answer, answer kind: picked /
  corrected / free text, stage, arm). Input for the fake-human replay and the guess-correction experiments.
- Writes only where asked; refuses a path inside a repo with a remote, since answers are private.

### Layer C: new modules

#### E10. `tests_after` stage module
- After implement, a separate session writes regression tests for the behaviour the plan settled. It may add
  tests only; edits go through the existing test-change approval path. Runs the new tests and the fast check.
- `stage_options.tests_after.mutation: true` runs the testctl mutation runner on the code the new tests target
  and records tests that cannot fail.
- Used with `skip: [spec_tests]`.

#### E11. `implement_single` stage module
- One implementer session builds the whole plan. Model from `stage_options.implement_single.model` (default
  `haiku`). Optional `correct_with` (e.g. `sonnet`): a second session reads the plan and the diff and fixes
  mismatches before review. Keeps protected paths, driver commits and the fast check with the fixer.

#### E12. `plan_askers` stage module
- Router picks five viewpoints (Nick and Steve always, settable per run); each asker gets only its
  viewpoint line and asks questions only, blind and in parallel; optional gap seat after; merge and dedupe; owner
  answers through `questions.resolve`; then a guesses-and-names card (each guess with its reason and the
  assumption it rests on; every invented name); then the existing synthesis, audit, `validate_plan`, split tail,
  shared with `plan.py`, not copied.
- New roles `plan_asker`, `plan_gap`, `plan_guesses`.
- Needs a human or `/expert-plan` pass on its prompts before building.

#### E13. A/B report and the run-it-yourself guide
- `python3 -m scripts.flow3 ab <flow-a> <flow-b> [...]`: per arm, the resolved config hash, stage-to-module map,
  exact model IDs, cost, wall time, owner cards and minutes, plan questions and corrections, review findings by
  original and regraded severity, needs-you split intent/code, fix rounds, check result, hollow tests.
- `docs/experiments/README.md`: how to run an experiment against your own repo with good ADRs (overlay files,
  `--arm`, the report). Repo-neutral: no private project names.

## Which experiment each ticket unblocks

| Experiment | Needs |
|---|---|
| R3 Nick on real ADRs, R4 Carl in his seat, R5 Steve's seat | E1-E3, E5, E13 |
| R6 ticket size | E2, E3, E13 |
| R7 single Haiku vs Sonnet vs Opus builder | E1-E3, E7, E11, E13 |
| R8 tests after vs spec first | E1-E3, E10, E13 |
| R9/R10 one-liner vs prose, model drift | E2, E3, E6, E7, E8, E13 |
| R1 guesses with the real owner | E12 (or E5 plus a guesses card), E9 |
| R11 fake-human check | E9 |
| R2 does better planning move intent out of review | E8, E13 |

## Using /cowboy-coder for these

Suitable: E1, E2, E3, E4, E6, E7, E8, E9, E10, E11, E13. Each has a clear contract, named files and a check.
Run E1 alone first. E5 is mostly mechanical but touches the plan stage's seating rules; review its diff closely.
Not suitable without a human pass: E12 (its value is in the prompts).

Cowboy never pushes or opens PRs: each result is shipped with `/shipit` and merged through the queue, with review.
