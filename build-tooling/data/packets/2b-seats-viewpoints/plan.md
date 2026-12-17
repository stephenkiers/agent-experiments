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
