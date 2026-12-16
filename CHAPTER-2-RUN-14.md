# Chapter 2, run 14 (B1): builder model against ticket size

Written before any run. Results are added at the end; wrong predictions stay.

## Question

Two things the owner can choose for every piece of work are which model builds it and how finely
it is cut into tickets. Every chapter 2 build so far used a Sonnet builder in one session. This
round asks, with what the client wants held fixed:

1. Does a stronger builder (Opus) land closer to the product than Sonnet, and at what cost?
2. Does cutting the job into five tickets, each built by a fresh session, land closer or further
   than one session building all of it?
3. Do the two interact: does a weaker builder need smaller tickets, or a stronger one need them
   less?

## The instrument

**What every builder is given.** The same three files: `REQUEST.md`, `CONTRACT.md`, and the
`ANSWERS.md` stored in `runs/ch2/0090-s2-panelboth-r1/build` (the questions a five-viewpoint panel
put to the client, the developer's guesses shown to the client, and the client's replies; about
35,000 characters). The asking stage is not rerun, so the builders differ in nothing they know.

**Cells.** Builder model (`sonnet`, `opus`) by ticket size (`one`, `five`).

| Size | What happens |
|---|---|
| `one` | One session builds the whole service, with the prompt the stored build used, word for word. |
| `five` | The job is cut once, by one Opus call, into five tickets (stored in `agent-facing/ch2/signup/b1-five-tickets.json`). Five fresh sessions build them in order on one tree. Each gets the three files and its ticket, is told the earlier tickets are built, and is told to build only its own. The same cut is used for both models and every repeat. |

No builder can ask anything. Sessions are sandboxed to their work folder. Effort is the harness's
pinned setting for each model, the same for both sizes.

**Baseline.** `sonnet`/`one` is the same arm as the stored `panelboth` builds (runs 0090 to 0092:
36, 34 and 35 of 40 decisions matched; 1,969 to 2,232 lines of code; about $0.91 a build session).
It is rerun here on the same day rather than read from store.

**Measures.** Hidden product checks: decisions matched of 40, the 5 default checks, the contract
check. Lines of code and of tests. Cost and seconds of the build sessions. With money left over,
one blind Opus read of each final tree with the stage 2 rubric (four scores of 1 to 5).

## Repeats and money

Cap: $40 of new spend (`BENCH_EXP=B1`). Round 1 is one build of each of the four cells, run at
once. Round 2, a second build of each, runs only if what is left covers it at round 1's prices.
Each session's full spending limit is held against the cap while it runs ($6 `sonnet`/`one`, $12
`opus`/`one`, $2.50 and $5 per ticket session), so the cap cannot be passed. If a cell cannot be
afforded it is recorded as not run; a cell is not shrunk.

Opus is used as a builder here by the owner's approval for this round only. No Opus asking arm, no
Fable.

With one or two builds per cell this is a first reading. Three stored builds of the baseline arm
spread over 34 to 36, so a difference of 2 of 40 or less between cells is noise.

## Predictions

Made on 2026-12-16 before any run, by the runner.

1. **The builder model does not move the fit.** `opus`/`one` matches within 2 of `sonnet`/`one`.
   The record of what the client wants is the same; what is missing from it is missing for both.
2. **Ticket size does not move the fit either.** For each model, `five` matches within 2 of `one`.
3. **No interaction.** Best cell minus worst cell is 3 of 40 or less.
4. **Opus costs 3 to 6 times Sonnet** for the same size.
5. **Five tickets cost 1.5 to 3 times one session** for the same model, because each fresh session
   rereads the files and the tree.
6. **Five tickets take at least 1.5 times as long** in session seconds as one session.
7. **Five-ticket trees are longer:** at least 10% more lines of code than the same model's `one`.
8. **Opus trees are not longer than Sonnet trees** (within 15% either way) and, if the judge
   runs, score at least 1 point higher of 20.
9. **No session ends at its limit or with an error.**

If 1 to 3 hold, the practical reading is that for a job this size, with the wanted product written
down, neither a stronger builder nor finer tickets buys fit, and both cost more.

## Limits known before the run

- One small product (about 2,000 lines), built from nothing. Ticket size here means cutting a
  new build into steps, not cutting a change to a large existing codebase.
- One record of what the client wants, from one stored run. A thinner record might favour a
  stronger builder.
- One cut, made by Opus. A different cut could do better or worse; the cut is not varied.
- One or two builds per cell.
- The hidden checks measure fit to the client's decisions, not how maintainable the code is; the
  judge read is the only measure of that, and it moves by a point between reads.
- The two models run at the harness's pinned effort for each, which may not be the same setting.
