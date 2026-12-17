# Chapter 2, run 15 (B2): builder model against a thin record

Written before any run. The design and predictions below are copied unchanged from
`queue/tests/020-B2.md`. Results are added at the end; wrong predictions stay.

# B2: builder model against a thin record

## Question

B1 (`CHAPTER-2-RUN-14.md`) gave Sonnet and Opus the same long record of what the client wants and
every build matched the same 35 of 40 decisions. That shows the record decided the fit; it could
not show whether a stronger builder helps when the builder has to guess. Here the record is thin
or absent. Does Opus land closer than Sonnet then?

## Arms

Product `signup`, one session per build, no questions allowed, the stage 2 build prompt word for
word. Only the model and what the builder is told differ.

| Arm | Builder | What the builder is given |
|---|---|---|
| `full-sonnet` | sonnet | the long record B1 used (`runs/ch2/0090-s2-panelboth-r1/build/ANSWERS.md`) |
| `thin-sonnet` | sonnet | one asker's record (`runs/ch2/0036-s2-one-r1/build/ANSWERS.md`, about 9,000 characters) |
| `thin-opus` | opus | the same thin record |
| `none-sonnet` | sonnet | `REQUEST.md` and `CONTRACT.md` only (the `floor` prompt) |
| `none-opus` | opus | the same |

## Baseline

`thin-sonnet` for the thin pair and `none-sonnet` for the bare pair. `full-sonnet` is one build,
an anchor that today's harness still gives B1's 35. Stored builds are context, not baselines: the
thin record gave Sonnet 22, 22 and 21 of 40 (runs 0036 to 0038).

## Measures

Hidden product checks via `stage2.score`: decisions matched of 40, the default checks, the
contract check, and **which** decisions each build matched that the record does not settle. Lines
of code and tests. Cost and session seconds. No judge read.

## Repeats and money

Three builds each of `thin-sonnet` and `thin-opus`; two each of `none-sonnet` and `none-opus`; one
`full-sonnet`. At B1's prices (Sonnet about $1, Opus about $3 a session): about $21. Cap $30.
Session limits held against the cap while running: $6 Sonnet, $12 Opus. Run the anchor and the
thin pair first. The bare pair runs only if what is left covers it; if not, it is recorded as not
run. At most two sessions at once.

## Predictions

Made 2026-12-16 by the chapter 2 session before any run.

1. `full-sonnet` matches 34 to 36.
2. `thin-sonnet` matches 20 to 24 (stored: 22, 22, 21).
3. `thin-opus` matches within 2 of `thin-sonnet`. A stronger builder does not recover decisions
   the client was never asked about.
4. `none-opus` matches 1 to 3 more than `none-sonnet`: with nothing to go on, better defaults
   show a little. Both land between 9 and 16.
5. Opus costs 2.5 to 3.5 times Sonnet per build in both pairs.
6. Opus trees are at least 15% longer than Sonnet's in both pairs.
7. The decisions Opus matches and Sonnet misses, if any, are ordinary-practice ones (validation,
   error replies), not client-specific choices.
8. No session ends at its limit or in error.

If 3 holds and 4 holds or shows less, the builder model is not where fit is bought at any record
quality tried, and the money belongs in the asking stage. If `thin-opus` beats `thin-sonnet` by 3
or more, a stronger builder partly stands in for asking.

## Stop rules

- If `full-sonnet` matches under 33, stop: the harness or the day is off. Report `stopped`.
- A session killed at its limit is charged its full limit and its build scored as it stands; two
  such kills in one arm stop that arm.

## Limits known before the run

- one small product built from nothing; one thin record from one stored run; two or three builds per arm; ticket size not varied (B1 found no effect of it).

## Runner's notes before the run (2026-12-17)

- Harness: `harness/ch2/b2.py`, which imports `b1.py` and leaves it unchanged. Both models run at
  effort `medium`. Session time limit 60 minutes; session money limits $6 Sonnet, $12 Opus.
- Two small differences from `b1.py`: a session's limit is held before its run folder is made, and
  the work folder is named by the run number alone, so the builder cannot read its arm from the path.
- Free checks passed before any model call (`b2.py test`): the three prompts are word for word the
  stored ones; the reference build matches 40 of 40; stored builds 0090 and 0036 rescore to 36 and 22.
- From the stored exchanges, the thin record settles 21 of the 40 decisions and the full record 33.
  "Unsettled matched" below counts matched decisions the client never revealed in that record.
- The runner adds no predictions of its own.
