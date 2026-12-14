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

To be added.
