# flow3 experiment bed, wave 2b: plan seat controls, one-line viewpoints, persona-text toggle

Epic tickets E5 and E6 (`~/.claude/plans/flow3-pluggable-stages.md`). Builds on wave 1 (on this branch):
`scripts/flow3/stage_options.py` (`STAGE_OPTION_SPECS`, `option(cfg, stage, name)`). Register every new option
there. With no options set, behaviour must be exactly as today.

## Context

- `scripts/flow3/steps/plan.py` — `ALWAYS_SEATED` (43) and `CARL` (44); `_choose` (257-305: fixed seats, the
  selector call with `fixed=`, three-to-seven picks); `_run_experts` (307); `_run_carl` (349); rebuttal and
  stance rounds (`_prepare_calls` 888 and the code around it); `persona_text` uses at 326, 366, 884, 938.
- `scripts/flow3/steps/review.py` — `persona_text` uses at 343 (reviewer), 391 (`_carl`), 969, 1189;
  `_carl` at 379.
- `scripts/flow3/steps/common.py:58-66` — `reviewers(context)`, `persona_text(entry)`.
- `reviewers/index.yaml` — entries with `name`, `file`, `contexts`, `useWhen`, `triggers`, `route`.
- `prompts/flow3/plan_selector.md` — how the selector is told the count and the fixed seats.

## Implementation steps

1. **Viewpoints.** Add a `viewpoint:` field to every entry in `reviewers/index.yaml` whose `contexts` include
   `plan` or `review`: one sentence, at most 25 words, naming the angle that seat looks from (read each persona
   file to write it; do not invent angles the persona does not have). Scope Creep Steve is the "future seat":
   his viewpoint must be the two-year angle, for example "Two years out: what will this need to support, what is
   cheap to build in now but expensive later, and which choice here closes a door?" Do not create a new persona.
   Test (new suite `tests/test_reviewer_viewpoints.py`): every plan/review entry has a one-line viewpoint of at
   most 25 words.
2. **Persona toggle.** `common.persona_text(entry, mode="prose")`: `mode="oneline"` returns
   `"<name>: <viewpoint>"`. Register `plan.persona` and `review.persona` (`"prose" | "oneline"`, default `prose`)
   and pass the option at every call site listed above.
3. **Plan seat options** (register under `plan`):
   - `always: list[str]` default `["North Star Nick"]` — seated before the selector's picks (replaces the
     `ALWAYS_SEATED` constant; match names case-insensitively against the index; unknown name = config error at
     doctor time if possible, else a recorded stop with a clear message).
   - `never: list[str]` default `[]` — removed from the selector's candidates.
   - `carl: "last" | "parallel" | "off"` default `last`. `parallel` runs Carl as one more isolated expert (no
     access to the others' advice; use the plain expert prompt); `off` skips him.
   - `selector_min: int` default 3, `selector_max: int` default 7 — passed to the selector prompt instead of the
     hardcoded three-to-seven text.
   - `debate: bool` default true — false skips the rebuttal and stance rounds (questions go straight to the
     owner as the synthesis produced them). Find the single place the rounds are entered and gate it there.
4. **Review seat options** (register under `review`): `carl: "last" | "off"` default `last` — `off` skips `_carl`.
   (If wave 1 already registered `review.carl`, reuse it.)
5. **Record the seating.** The plan step record lists the seats with how each got there (`always`, `selector`,
   `carl`) and the persona mode. It already lists seats; extend, don't duplicate.
6. **Docs.** `docs/v3/USING.md` "Running experiments": the new options, one overlay example that seats Scope
   Creep Steve always (`always: [North Star Nick, Scope Creep Steve]`), Carl parallel and personas oneline.

## Tests

- plan: default options give today's seating (snapshot an existing fake-provider test); `always` adds a seat;
  `never` removes a candidate; carl last/parallel/off; `debate: false` skips rounds; oneline mode puts the
  viewpoint line in the expert prompt and not the persona file text.
- review: oneline mode in reviewer prompt; `carl: off` skips Carl.
- viewpoints suite as in step 1.

## Verification

Run the check command in your instructions (minimum check) until green. Not the full suite.

## Done when

Every option works through a `--config` overlay, defaults are unchanged, and every plan/review persona has a
viewpoint line.

## Open questions

None


## Impact map (written before the build; check it against the code)

# Impact map: flow3 experiment bed, wave 2b

## 1. Files to change

**`scripts/flow3/stage_options.py`**
- Add a `plan` stage to `STAGE_OPTION_SPECS` with `always` (list, default `["North Star Nick"]`), `never` (list, `[]`), `carl` (str, `"last"`), `selector_min` (int, 3), `selector_max` (int, 7), `debate` (bool, True) and `persona` (str, `"prose"`).
- Add `review.persona` (str, `"prose"`) and `review.carl` (str, `"last"`). Wave 1 registered only `review.max_rounds` and `review.light_path`, so `review.carl` does not exist yet.
- `OptionSpec` and `_check` have no way to limit a value to a fixed set. `_check` for `str` accepts any non-empty string. Add a `choices: Optional[Tuple[str, ...]]` field and check it in `_check`. Without it, `carl: paralel` is accepted and silently behaves as some other mode.
- `_check` for `list` accepts any scalars. `always` and `never` need strings only.
- `resolve` checks each option alone. It needs a cross-check for `selector_min <= selector_max`, and for a name that appears in both `always` and `never`.
- Ranges: `selector_max` interacts with `plan.MAX_REBUTTAL_CALLS` (see step 3 below). Give it an explicit range.
- The module docstring says "Pure: no I/O". Do not check names against the reviewer index here.

**`scripts/flow3/steps/common.py`**
- `persona_text(entry)` (line 65) becomes `persona_text(entry, mode="prose")`. For `"oneline"` it returns `"%s: %s" % (entry["name"], entry["viewpoint"])` and does not read the persona file. Decide what happens when `viewpoint` is missing: fall back to prose, or raise.
- Type `mode` as a `Literal` so mypy covers it (`scripts/flow3/` is in `mypy.ini`).

**`scripts/flow3/steps/plan.py`**
- Lines 1–21 (module docstring): "three to seven" and "North Star Nick always sits".
- Line 43, `ALWAYS_SEATED`: remove it as a seating rule. Keep a `NICK` constant, because `_run_experts` (316, 329) uses the name to decide whether to run the north-star scouts and pass `nick_extra`. That decision is about Nick himself, not about the `always` list.
- `_choose` (257–305):
  - `fixed` comes from `always`, matched case-insensitively against `by_lower`. An unknown name raises `FlowStop` with a clear message.
  - `rest` excludes the `always` names, the `never` names and `CARL`.
  - The `always` text passed to the selector (276) adds Carl unconditionally today. It should add him only when `carl == "last"`. With `parallel` he sits from the start.
  - `min_more`/`max_more` (279), the ceiling check (288), the floor loop (292–299) and the floor reason text (299) use `selector_min`/`selector_max` instead of `MIN_EXPERTS`/`MAX_EXPERTS`.
  - Carl's seat (300–302) depends on the mode:
    - `last`: unchanged.
    - `parallel`: Carl goes into the returned `chosen` list, so `_run_experts` runs him with `plan_expert`.
    - `off`: no seat.
  - Each seat records how it got there, and the seating dict records the persona mode.
- `_run_experts` (307): line 326 passes the persona mode. Line 316 and line 329 test against `NICK`, not the `always` list.
- `_run_carl` (349): when `carl != "last"`, mark `carl_done` and return. For `parallel`, his advice is already in `d["advice"]` from `_run_experts`. Line 366 passes the persona mode.
- `_stance_prompt` (884) and `_prepare_calls` (938) pass the persona mode.
- `run` (1711): `qs = _deliberate(ctx, d, qs, inp)` is the single place where the rebuttal round and the stance pass are entered. Gate it on `debate` there.
- `MAX_REBUTTAL_CALLS` (51) is `(MAX_EXPERTS + 2) * MAX_QUESTION_ROUNDS`, computed at import time.
- `_seating_lines` (1393–1407): the `by` label map at 1404 needs the new labels. Add a persona-mode line.
- `_rebuttal_text` (1522) prints "No question was split; no rebuttal calls." It should say debate was off when `debate` is false. `_finish` (1581) calls it.

**`scripts/flow3/steps/review.py`**
- The persona mode reaches four sites through `stage_options.flow_option(ctx.flow, ctx.cfg, STAGE, "persona")`:
  - line 344 in `_promote`
  - line 392 in `_carl`
  - line 970 in `_stance_prompt`
  - line 1190 in the rebuttal prompt builder
- `run` (1632–1635): when `carl == "off"`, skip `_carl`, write `cur["carl"] = {"ran": False, "disputed": 0}` so a resume does not re-enter, and do not append `CARL + CARL_AFTER_SUFFIX` to `cur["promoted"]`.

**`reviewers/index.yaml`**
- Add `viewpoint:` to 24 entries: every entry whose `contexts` has a `plan` or `review` key. That includes named-only contexts: Eric Evans, Business Beth, Penny Pincher, Data Scientist Dana and Fact-Check Fiona all count, because the test checks key membership.
- Scope Creep Steve gets the two-year angle.
- Each of the 24 persona files has to be read to write its line.

**`prompts/flow3/plan_selector.md`**
- It already uses `{{min_more}}`, `{{max_more}}` and `{{fixed}}`, so only the values change.
- Check the wording of line 15, "`{{fixed}}` always sit", against a `fixed` that may now be "(nobody)" or omit Carl.

**`prompts/flow3/plan_expert.md`** (and the other templates under `{{persona}}`)
- The heading "## Your persona" sits above what is now a single line in `oneline` mode. This is optional wording, but `plan_expert.md:10` is where it shows.

**`docs/v3/USING.md`**
- "Running experiments": the "Today:" list at lines 724–725 gets the new options.
- Add a second overlay example next to the existing one at 743–754: `always: [North Star Nick, Scope Creep Steve]`, `carl: parallel`, and `persona: oneline` under both `plan` and `review`.

**`docs/v3/INTERFACES.md`**
- Line 541: the `persona_text` signature.
- Lines 458–466: the `stage_options.py` section (new specs, `choices`).

**New file: `tests/test_reviewer_viewpoints.py`**
- It must `import _test_harness` first; `tests/test_suites_import_harness.py` enforces this.

## 2. Callers and consumers elsewhere

- **`scripts/flow3/repoconfig.py`**
  - `parse` (461–480) calls `stage_options.resolve`. The new validation and the cross-checks surface here as `ConfigError`.
  - `experiment_lines` (732–747) prints non-default options through `_as_text` (553–560). `_as_text` formats a tuple but not a list, so `always` prints as `['North Star Nick', 'Scope Creep Steve']`. Add a `list` branch.
  - `doctor` (1171, which calls `experiment_lines` at 1205) is where the "unknown name at doctor time" check fits. Add a check of `always`/`never` names against `common.reviewers("plan")`, either in `experiment_lines` or in a sibling called from `doctor`.
  - `repoconfig.render` (line 1001), the init template, mentions `stage_options:`. Its text is checked by the experiment-bed C8 test.
- **`scripts/flow3/cli.py:1005`** stores `{k: dict(v) for k, v in cfg.stage_options.items()}` into flow state. Lists are copied shallowly and stored as JSON lists, which is fine. A new `plan` key now appears in every flow's stored `stage_options`.
- **`scripts/flow3/stage_options.flow_option`** must be the reader in `plan.py` too, as `review.py` 1615–1616 already does. Plain `option()` would ignore the options the flow started with.
- **`scripts/flow3/engine.py:667`** reads stored `stage_options` for `review.max_rounds` only. It is not affected, but it is the pattern to copy.
- **`scripts/flow3/steps/review.py` `_stance_seats` (931)** builds the stance roster from `cur["promoted"]`. This is why Carl must not be appended when `carl: off`.
- **`scripts/flow3/steps/review.py` `_stances` (984) and `_rebuttal` (1233)** look up entries through `common.reviewers("review")`. The persona mode is applied through `_stance_prompt` and the rebuttal prompt builder.
- **`scripts/flow3/steps/plan.py` `_prepare_calls` (914)** uses `callers = list(d["chosen"])` in stances mode. In `parallel` mode Carl is in `chosen` from the start; in `off` mode he never is.
- **`scripts/flow3/steps/plan.py` `_preface` (1413) and `_finish` (1573)** are the two readers of `_seating_lines`. The seating record reaches the human's cards through `_preface`, and the step record through `_finish`.
- **`scripts/flow3/steps/plan.py` `_settle` → `repair` (535)** writes `d["rebuttal"]` only when `orig.get("panel")` is set. This is safe when debate is off, provided `panel` is stripped (see step 1 below).
- **Other readers of `reviewers/index.yaml` that must accept the new key:**
  - `scripts/reviewer-selection-audit.py` `load_reviewer_index` (511) picks out named keys, so it tolerates `viewpoint`.
  - `scripts/route-score.py` (226) is strict only inside `route:`, so a top-level `viewpoint` is fine.
  - `scripts/reviewer-yield.py` reads `name` and `file` only.
  - `tests/test_reviewer_contexts.py` needs checking for an allowed-keys assertion on entries.
- **`plan_askers`**, the alternative plan module in `stages.MODULE_ALLOWLIST` (`scripts.flow3.steps.plan_askers`), may import `plan._choose` or `ALWAYS_SEATED`. Grep it before you delete the constant.

## 3. Existing tests that could break

- **`tests/test_flow3_rebuttal_paths.py:286`** patches `(common, "persona_text", lambda e: "persona")`. Once `_prepare_calls` passes a `mode=` keyword, the lambda raises `TypeError`. The `try` at `plan.py:930` turns that into `ABSENT_PROMPT`, so rounds silently record every expert as absent and assertions fail far from the cause. Change the stub to `lambda e, mode="prose": ...`, or pass mode positionally everywhere.
- **`tests/test_flow3_plan.py:250–259`** asserts `[x["by"] for x in seats] == ["driver", "selector", "driver", "driver", "driver"]`, and that `"floor"` appears in `seats[2]["why"]`. Renaming `by` values to `always`/`carl` breaks it. Add a new field, such as `via`, rather than repurposing `by`, or update this as the default-seating snapshot.
- **`tests/test_flow3_plan.py:262–267`** expects seven domain experts plus Nick and Carl (`len(chosen) == 9`, 8 `plan_expert` calls, 1 `plan_carl`). The defaults for `selector_max` and `carl` must keep this exact.
- **`tests/test_flow3_plan.py:892–893`** calls `plan._seating_lines` with old dicts that have an `impact`/`stakes` key and `seats: []`. `_seating_lines` must not require the new persona-mode or `via` keys.
- **`tests/test_flow3_plan.py:918–940`** (stance pass): the roster is `SEAT_NAMES = [NICK] + PICKED + [CARL]`, and Carl's stance call is labelled `"stances:" + CARL`. Default `carl: last` must keep Carl appended to `chosen` by `_run_carl`.
- **`tests/test_flow3_plan_rebuttal.py`**
  - Line 99 sets `plan.MIN_EXPERTS = 2`. If `_choose` reads `selector_min` from options, this monkeypatch no longer lowers the floor, and every scripted run gets an extra floor-filled expert with no scripted reply. Either keep the option default sourced from the module constant at call time, or have these tests set `stage_options` on the ctx config.
  - Line 100 sets `plan.CARL = "(not seated in this file)"` to switch Carl off. This only works while `CARL` stays a module-level name read at call time. Do not capture it in an option default or a closure.
  - Lines 466–488 monkeypatch `plan.MAX_EXPERTS` and `MAX_REBUTTAL_CALLS`; same issue.
  - Line 233 asserts `plan.MAX_REBUTTAL_CALLS == (plan.MAX_EXPERTS + 2) * plan.MAX_QUESTION_ROUNDS`. It breaks if the cap's formula changes.
- **`tests/test_flow3_north_star_plan.py` (146, 256), `tests/test_flow3_integration.py:194`, `tests/test_flow3_plan_split_step.py:139`** script a fixed sequence of selector, expert and scout replies. They break if default seating changes order or count, or if the Nick scouts stop running because the `NICK` check moved onto the `always` list.
- **`tests/test_flow3_review.py:180` and `tests/test_flow3_review_rebuttal.py`** (81, 739–742, 828–848):
  - Line 742 asserts `common.persona_text(bob_entry) in bob_prompt`. This holds under prose.
  - Line 81 builds `promoted` with `CARL + review.CARL_AFTER_SUFFIX`, and lines 837–848 patch `common.reviewers` to drop Carl. The `carl: last` path must keep appending the suffix exactly as now.
- **`tests/test_flow3_codepin.py:83–94`** writes a fake index with an entry that has no `name` or `viewpoint`, then calls `common.persona_text(entries[0])`. The prose default must not touch `entry["name"]`.
- **`tests/test_flow3_experiment_bed.py`**
  - C1 (94): `cfg.stage_options == stage_options.defaults()` still holds.
  - C4 (129–130): the unknown-stage refusal test uses `ship`. It still passes as long as nobody registers `ship`.
  - C7 (159–161): doctor's `note stage_options:` line. It must not now print a line for a default `plan` block.
  - C8 (171–172): the init template text.
- **`tests/test_invariants.py` and `tests/test_reviewer_contexts.py`** parse `reviewers/index.yaml`. They break if either asserts a closed set of entry keys, so check before adding `viewpoint`.
- **`tests/test_suites_import_harness.py`** fails if the new viewpoints suite does not import `_test_harness` first.

## 4. The three steps most likely to go wrong

1. **The `debate: false` gate at `plan.py:1711`.** Skipping `_deliberate` entirely also skips its `card.pop("panel", None)` (line 1301). That pop strips the driver-owned `panel` field from model-written cards. Without it, a model-supplied `panel: true` reaches `_settle`'s `repair` (530–535), which then calls `_store_final(d["rebuttal"], ...)`. `d["rebuttal"]` was never created, so the repair raises `KeyError`. When debate is off, still strip driver fields, for example `[questions.strip_driver_fields(q) for q in qs]` or the same `pop`.
   - Gate only at 1711, not inside `_prepare_calls` or `_run_round`, so a resumed flow with a pending round from before is not half-run.
   - The audit path (`_audit_items`) never debated, so leave it alone.
   - Use `flow_option`, so a flow started with debate on stays on after a resume.

2. **Carl's three modes in plan and review.**
   - Plan, `parallel`: Carl must be in `chosen` before `_run_experts`, use the plain `plan_expert` prompt (no `_advice_text`), and `_run_carl` must not also run him. It currently runs whenever `name not in d["advice"]` fails, and it appends him to `chosen` a second time when he isn't there. Set `carl_done` up front.
   - Plan, `off`: he must stay out of `rest` (`_choose` 271) as well as out of `fixed`, or the selector can seat him as an ordinary expert. Also drop him from the `always` text given to the selector (276).
   - Review, `off`: also leave `CARL + CARL_AFTER_SUFFIX` out of `cur["promoted"]`, or `_stance_seats` gives him a stance call anyway. Still write `cur["carl"]` so the `"carl" not in cur` check at 1632 does not re-run on resume.

3. **Replacing `ALWAYS_SEATED` and the hardcoded expert counts without breaking defaults and test monkeypatches.**
   - `ALWAYS_SEATED` is used for two jobs: who sits (267, 271) and whether to run the north-star scouts and pass `nick_extra` (316, 329). Only the first moves to `always`. With `always: [Scope Creep Steve]` and Nick picked by the selector, Nick must still get his scouts.
   - Match names case-insensitively, but store the canonical `by_lower` spelling in `chosen`. `_run_experts` looks up `entries[name]` by exact name (309), and so does `_prepare_calls` (907, 922). A lowercased name lands in `ABSENT_ROSTER` or raises `KeyError`.
   - Replace `MIN_EXPERTS`/`MAX_EXPERTS` at all four sites (279, 288, 292–294, 299), not just the prompt values.
   - Keep `MAX_REBUTTAL_CALLS` consistent. Either cap `selector_max` at 7 in the spec range, or compute the cap from the actual roster. Otherwise a larger `always` list or a higher `selector_max` makes later experts hit `ABSENT_CAP` silently.
   - Defaults must still respect the `plan.MIN_EXPERTS`/`plan.CARL` monkeypatches in `tests/test_flow3_plan_rebuttal.py` (see section 3).
