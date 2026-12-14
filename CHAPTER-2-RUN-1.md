# Chapter 2, run 1: what was fixed before it started

Written before any counted run. The plan is `CHAPTER-2-PLAN.md`; this file records what this first
run does, where it departs from the plan, and what is predicted.

## What is frozen

The tagged commit `ch2-run1-freeze` fixes: the request and contract (`agent-facing/ch2/signup/`),
the vision note and decision record (`hidden/ch2/signup/`), the hidden checks and the golden build,
the answerer and marker prompts with their test questions, every arm's prompt, and the scripts in
`harness/ch2/`. Every run folder records the commit it ran at.

The record holds 45 decisions: 39 that are not defaults and 6 defaults.

## Departures from the plan

1. **One product, not two.** The experimenter chose to run the trip sign-up alone. The plan's rule
   that a result counts only if it points the same way on two products cannot be applied. Every
   result here is an indication on one product.
2. **A round of questions is answered in one call**, not one question at a time, to keep the cost
   down. The marker still judges each answer by its own question, and leaks are counted per answer.
3. **A fixed limit on the person's time, the same for every arm:** 40 questions in the first round
   and 15 follow-ups. Five-asker arms merge their lists down to those limits. Ask-while-building has
   the same total (55). The plan gave no number.
4. **Follow-ups are asked from the written record**, not by resuming each asker's session: each
   asker is shown everything asked and answered so far and may add questions.
5. **Gate 6 is read off the first counted runs** (the three one-asker runs with the strict
   answerer), not before the freeze. If it fails, no arm builds are made.
6. **A decision counts as surfaced when any real part of it is stated in an answer**, as judged by
   the marker (an Opus call that sees the record, the question and the answer). The marks have not
   been hand-checked yet; the plan asks the experimenter to check a sample.
7. **Stage 2 under a spending cap of $75 for the whole run.** Steps run in this order and a step is
   skipped when the money left does not cover its estimate: stage 1 strict; floor and ceiling
   builds; builds for one asker, panel and ask-while-building; stage 1 lenient; builds for the two
   control arms. What was skipped is listed in `runs/ch2/STATUS.md`.
8. **A blind code read is added.** After each build an Opus judge reads the code with the answers
   and the decision record removed, and scores four things the tests cannot see. One judge, one
   read per build: a rough signal only.
9. **Pilot runs before the freeze** (numbered below the first counted run) were used to find faults
   in the checks and scripts. They are kept in `runs/ch2/` and are not counted.

## Changes made after the first results

The overnight run (runs 0003 to 0032) stopped before the arm builds because gate 5 failed. These
changes were made after seeing those results, with the owner's approval. They are departures from
the frozen plan and should be read as such.

1. **D6 is counted as a decision, not a default.** D6 says past trips are left out of the trip list.
   It was filed as something any reasonable build would do. All three floor builds listed past
   trips, so that filing was wrong: the mistake was in the record, not in the builds. The count is
   now 40 decisions and 5 defaults (was 39 and 6). D6 keeps its id, `DECISIONS.md` and the
   answerer's prompt are unchanged, and no build was rebuilt. `summary.py` counts every run again
   from its raw files (`rows.json`, `matched_ids`), so the `summary.json` in runs 0003 to 0032
   still shows the old counts and the tables show the new ones. Stage 1 numbers move by at most 1.
   With the new count gates 3, 4, 5 and 6 pass on the builds already made.
2. **A new arm, `one55`.** One asker, told to use all 55 questions (40, then 15 follow-ups). The
   panel asked 55 questions every time and one asker about 32. This arm tests whether the panel
   surfaced more only because it asked more. It was not in the plan and has no prediction.
3. **The skipped builds are run** by `harness/ch2/resume.py` under the same $75 cap, from the
   middle strict stage-1 run of each arm, in this order: one, panel, ask-while-building; one55;
   checklist, five.
4. **A sample of the marker's marks is marked again** by a different model, and the disagreements
   go to the owner. See `runs/ch2/REMARK.md`.

## Closing the gap: four one-change tests

The best asking arm matched 27.7 of 40. These four arms each test one idea for getting closer to
40. They were added after the results above, with the owner's approval, and are run by
`harness/ch2/close.py` under the same $75 cap.

Each arm is the `one` build with exactly one thing changed. All four start from the same
question-and-answer record (run `0005-s1-one-strict-r3`), the same builder model and the same
checks. The `one` builds from that record (runs 0036 to 0038) matched 22, 22 and 21 of 40; that is
the number each arm is compared with. Three builds per arm.

| Arm | The one change |
| --- | --- |
| `std` | The builder also gets `agent-facing/ch2/STANDARDS.md`: the owner's standing engineering standards, not about this product. |
| `draft` | Before building, a developer writes the plan as at most 60 plain numbered statements, including its own choices. The client reads it and corrects what is wrong. The corrections are added to the answers. |
| `follow` | One more round of at most 15 questions, each following an earlier answer forward ("and then what happens?"). No new topics. |
| `verify` | After the build, one more builder session goes through the answers one by one and fixes whatever the build does not do. |

Things to keep in mind when reading the result:

- The standards page was written by a separate session that read only the owner's public tooling
  repository and never saw this experiment, its decisions or its checks. It is 349 words.
- In `draft` the client may only correct a statement, or settle a case the statement itself names.
  It may not add things the plan left out. So `draft` measures what a plan makes visible, not what
  a client would volunteer.
- `draft` and `follow` cost the client more time. `verify` costs one more builder session. Cost
  and, for `follow`, the number of questions that surfaced nothing and the size of the code are
  reported beside the score, as the measure of scope creep.
- Three decisions in the `one` and panel builds were asked about and still failed their check
  (S1, S3, E7). The failures look like detail the answers never carried, so `verify` may not
  recover them.
- Three builds per arm. A difference of one or two decisions is inside the noise seen between
  builds of the same arm.

Predictions (the assistant's, written before any of these builds ran; of 40, against 21.7):
`std` 22 to 24, `verify` 22 to 24, `follow` 23 to 26, `draft` 26 to 29. Expected order: draft,
follow, then std and verify about level. If `draft` recovers the decisions `std` recovers, the
standards page is not needed as a separate step.

Result (runs 0057 to 0068; matched of 40, three builds each, baseline 21.7): `verify` 23.7
(23/24/24), `std` 23.7 (25/22/24), `follow` 24.3 (25/24/24), `draft` 27 (27/26/28). The table is
in `runs/ch2/SUMMARY.md`.

A caveat found after the runs. Two decisions, A1 and C2, were gained by 11 of these 12 builds.
Both checks change a setting in `DATA_DIR/config.json` and look for the effect. The answers say
"the config" and never say where the file lives. All three baseline builds read it only from the
code folder; 11 of the 12 new builds also read it from the data folder, including the `follow`
builds, whose instructions and added answers say nothing about it. Running the two checks again
on the saved baseline builds gives the same failures, so the checks are steady and the builds
really differ. Those two points therefore cannot be credited to any one idea. Without them:
`verify` +0, `std` about +0.7 (A3 in 3 builds, C6 in 2, and one build worse on others), `follow`
+0.3, `draft` +3.3 (A3 and C6 in all three, S3 in two, S1, C10 and E3 in one each).

A fifth arm, added after the four results with the owner's approval: `paneldraft`. It is the
`panel` build (from run `0013-s1-panel-strict-r2`, which matched 27, 28 and 28) with the same
draft-plan step added. It tests whether the draft plan's gain stacks on top of more asking.
Prediction (the assistant's, written before the builds): 30 to 33 of 40. The draft plan gained
about 3 on one asker, mostly decisions nobody asks about (A3, C6, S3), and the panel does not
have those either, so most of the gain should carry over.

Result (runs 0069 to 0071): `paneldraft` matched 26, 28 and 28 of 40, against 27, 28 and 28 for
`panel`. The gain did not stack and the prediction (30 to 33) was wrong. The client corrected 1,
0 and 1 of about 50 statements and no new decision was revealed. Reading the plans shows why:
with 55 answers to restate, the plan's statements were taken up by what the client had already
said. The one-asker plan had written "Dropping out of a trip you aren't on is refused", which the
client corrected (A3); none of the three panel plans made any statement about that case, so there
was nothing to correct. The draft plan only helps where the plan states the developer's own
guesses about cases nobody asked about. Not yet tested: a plan told to list only those guesses.

Two more arms, added with the owner's approval after the `paneldraft` result.

`panelguess`: the `paneldraft` build with one change. The plan may not repeat anything the client
said; it lists only the developer's own choices, each naming its situation. Prediction (written
before the builds): 29 to 32 of 40, against 27.3 for `paneldraft`.

`review`: the owner's idea of building fast and reviewing after. The builder builds from the
request alone, as in `floor`. Five reviewers (the panel's five viewpoints, same model as the
askers) each read the request, the contract and the code and list up to 11 things that should
change. The client reads the points and says "Fine." or corrects them, under the same rules as the
draft plan. The same builder then fixes. Compare with `floor` (10.7, no client time) and `panel`
(27.7, 55 questions before building). The reviewers get the code in their prompt and have no file
access. `extra.json` records what the build matched before the review. Prediction: 22 to 26 of
40: better than one asker, short of the panel, because reviewers react to what is there and the
missed decisions are mostly about what is not there.

Result (runs 0072 to 0074): `panelguess` matched 29, 31 and 31 of 40 (mean 30.3), inside the
prediction and the best result short of the ceiling. Against `panel` it gained A3 and C6 in all
three builds and C2, C3 and C13 in one each, and lost nothing. The client corrected 2 or 3 of 52
to 59 statements (about 1,300 words to read). Still missed in all three: C10, E6, E7, S1, S2, S3
and S4.

Result (runs 0075 to 0077): `review` matched 16, 19 and 17 of 40 (mean 17.3), below the prediction
(22 to 26) and below one asker (21.7). Each build matched 10 before the review, so the review
added 6 to 9. Reviewers raised 49 to 54 points (2,200 to 2,600 words for the client to read) and
the client corrected 10 to 15 of them. Gained in all three: A1, A2, A4, D6, E3 and F5; C4, C6 and
F7 in one or two. One build lost F6. None of the twelve always-missed decisions was gained in any
build; the client's corrections revealed S3 in all three and the fix still did not match it. Cost
about $2.65 a build, against about $1.10 for a `panel` build. Runs 0075 and 0077 stopped at the
spending cap after scoring and before the blind judge, so only run 0076 has a judge score (15 of
20). Reading: reviewers looking at a build made from the request alone spend their points on the
obvious forks that asking first settles more cheaply, and the client reads more to correct less.

What the best builds still miss, read after the `review` result (no model calls; from `scores.json`
and `rows.json` of runs 0072 to 0074). The ten or so decisions `panelguess` still misses are three
different problems:

- **Told the idea, built under a different name or shape** (S1, S3, E7, sometimes E2). The client
  said mail must be swappable by `MAIL_SENDER`, values live in `config.json`, and organisers read a
  record at `GET /log`. The builds did each, but took `MAIL_SENDER` in another format, rejected the
  key `guest_limit`, and shaped the log differently. E6 and C10 look the same without being asked:
  refusals carry a plain sentence under `error` rather than `message`, and the member's own state
  is not under `me`. The ceiling builds match all of these, so they are buildable once stated.
- **Whole features nobody raised** (S2 swap the login, S4 export and import). No question, plan
  statement or review point reached them in any arm.
- **Behaviour in a case nobody asked about** (C2, C3, C13). `panelguess` gained each of these in one
  build of three.

The first group is partly a limit of the checks: they test by name, so a build that does the right
thing under another name fails. In a real product that is still a failure wherever something else
depends on the name.

## After the build: selfcheck, reviewfix, reviewclient

Written, with predictions, before any of these builds. Not run until the owner says so.

Where it comes from. The owner reviewed a real session in another project: a panel planned a
feature, one agent built it in about 40 minutes with checks passing, and a three-minute review by
two reviewers returned 15 findings, all of which were fixed. Ten were about how the code is
written, which the behaviour score here cannot see and which the panel's plan had not prevented.
Four of the other five were behaviour in cases nobody had asked about, found only once code
existed. Nobody verified the findings before fixing them, one fix deleted a test, and nobody
knows whether the fixes made the product better.

The hypothesis: corrections need something concrete to react to. That fits two results above. The
standards page gained nothing when given up front, and the draft plan helped only where it stated
a visible guess.

The three arms (`harness/ch2/after.py`). Each builds from the panel's answers (run
`0013-s1-panel-strict-r2`) with the same builder and the same checks as the `panel` builds (27, 28
and 28, the baseline), three builds each, and adds one step after the build:

| Arm | The step after the build |
|---|---|
| `selfcheck` | The builder goes through the client's answers one by one and fixes what its build does not do. This is the `verify` step, from the panel's answers. No new information. |
| `reviewfix` | A separate reviewer reads the code under two briefs: code quality against `STANDARDS.md`, and "what happens in the cases nobody asked about". The builder fixes every finding. |
| `reviewclient` | The same review. Each behaviour finding goes to the client as "in this case it does X, is that right?". The builder changes behaviour only where the client corrected it. |

How it is built, and the choices the assistant made where the brief left room:

- The reviewer is the same model as the askers. It gets the request, the contract, the client's
  answers, `STANDARDS.md` (quality brief only) and the code, tests included, pasted into its
  prompt. It has no file access and never sees the decisions or the checks. It gets the answers
  so that it can tell which cases nobody asked about.
- One call per brief: at most 15 quality findings and at most 20 behaviour findings. A behaviour
  finding is three parts: the case, what the build does today, what the reviewer thinks it should
  do.
- The client is the strict answerer under the draft arm's rule: it may correct what is shown and
  may not add anything. It replies "Right." (what the build does is what was wanted), "Don't
  mind." (the record does not settle it) or a correction. It is shown the case and what the build
  does, not the reviewer's "should".
- In `reviewclient` the builder gets the client's replies and not the reviewer's "should". In
  `reviewfix` the builder gets the reviewer's "should" and no client reply. The client still
  reads the `reviewfix` findings so that the same split can be reported, but those replies go only
  to `extra.json`.
- Quality findings are fixed in both review arms, so the two differ only in who decides the
  behaviour findings.
- The build is scored before the step and after it. A decision that passed before and fails after
  is reported as broken by the step.

Reported per arm (`python3 harness/ch2/after.py report`, also written to `runs/ch2/AFTER.md`):
matched of 40; how many of the twelve decisions every earlier arm missed (A3, C2, C3, C10, C13,
E2, E6, E7, S1, S2, S3, S4); findings, split into client said wrong, already fine and client did
not care; decisions broken by the step; judge score, code lines and cost.

How to read it, fixed in advance (the owner's rule):

- `reviewclient` above `reviewfix`: the value is in showing the client concrete behaviour.
- A tie, with both above `selfcheck`: the reviewer's instructions do the work alone.
- No gain over `selfcheck`: review only improves style.

"Above" means a mean at least 2 higher; with three builds per arm a smaller gap is noise (the
`panel` builds alone span 27 to 28, the `one` builds 21 to 22, and A1 and C2 are known to flip).

Predictions (the assistant's, written before the builds):

| What | Prediction |
|---|---|
| `selfcheck`, matched of 40 | 27 to 29: no real gain on `panel`, as `verify` gained nothing real on `one` |
| `reviewfix`, matched of 40 | 26 to 29: a reviewer who cannot see what was wanted guesses the right way about as often as the wrong way |
| `reviewclient`, matched of 40 | 30 to 33: about what `panelguess` reached by the same mechanism before the build |
| Of the missed twelve, per build | `selfcheck` 0 to 1, `reviewfix` 1 to 2, `reviewclient` 3 to 5 |
| Behaviour findings per build | 15 to 20, the cap or near it |
| Split of those | client said wrong 3 to 5, already fine 3 to 6, client did not care 10 or more |
| Broken by the step, per build | `selfcheck` 0, `reviewclient` 0 to 1, `reviewfix` 1 to 3 |
| Judge score (of 20; `panel` scored 13 to 15) | both review arms 1 to 2 higher, `selfcheck` unchanged |
| Code lines | both review arms 10% to 25% more than `panel` (about 1,740) |
| Cost per build | `selfcheck` about $1.70, review arms $2.20 to $3.00; about $22 for all nine |
| Still missed by every build | E6, E7 and S4, and at least two of S1, S2 and S3 |
| Reading under the rule | `reviewclient` above `reviewfix`; `reviewfix` level with `selfcheck` |

The reasoning: most behaviour findings will be about cases the client has no view on, so fixing
all of them adds code without adding matches and risks breaking something that was right. The
client's corrections are few but each one is a hidden decision. What stays missed is whatever the
reviewer never raises, and a reviewer reading the code raises what is there, not what is absent.

Limits known before the run: three builds per arm; one product; the reviewer is one model call
per brief, not the owner's real review panel; the client is a model that sees the destination; and
code quality is scored only by the blind judge, so "review only improves style" would rest on a
1-to-5 judge and not on a measurement of style.

## Two more arms on `panelguess`, and the order under a $100 cap

Added with the owner's approval after the three-group reading above, with the cap raised to $100
(spent so far: $80.43). Both are in `harness/ch2/more.py` and are one change from `panelguess`
(29, 31, 31; mean 30.3):

- `panelnames`: besides the plan, the developer sends the client every name and shape it is about
  to invent that something else would depend on (settings, config keys, added endpoints, response
  fields, the error body), up to 40 statements. The client confirms or corrects each under the
  draft arm's rule. Aimed at the first group (S1, S3, E7, E6, C10, E2).
- `panelfuture`: before the plan, one more round of at most 8 questions about the next two years:
  what around the service will change and what must then be possible without a rebuild. Aimed at
  the second group (S2, S4).

Caveat written before the runs: both prompts were written after reading which decisions every arm
still missed, so they are tuned to this product. A gain shows the mechanism can work here, not that
it carries to another product.

Predictions (the assistant's, written before the builds):

| What | Prediction |
|---|---|
| `panelnames`, matched of 40 | 32 to 35 |
| `panelnames`, gained against `panelguess` | S3 in all three; S1 and E7 in at least two; E6 or C10 in at most one |
| `panelnames`, names sent and corrected | 30 to 40 sent, 4 to 8 corrected |
| `panelfuture`, matched of 40 | 30 to 32: at most one of S2 and S4 revealed per build, and a revealed one built about half the time |

Order of running under the cap: `panelnames`, `panelfuture`, then the after-the-build arms starting
with `reviewclient`. $100 does not cover all fifteen builds (about $33 estimated against $19.57
left), so `reviewfix` and `selfcheck` are expected to be skipped by the cap and need a further
approval. Without them `reviewclient` can be compared with `panel` and `panelguess`, but the
owner's three-way reading rule cannot be applied yet.

### Results: `panelnames`, `panelfuture`, `reviewclient` (runs 0078 to 0086)

Run from commit `05f135a` under the $100 cap. Spend went from $80.43 to $101.96; the cap is checked
between steps, so the last build overshot it by $1.96. All nine builds were scored. The three
`reviewclient` builds stopped at the cap before the blind judge, so they have no judge score.

| arm | matched of 40 | mean | of the missed twelve, per build | cost per build | prediction |
|---|---|---|---|---|---|
| `panel` (baseline) | 27, 28, 28 | 27.7 | 0, 1, 1 | $1.06 | |
| `panelguess` (baseline) | 29, 31, 31 | 30.3 | 1, 3, 3 | | |
| `panelnames` | 34, 36, 34 | **34.7** | 6, 8, 6 | $1.90 | 32 to 35: held |
| `panelfuture` | 29, 29, 30 | 29.3 | 1, 1, 2 | $1.76 | 30 to 32: missed low |
| `reviewclient` | 29, 28, 30 | 29.0 | 1, 0, 2 | $3.52 | 30 to 33: missed low |

**`panelnames`.** The developer listed 30, 36 and 34 names; the client corrected 6, 6 and 7 of them,
reading 570 to 660 words. Gained in all three builds: C10, E2, E7, S1. S3 in two, E6 in one. The
prediction named S3 for all three (two), S1 and E7 in at least two (three each), E6 or C10 in at most
one (C10 came in all three, so that part was wrong in the good direction). Still missed by all three:
S2 and S4, the two whole features nobody raised. This is the best arm so far and the cheapest gain:
about 600 words of the client's reading for four more decisions.

**`panelfuture`.** The future round asked 8, 6 and 8 questions and revealed 3, 1 and 1 new decisions.
All three builds matched S4 (export and import), which no earlier build outside `ceiling` had matched.
The total did not rise because these builds matched fewer of the other decisions than `panelguess`
did; with three builds per arm, a one-point difference in the mean is inside the noise. Reading: a
round about the future does find a whole feature nobody raised, but only the one it happened to ask
about; S2 (swap the sign-in method) was not found.

**`reviewclient`.** The builds scored 28, 27 and 28 before the review step and 29, 28 and 30 after it,
so the step added 1, 1 and 2 decisions and broke none. The reviewer raised 13 or 14 behaviour
findings per build. The client said 1, 2 and 3 were wrong, 0, 1 and 0 were already fine, and did not
care about 13, 10 and 11. Code grew from about 1,740 lines to 3,090 to 3,390, far above the predicted
10 to 25 per cent. Cost was $3.52 per build against $1.06 for `panel`. Prediction of 3 to 5 of the
twelve per build was wrong (1, 0, 2); the predicted split of findings (wrong 3 to 5, did not care
10 or more) was close.

What this says so far: a reviewer that does not know the client's intent mostly finds behaviour the
client does not care about, and the few real corrections cost three times the build. Asking the
client to check the developer's names before the build gained four decisions for under a dollar.
`reviewfix` and `selfcheck` are needed before the owner's three-way reading rule can be applied; the
owner raised the cap to $120 for them.

### Results: `reviewfix` (runs 0087 to 0089), and `selfcheck` not run

Run under a $120 cap, approved by the owner. Spend went from $101.96 to $114.76.

| build | matched of 40 | before the step | of the missed twelve | broken | behaviour findings | client: wrong / already fine / did not care | judge of 20 | code lines | cost |
|---|---|---|---|---|---|---|---|---|---|
| 0088 r1 | 29 | 28 | 1 (E2) | none | 13 | 4 / 0 / 9 | 16 | 3241 | $4.23 |
| 0087 r2 | 29 | 29 | 1 (E2) | none | 14 | 0 / 2 / 12 | 16 | 3875 | $4.66 |
| 0089 r3 | 29 | 28 | 1 (E2) | none | 14 | 3 / 1 / 10 | 16 | 3191 | $3.92 |

Mean 29.0, the same as `reviewclient` (29.0). In `reviewfix` the client's replies were collected for
measurement only and never reached the builder, which fixed every finding.

- Prediction 26 to 29: held. Predicted 1 to 3 decisions broken per build: wrong, none were broken.
- Judge: 16, 16, 16 of 20 against 13, 14, 15 for `panel`. Predicted plus 1 to 2: held (plus 2).
- Code lines roughly doubled (about 1,740 to about 3,440). Predicted plus 10 to 25 per cent: wrong.
- Cost $4.27 per build, four times `panel`.

`selfcheck` did not run. Each build reserves $6 before it starts and $5.24 was left under the cap.
Three `selfcheck` builds would cost about $8.

**The owner's reading rule, as far as it can be applied.** `reviewclient` and `reviewfix` tie at
29.0, so showing the client the findings added nothing over fixing them all. Both are 1.3 above
`panel` (27.7), which is under the 2 points the rule calls "above", and the only one of the missed
twelve either gained with any regularity was E2. Without `selfcheck` the rule's last comparison is
open, but the earlier `verify` arm (the same self-check instruction on a one-asker build) gained 2.0
over `one`, about what review gained here. The evidence so far fits the third reading: review after
the build improves style (judge plus 2) and does little for building the right product.

## Known limits of the checks

- **Checks are not independent.** Each check was shown to fail when its own decision is reversed in
  the golden build, but reversing one decision can fail others too. The largest case: if a freed
  place is not passed on automatically (F4), six more checks fail (A7, C3, C4, C9, F3, F7), because
  they all need someone to move up. Others: F1 also fails A7; F2 fails C3 and F3; F5 fails C13, C2
  and S3; A4 fails C4; A5 and S3 each fail C2 and C8; E4 fails C5. A build that misses one of these
  is marked down on several, so the count of matched decisions overstates the gap for those builds.
  The per-decision table in the summary shows which.
- **A slow machine can fail a check.** When the service under test does not come up within 20
  seconds the check fails. Scoring therefore runs one build at a time and re-runs once any check
  that failed that way; `scores.json` lists what was re-run.
- **Model calls can stall.** A pilot saw two no-tool calls hang for 16 minutes each. Such calls are
  now killed after 5 minutes and tried again, up to three times.

## Gates, as numbers

- Gate 3: the three ceiling builds match on average at least 90% of the 45 decisions.
- Gate 4: the three floor builds match on average at most 60% of the 39.
- Gate 5: every floor and ceiling build matches all 6 defaults.
- Gate 6: the three one-asker runs surface on average at most 65% of the 39 (25.35).

A failed gate stops the builds that depend on it. Nothing is retuned during the run.

## The rule for reading the result

On decisions surfaced in each arm's top 20 questions, strict answerer, mean of three runs:

- **Viewpoints help:** panel at least 5 above one asker, and at least 3 above both controls.
- **More asking helps, viewpoints do not:** panel at least 5 above one asker, but within 2 of
  either control.
- **No gain:** panel within 2 of one asker.
- **Inconclusive:** anything else, or strict and lenient disagree.

## Predictions (the assistant's, written before the runs)

| What | Prediction |
|---|---|
| One asker, top 20 questions | about 11 of 39 |
| One asker, all questions | about 17 |
| One asker with checklist, top 20 | about 12 |
| Five plain askers, top 20 | about 12 |
| Panel, top 20 | about 13 |
| Panel, all questions | about 21 |
| Reading under the rule | "no gain" at 20 questions; the panel's edge shows only with all 55 questions, in the Structural and Expert kinds |
| *Case* decisions (18 of the 39) surfaced by any up-front arm | 5 or fewer |
| Ask while building | fewer questions than any up-front arm (under 15) and fewer decisions surfaced in total |
| Floor builds | match about 8 of 39 |
| Ceiling builds | match 35 or more of 39 |
| Builds from a transcript | match at least 85% of what was asked; "asked and missed" is the small bucket |
| Blind code read | no clear difference between arms; the ceiling may score lower because it carries more behaviour |

The reasoning: one capable asker already covers the obvious forks, and the five viewpoints overlap
with what it asks. What no up-front arm reaches is the *case* decisions, which a person only
answers once the situation is put to them.
