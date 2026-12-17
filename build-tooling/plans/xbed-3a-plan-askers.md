# flow3 experiment bed, wave 3a: `plan_askers` stage module

Epic ticket E12 (`~/.claude/plans/flow3-pluggable-stages.md`). Builds on waves 1 and 2 (on this branch):
`stage_options` (`scripts/flow3/stage_options.py`), `stages.MODULE_ALLOWLIST` already allows
`scripts.flow3.steps.plan_askers` for the `plan` stage, `common.persona_text(entry, mode)` with
`mode="oneline"` returning `"<name>: <viewpoint>"`, `viewpoint:` lines in `reviewers/index.yaml`, plan seat
options (`plan.always`, `plan.never`, `plan.carl`).

Selected with `stages: {plan: scripts.flow3.steps.plan_askers}`. The default plan stage is untouched.

## Why this shape (evidence from a planning experiment; keep the design as stated)

- What helps a plan is independent viewpoints asking questions before any draft exists. A draft that others then
  critique was the worst shape tested.
- One line per viewpoint did as well as a full persona; choosing viewpoints that fit the ticket mattered.
- The biggest gain came after the questions: showing the owner the builder's own unstated choices (each with a
  reason) and every name it will invent, so the owner can correct them. Bare questions did less.

## Context

- `scripts/flow3/steps/plan.py` — `_inputs` (213), `_choose` (257, the selector), `_first_synthesis` (433),
  `_settle` (504, how questions become owner cards), auditor, `validate_plan` (99), split offer
  (`steps/plan_split_step.py`), confirm card. Reuse these by import; if a function is private and needed,
  move it to a shared module (`steps/plan_common.py`) and import it from both, without behaviour change.
- `scripts/flow3/questions.py` — `resolve`; `schemas.QUESTION`.
- `scripts/flow3/north_star.py` — Nick's scouts (adr/docs/in-flight), used by the current plan stage for Nick.
- `prompts/flow3/plan_selector.md`, `plan_expert.md`, `plan_synthesis*.md`.

## Implementation steps

1. **Seats.** Reuse the selector to pick viewpoints. Option `plan_askers.seats: int` (default 5) is the total
   asker count including always-seated ones. Always seated: `plan.always` (from wave 2b; default Nick). Nick keeps
   his scouts' material as extra input, exactly as the current stage gives it to him. `plan.never` applies.
2. **Askers.** One call per seat, in parallel, blind to each other. Role `plan_asker` (add to `config.MODELS`,
   default `sonnet`; schema: `{questions: [{question, why, options?: [str]}]}` with at most
   `plan_askers.max_questions` (default 6) per seat). Prompt `prompts/flow3/plan_asker.md`:

   > You are one of several people reviewing a ticket before anyone plans it. Your angle: {viewpoint}.
   > Read the ticket and the code map. Ask the owner the questions whose answers would most change what gets
   > built, from your angle only. Ask, do not advise; do not propose a plan. Skip anything the ticket already
   > answers or that you can find in the code — look it up instead. For each question, say in one sentence why
   > the answer matters, and give the likely options when there are a few. At most {limit} questions.

   The persona text is the one line (`persona_text(entry, "oneline")`), never the persona file.
3. **Gap seat** (option `plan_askers.gap_seat: bool`, default true; it is Carl's seat — skip when `plan.carl` is
   `off`): one call after the askers, role `plan_gap` (default `opus`), sees all questions, asks only what is
   missing (same schema, at most 4). Prompt: "Here are the questions others asked. What important question did
   nobody ask? Look for something different from what they looked at. Ask only those."
4. **Merge.** One call, role `plan_question_merge` (default `sonnet`), dedupes and orders the questions (most
   plan-changing first), keeps who asked each, at most `plan_askers.max_cards` (default 12). Each becomes a
   `schemas.QUESTION` card with the asker names shown; send through `questions.resolve`. Re-entrant: store the
   merged set and answers in flow data before parking.
5. **Guesses and names card.** After answers, one call, role `plan_guesses` (default `opus`), schema
   `{guesses: [{situation, choice, reason, assumption}], names: [{kind, name, form}]}`. Prompt
   `prompts/flow3/plan_guesses.md`:

   > You are about to plan this change. Below are the ticket, the code map, and the owner's answers.
   > List the choices you are making yourself that the owner has not stated: what happens in the awkward cases,
   > what people see, what is refused and how, how it is set up and run. Name the situation in each. For each,
   > give your choice, one sentence of reason, and the assumption it rests on. Do not repeat anything the owner
   > already said. At most {guess_limit}, the ones the owner is most likely to correct first.
   > Then list every name and shape you will invent that others will depend on: settings (where they live,
   > exact name, values, default), commands or endpoints not in the ticket, file and module names, fields of
   > outputs the ticket leaves open, the shape of errors. One per line with the actual name. At most {name_limit}.

   Defaults `guess_limit` 10, `name_limit` 12 (options). Present as cards: ONE card per guess (options: "Fine"
   (recommended) / "Change it" with free text) and ONE card for all names together (a list; options "All fine" /
   "Change some" with free text). Send through `questions.resolve`; re-entrant.
6. **Write the plan.** Feed ticket + answers + corrected guesses + names into the existing synthesis →
   auditor → `validate_plan` → split offer → confirm tail, reused from plan.py. The synthesis prompt gets the
   answers and guesses as settled decisions; the plan's existing question channel stays available for the
   synthesis to raise anything still open.
7. **Record**: seats and how chosen, questions per seat, gap questions, merged cards, guesses and names with
   what the owner changed (count corrections: the experiment measures this), cost per call; store counts in
   `ctx.flow.set_data("plan_askers", {...})`.
8. **Docs**: `docs/v3/USING.md` "Running experiments": what the module does, options, overlay example.

## Tests

New suite `tests/test_flow3_plan_askers.py` (import `_test_harness` first), fake provider: seats = always +
selector picks up to `seats`; askers get only the viewpoint line; gap seat on/off and off when `plan.carl: off`;
merge capped; park and resume at the question cards and at the guesses card without repeating calls; corrections
counted; final plan passes `validate_plan`; default plan module unchanged.

## Verification

Run the check command in your instructions (minimum check) until green. Not the full suite.

## Done when

Selecting `plan_askers` produces a valid plan through blind one-line askers, a gap seat, merged owner cards,
and a guesses-and-names card, with corrections recorded.

## Open questions

None
