# The evidence so far

One page that collects every chapter 2 measurement, what each one tested, and how far it can be
trusted. Tables are copied from `runs/ch2/SUMMARY.md`, which is rebuilt from the run folders;
if the two ever disagree, the run folders are right.

Last updated after run 0089. Total spent on chapter 2: $114.76 (the run folders record $108.24;
the rest is steps that stopped at a spending cap before writing a record).

## The question

A person wants a specific product and has only said part of it. An agent builds from what it knows.
How close does the build land to the product the person wanted, and what moves it closer?

Chapter 1 asked a different question (does a heavier process make an app cheaper to change) and
could not answer it: a single agent did not break on a well-specified app. See `CHAPTER-1.md`. That
result is why chapter 2 hides the specification.

## The instrument

- **The product.** A small trip sign-up service. Its owner's wishes are written down as 45 decisions
  in `hidden/ch2/`. Five are what any competent developer would do anyway (defaults). The other 40
  are the score.
- **The request.** A few sentences. It states almost none of the 40.
- **The client.** A model (Opus) that holds the 45 decisions and answers questions as the person
  would: only what was asked, never volunteering. A second model marks each exchange for which
  decisions it revealed.
- **The builder.** Sonnet, in a sandbox that can read only its build folder, with no web access. Its
  instructions are the same in every arm; only what it knows differs.
- **The score.** Hidden behaviour checks, one per decision, run against the finished service. No arm
  sees a check or a check result. A separate blind judge (Opus) scores the code's quality.
- **An arm** is one way of working. Each arm was built three times.
- **Two anchors.** `floor`: the builder gets the request and may not ask. `ceiling`: the builder is
  handed the 45 decisions in writing.

## Result 1: when the destination is written down, the agent builds it

| Arm | What the builder knew | Matched of 40 |
|---|---|---|
| `floor` | The request only | 11, 10, 11 (10.7) |
| `ceiling` | The full decision record | 40, 40, 40 (40.0) |

Building is not the hard part. Everything below is about the 29 decisions between these two.

## Result 2: asking gets to about 28 of 40 and stops

| Arm | Change | Matched of 40 |
|---|---|---|
| `one` | One asker, 36 questions | 22, 22, 21 (21.7) |
| `while` | No questions first; may ask at any point while building (31 to 34 asked) | 23, 23, 22 (22.7) |
| `checklist` | One asker working from a checklist of topics, 37 questions | 24, 25, 22 (23.7) |
| `five` | Five askers, no assigned viewpoints, 51 questions | 24, 24, 24 (24.0) |
| `follow` | `one` plus a follow-up round of at most 15 (6 to 8 asked) | 25, 24, 24 (24.3) |
| `one55` | One asker, 55 questions | 25, 27, 26 (26.0) |
| `panel` | Five askers, each with a viewpoint, 55 questions | 27, 28, 28 (27.7) |

- More questions help. Viewpoints help a little more at the same number of questions (27.7 against
  26.0).
- In the first 20 questions, no arm beat one asker (stage 1 table in `runs/ch2/SUMMARY.md`). The
  panel's gain is in the later questions.
- The `panel` arm here is a stand-in: five Sonnet askers with viewpoints. It is not the full
  planning panel from the owner's tooling.

## Result 3: general guidance and self-checking gained little

| Arm | Change from `one` (21.7) | Matched of 40 |
|---|---|---|
| `std` | A one-page standard for how the client wants software built | 25, 22, 24 (23.7) |
| `verify` | After building, the builder checks its work against every answer | 23, 24, 24 (23.7) |

Both are within about two points of the baseline, and neither revealed a decision the asking had
missed. The standards page was prose; nothing executable was given to the builder.

## Result 4: people correct a concrete guess better than they answer questions

| Arm | Change | Matched of 40 |
|---|---|---|
| `draft` | From `one`: the developer writes its plan as numbered statements, including what it decided for itself; the client corrects it | 27, 26, 28 (27.0) |
| `paneldraft` | The same, from `panel` | 26, 28, 28 (27.3) |
| `panelguess` | From `panel`: the developer lists only its own guesses; the client corrects them | 29, 31, 31 (30.3) |
| `panelnames` | `panelguess`, then the developer lists every name it is about to invent (settings, addresses, field names); the client corrects them | 34, 36, 34 (**34.7**) |
| `panelfuture` | `panelguess` plus one round of at most 8 questions about the next two years | 29, 29, 30 (29.3) |

- `draft` gained 5.3 over `one` for the client reading one page. On top of `panel` the full plan
  gained nothing (27.3), but a list of only the guesses gained 2.6.
- `panelnames` is the best arm. The client read about 600 more words and corrected 6 or 7 of 30 to
  36 names. That won three decisions in every build (S1, E7, C10) that `panel` and `panelguess`
  never matched, and two more (S3, E2) in most builds.
- `panelfuture` won the export feature (S4) in all three builds, which no other arm outside
  `ceiling` did. Its total did not rise.

## Result 5: review after the build improved the code, not the fit

| Arm | Change from `panel` (27.7) | Matched of 40 | Judge of 20 | Code lines | Build cost |
|---|---|---|---|---|---|
| `panel` | | 27, 28, 28 (27.7) | 13, 14, 15 | about 1,740 | $1.06 |
| `reviewfix` | A reviewer who has not seen the decisions or checks reports findings; the builder fixes all | 29, 29, 29 (29.0) | 16, 16, 16 | about 3,440 | $4.27 |
| `reviewclient` | The same, but the client rules on each behaviour finding first | 29, 28, 30 (29.0) | not run | about 3,260 | $3.52 |
| `review` | From `floor`: no questions; the client corrects a 50-point description of the finished build | 16, 19, 17 (17.3) | one build only | | $2.65 |

- The reviewer raised 13 or 14 behaviour findings per build. The client called 0 to 4 of them wrong
  and did not care about 9 to 13.
- Showing the findings to the client made no difference to the score (29.0 both ways).
- Review broke no decisions. It roughly doubled the code and cost four times the build.
- Review instead of asking did badly: 17.3, below one asker.

## What is still missed

After `panelnames`, three kinds of miss remain (per-decision table in `runs/ch2/SUMMARY.md`):

1. **Whole features nobody raised.** S2 (swap the sign-in method): matched by no arm but `ceiling`.
   S4 (export and import): only by `panelfuture`.
2. **Behaviour in particular cases.** C3 and C13: matched in one build of three at best, in any
   arm. C2: matched in every build by some simpler arms (`verify`, `follow`, `draft`, `five`) and in
   one of three by `panelnames`, so asking more did not reliably keep it.
3. **Shapes of things the developer invents.** E6 (the wording of a refusal): one build of three.

## How this compares with public showcases

Read from the vendors' own posts by research agents in December 2026. Check the source before
quoting a figure.

| Showcase | Where "what was wanted" came from | Does the agent ask the person? |
|---|---|---|
| Anthropic, C compiler built by parallel agents ([post](https://www.anthropic.com/engineering/building-c-compiler)) | A written goal, existing compiler test suites, and GCC as a known-good reference | Not described |
| Anthropic, long-running application harness ([post](https://www.anthropic.com/engineering/harness-design-long-running-apps)) | A planner agent expands a prompt of 1 to 4 sentences into a specification | Not described |
| OpenAI, a product with no hand-written code ([post](https://openai.com/index/harness-engineering/)) | Engineers' prompts, design documents in the repository, rules enforced by linters and structural tests | "only when judgment is required"; no figures |
| OpenAI, 25-hour Codex run ([post](https://developers.openai.com/blog/run-long-horizon-tasks-with-codex)) | A specification file the author wrote | Not described |
| Cursor, browser built by hundreds of agents ([post](https://cursor.com/blog/scaling-agents)) | A one-line goal | Not described |
| Shopify, storefront renderer rewritten in Rust ([post](https://shopify.engineering/rust)) | The existing renderer: "rendering the same bytes", checked by over 34,000 specs and over a billion live comparisons | Not described |

Each showcase either starts with the destination written down or checkable (the `ceiling` case
here), or lets the agent choose the destination, so no build can be wrong. None measures the
distance between a build and a product a person had in mind and had not fully stated.

Independent measurements relevant to the same gap:

- Agents with details removed from a task, allowed to ask, reached about 80 to 89 per cent of their
  fully specified result ([Ambig-SWE](https://arxiv.org/html/2502.13069v3)).
- Model-run requirements interviews recovered about 74 per cent of known requirements
  ([LLMREI](https://arxiv.org/html/2507.02564v1)).
- Showing people proposed tests to accept or reject made them better at judging generated code
  ([TiCoder](https://arxiv.org/abs/2404.10100)).
- At two companies, about 5 per cent of model review comments about behaviour were accepted
  ([RevMate](https://arxiv.org/html/2411.07091v1)).
- About half of agent patches that passed a benchmark's tests fell below what maintainers would
  merge ([METR](https://metr.org/notes/2026-03-10-many-swe-bench-passing-prs-would-not-be-merged-into-main/)).

No controlled study was found of specification-first development, of demonstrating a build against
specifying it, or of the three kinds of miss listed above.

## How far to trust this

- **One product, one model family, one scripted client.** Nothing here shows the ordering of arms
  holds for another product.
- **Three builds per arm.** A difference of one point in a mean is noise. Differences of four or
  more (`panelnames` over `panelguess`, `draft` over `one`) are outside the spread seen within any arm.
- **The client is a model.** A real person forgets, changes their mind and volunteers things. Two
  of the marker's rulings are disputed and await the owner (run 0006 question 15, run 0009
  question 52).
- **`panelnames` and `panelfuture` were designed after seeing which decisions every arm missed.**
  They show the mechanism can work on this product, not that it carries to another.
- **Incomplete runs.** `review` runs 0075 and 0077 and all three `reviewclient` runs stopped at the
  spending cap after scoring and before the judge. `selfcheck` was designed and not run.
- **Predictions.** The assistant wrote a prediction before each set of runs, in
  `CHAPTER-2-RUN-1.md`. Several were wrong (`paneldraft`, `review`, `panelfuture`, `reviewclient`);
  they are recorded as written.
- **`hidden/` is public.** A future model could have seen it.

## Where things are

| Path | What it holds |
|---|---|
| `CHAPTER-2-PLAN.md` | The design, written before any run |
| `CHAPTER-2-RUN-1.md` | What was frozen, every departure, every prediction and result in order |
| `runs/ch2/SUMMARY.md` | All tables, rebuilt from the run folders |
| `runs/ch2/AFTER.md` | The after-the-build arms, build by build |
| `runs/ch2/NNNN-*/` | One folder per run: questions, answers, marks, the build's scores and cost |
| `harness/ch2/` | The scripts that ran everything |
| `hidden/ch2/` | The decisions and the checks |

## Not yet tested

- `panelnames` and `panelfuture` together.
- Tests first: the asker turns what it learned into concrete cases, the client accepts or corrects
  each, and the builder is given them as tests.
- Code quality given as executable checks, not as a page of prose.
- A second product, to see whether any of this carries.
