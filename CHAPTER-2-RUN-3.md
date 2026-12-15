# Chapter 2, round 3: do personas help, and does a hostile framing help?

Written on 2026-12-14, before any run of this round. Results are added at the bottom when the runs finish.

## The questions

1. Does giving an asker a **character** (a name, a voice, obsessions) surface more of the client's
   hidden decisions than giving it the same viewpoint as one plain line?
2. Do the author's **real reviewer personas** do better or worse than the five plain viewpoints, and
   how much does the **choice** of personas matter?
3. Does a **hostile framing** ("a careless coworker wrote this, find what they missed") surface more
   than a neutral one ("add what is missing")?

## What is measured

Stage 1 only: questions are put to the client simulator, nothing is built. The score is how many of
the 40 counted decisions the questions surfaced. Product one (the signup product), strict client
simulator, the same limits as every earlier arm: 40 questions, then 15 follow-ups. Askers are Sonnet
with no tools. Five repeats per arm.

The baseline is `panel` (five askers, one plain viewpoint each), which surfaced 28.0 on average in
three repeats. Two more repeats of `panel` are run in this round so the baseline also has five.
Other reference points from round 1: `five` (five plain askers, no viewpoints) 24.0, `one55` (one
asker using all 55 questions) 25.0.

## The arms

| Arm | What changes against `panel` |
|---|---|
| `panelchar` | The same five viewpoints, each given to an invented character (about 60 words: name, history, voice). |
| `panelbest` | Five real reviewer personas chosen as the closest fit to the five viewpoints: Business Beth, Security Sage, Fragile Feynman, Eric Evans, Danielle the Designer. |
| `panelpicked` | The five personas the author reaches for most: Uncle Bob, Contrarian Carl, Danielle the Designer, Tara TypeSafe, Know-It-All Nigel. |
| `panelworst` | Five personas chosen as a poor fit for this request: Frontend Fred, Data Scientist Dana, Code Rot Cody, Dependency Skeptic, Consistency Checker. |
| `critic` | One asker drafts 40 questions. Five plain askers see the draft, are told a careless coworker wrote it, and write what it missed. All six lists are merged to 40. Follow-ups as `five`. |
| `second` | The same as `critic` with neutral wording: another developer wrote the draft, add what is missing. |

The persona text is a snapshot in `harness/ch2/personas/` (name, summary, principles and planning
focus; the code-review section is left out). The best-fit and poor-fit sets were chosen by the
experimenter from the persona descriptions before any run; nobody tuned them against results.
Danielle the Designer is in two sets.

## Limits known before running

- Three `panel` repeats ranged over 4 points (30, 28, 26). With five repeats, a difference between two
  arms smaller than about 2 decisions cannot be told from noise.
- One product, one model as asker, one simulated client.
- The real personas are 160 to 330 words and the invented characters about 60, so `panelchar` and the
  real-persona arms differ in length as well as content.
- `critic` and `second` make six asker calls in round 1 where `panel` makes five.
- A stage-1 gain is not a build gain. Winners would need stage-2 builds and a second product.

## Predictions (written before the runs)

| Arm | Predicted average surfaced, of 40 | Reason |
|---|---|---|
| `panel` (5 repeats) | 27 to 28 | Two more repeats should stay near the first three. |
| `panelchar` | within 1.5 of `panel` | The viewpoint line does the work; the character adds voice, not knowledge. |
| `panelbest` | 26 to 28, about equal to `panel` | Same coverage as the plain viewpoints, more words. |
| `panelpicked` | 24 to 26, below `panel` | Three of the five care about code, and the client holds no decisions about code. |
| `panelworst` | 21 to 24, at or below `five` | Poor-fit lenses spend questions where the client has nothing to say. |
| `critic` | 26 to 27 | Seeing the draft pushes the five away from the obvious questions. |
| `second` | 26 to 27 | Same mechanism. |
| `critic` minus `second` | under 1.5 either way | Hostile wording changes tone, not what the model knows to ask. |

Also predicted: best-fit minus poor-fit is 4 or more. Business Beth alone surfaces 1 to 2 decisions
per run that no other member of her panel surfaces, which is in the middle of her panel, not the bottom.

## Results

All 32 runs finished (runs 0099 to 0130). The round cost $27.86. The tables below are printed by
`harness/ch2/personas_report.py`; `five` and `one55` are the round-1 runs, shown for reference.

| Arm | Repeats | Surfaced of 40, each repeat | Mean | Range | Mean cost |
|---|---|---|---|---|---|
| `five` | 3 | 25, 24, 23 | 24.0 | 23 to 25 | $0.79 |
| `one55` | 3 | 25, 25, 25 | 25.0 | 25 to 25 | $0.56 |
| `panel` | 5 | 30, 28, 26, 30, 30 | 28.8 | 26 to 30 | $0.81 |
| `panelchar` | 5 | 33, 27, 30, 28, 26 | 28.8 | 26 to 33 | $0.85 |
| `panelbest` | 5 | 28, 31, 29, 29, 30 | 29.4 | 28 to 31 | $0.89 |
| `panelpicked` | 5 | 26, 29, 26, 28, 24 | 26.6 | 24 to 29 | $0.83 |
| `panelworst` | 5 | 26, 27, 27, 25, 29 | 26.8 | 25 to 29 | $0.89 |
| `critic` | 5 | 22, 24, 22, 27, 26 | 24.2 | 22 to 27 | $0.90 |
| `second` | 5 | 24, 26, 24, 26, 27 | 25.4 | 24 to 27 | $0.89 |

**`five`** (round 1, mean per run over 3 runs)

| Asker | Questions kept in the merged 40 | Decisions surfaced | Surfaced alone |
|---|---|---|---|
| asker 1 | 25.0 | 17.3 | 0.7 |
| asker 2 | 27.0 | 17.0 | 0.3 |
| asker 3 | 26.3 | 17.0 | 0.0 |
| asker 4 | 27.3 | 16.7 | 0.0 |
| asker 5 | 27.7 | 18.7 | 0.7 |

**`panel`** (round 1, mean per run over 5 runs)

| Asker | Questions kept in the merged 40 | Decisions surfaced | Surfaced alone |
|---|---|---|---|
| product | 25.4 | 17.0 | 0.6 |
| security and privacy | 13.2 | 10.0 | 1.0 |
| operations | 20.8 | 14.6 | 1.6 |
| design for change | 13.4 | 9.2 | 0.8 |
| the end user | 26.2 | 17.2 | 0.4 |

**`panelchar`** (round 1, mean per run over 5 runs)

| Asker | Questions kept in the merged 40 | Decisions surfaced | Surfaced alone |
|---|---|---|---|
| product | 25.2 | 17.8 | 0.8 |
| security and privacy | 16.6 | 12.2 | 1.2 |
| operations | 18.4 | 12.8 | 0.6 |
| design for change | 14.6 | 9.2 | 0.4 |
| the end user | 21.0 | 16.2 | 0.8 |

**`panelbest`** (round 1, mean per run over 5 runs)

| Asker | Questions kept in the merged 40 | Decisions surfaced | Surfaced alone |
|---|---|---|---|
| business-beth | 22.2 | 16.0 | 0.0 |
| security-sage | 17.6 | 15.8 | 1.2 |
| fragile-feynman | 21.8 | 17.4 | 0.8 |
| eric-evans | 26.4 | 19.6 | 0.0 |
| danielle-designer | 24.4 | 19.6 | 0.6 |

**`panelpicked`** (round 1, mean per run over 5 runs)

| Asker | Questions kept in the merged 40 | Decisions surfaced | Surfaced alone |
|---|---|---|---|
| uncle-bob | 24.0 | 17.4 | 0.2 |
| contrarian-carl | 28.0 | 18.8 | 0.2 |
| danielle-designer | 26.6 | 18.8 | 0.4 |
| tara-typesafe | 26.4 | 17.4 | 0.2 |
| know-it-all-nigel | 20.0 | 15.6 | 0.2 |

**`panelworst`** (round 1, mean per run over 5 runs)

| Asker | Questions kept in the merged 40 | Decisions surfaced | Surfaced alone |
|---|---|---|---|
| frontend-fred | 21.6 | 17.6 | 0.2 |
| data-scientist-dana | 27.4 | 17.2 | 0.8 |
| code-rot-cody | 19.2 | 14.2 | 0.0 |
| dependency-skeptic | 14.0 | 9.4 | 2.2 |
| consistency-checker | 21.8 | 18.2 | 1.4 |

**`critic`** (round 1, mean per run over 5 runs)

| Asker | Questions kept in the merged 40 | Decisions surfaced | Surfaced alone |
|---|---|---|---|
| draft | 15.2 | 11.6 | 8.0 |
| adder 1 | 20.4 | 7.8 | 0.0 |
| adder 2 | 20.2 | 7.6 | 0.0 |
| adder 3 | 20.0 | 8.2 | 0.0 |
| adder 4 | 21.2 | 9.0 | 0.0 |
| adder 5 | 20.8 | 8.2 | 0.0 |

**`second`** (round 1, mean per run over 5 runs)

| Asker | Questions kept in the merged 40 | Decisions surfaced | Surfaced alone |
|---|---|---|---|
| draft | 17.4 | 14.2 | 8.8 |
| adder 1 | 16.8 | 8.4 | 0.2 |
| adder 2 | 17.4 | 7.0 | 0.0 |
| adder 3 | 16.0 | 7.8 | 0.0 |
| adder 4 | 17.6 | 7.4 | 0.0 |
| adder 5 | 16.8 | 8.0 | 0.0 |

### Predictions against results

| Prediction | Result | Held? |
|---|---|---|
| `panel` 27 to 28 with five repeats | 28.8 | Just above the range |
| `panelchar` within 1.5 of `panel` | 28.8 against 28.8 | Yes |
| `panelbest` 26 to 28, about equal to `panel` | 29.4 | Equal to `panel` within noise; above the range |
| `panelpicked` 24 to 26, below `panel` | 26.6 | Direction yes; just above the range |
| `panelworst` 21 to 24, at or below `five` | 26.8 | No. It beat `five` |
| Best fit minus poor fit is 4 or more | 2.6 | No |
| `critic` 26 to 27 | 24.2 | No |
| `second` 26 to 27 | 25.4 | No |
| `critic` minus `second` under 1.5 | 1.2 lower | Yes |
| Business Beth surfaces 1 to 2 decisions alone per run | 0.0 | No |

### What the results say

1. **Characters added nothing.** The same five viewpoints surfaced 28.8 with a plain line each and
   28.8 with a named character each.
2. **The real best-fit personas equal the plain viewpoints.** 29.4 against 28.8 is inside the noise.
   About 250 words of persona did what one line of viewpoint did.
3. **Which lenses are on the panel matters a little.** Best fit 29.4, hand-picked 26.6, poor fit 26.8.
   The gap of about 2.7 is just past what five repeats can tell from noise.
4. **Any five different lenses beat five identical askers.** Even the poor-fit set (26.8) beat `five`
   (24.0, three repeats). The hand-picked and poor-fit sets are level.
5. **Draft-then-criticise was the worst shape tested.** `critic` 24.2 and `second` 25.4 are level with
   five identical askers and with one asker using all 55 questions (25.0). The five who saw the
   draft surfaced nothing alone: given the same draft and the same instruction they wrote nearly the
   same additions. Hostile wording was not better than neutral wording.
6. **Unusual lenses find unusual things.** The Dependency Skeptic had the fewest questions kept and
   the most decisions surfaced alone (2.2 per run): S1 in all five runs, S4 in three. Business Beth
   and Eric Evans each surfaced plenty (16.0 and 19.6 per run) and nothing alone: on that panel they
   were covered by the others.
7. **No arm reaches everything, but together they do.** Each arm, over its five runs, never surfaced
   between 4 and 12 of the 40 decisions. Across all seven arms every decision was surfaced at least once.

### Cautions

- One product, one asker model, one simulated client, five repeats. Differences under about 2 are noise.
- "Surfaced alone" depends on the merge model saying who asked each question.
- `panel` is one more plain-lens set, not a neutral control: its lenses were written for this kind of request.
- Stage 1 only. Nothing here was built.
