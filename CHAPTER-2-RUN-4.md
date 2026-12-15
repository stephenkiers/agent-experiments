# Chapter 2, round 4: does a second model family help?

Written on 2026-12-14, before any run of this round. Results are added at the bottom when the runs finish.

## The question

Rounds 1 and 3 found that five askers with different viewpoints surface more of the client's hidden
decisions than five identical askers, and that the character around a viewpoint adds nothing. A
different model family is another way to get different askers. Does a Codex asker ask what a Claude
asker does not, and does Codex reviewing Claude's questions add more than Claude reviewing them?

## What is measured

The same as round 3: stage 1 only, product one, strict client simulator, 40 questions then 15
follow-ups, decisions surfaced of 40, five repeats per arm. The client simulator, the marker and the
model that merges the lists stay Claude in every arm, so only the askers change.

"Codex" is the Codex command-line tool with the model and reasoning effort set in the experimenter's
Codex settings at the time (recorded in each run's `calls.json` as the settings default). Each call
runs in an empty folder inside a macOS sandbox profile that hides the home folder and other volumes,
with Codex's own read-only sandbox on as well.

## The arms

| Arm | Askers | Compare with |
|---|---|---|
| `two` | Two plain Claude Sonnet askers, merged | `one` 20.3, `five` 24.0 |
| `twox` | Two plain Codex askers, merged | `two` |
| `mix` | One Claude Sonnet and one Codex, merged | `two` and `twox` |
| `panelx` | The five viewpoints, all Codex | `panel` 28.8 |
| `secondx` | Sonnet drafts; five Codex askers add what is missing | `second` 25.4 |

## Limits known before running

- The two families are not matched for strength or cost. Sonnet is Claude's mid model; the Codex
  default is run at high reasoning effort. `twox` against `two` and `panelx` against `panel` say
  which asker is stronger as configured here, not which family is better.
- The test of "a second family adds something" is `mix` against the **better** of `two` and `twox`.
- Codex reports no cost per call, so cost is not compared. Its usage is billed to the Codex account
  and is not counted in the bench's spending cap.
- The marker and merger are Claude. If they read Claude's wording more kindly, that favours Claude askers.
- One product, five repeats: differences under about 2 are noise.

## Predictions (written before the runs)

| Arm | Predicted mean surfaced, of 40 | Reason |
|---|---|---|
| `two` | 21 to 23 | Between one asker (20.3) and five (24.0). |
| `twox` | within 2 of `two` | No reason to expect a large gap on plain question-writing. |
| `mix` | 1 to 2 above the better of `two` and `twox` | A different family should overlap less than a second copy of the same model. |
| `panelx` | within 2 of `panel` (28.8) | The viewpoints do the work, whichever model holds them. |
| `secondx` | 26 to 27, about 1 above `second` | Codex adders should differ from the Sonnet draft more than Sonnet adders do, but five identical adders will still converge on each other. |

## A false start, recorded

The first start (runs 0131 to 0134) was stopped by the experimenter after a few minutes. Codex was
answering "429 Too Many Requests" and its calls were hanging. Run 0131 (`two`, Claude only) finished
and is kept as repeat 1 of `two`. Runs 0132 to 0134 never got an answer from Codex, have no results,
and are not counted.

Changes made before the second start, none of them to a prompt:

- Codex's web search and shell are switched off. Asked what tools it had, Codex listed a web tool,
  and this bench's answer key is in a public repository. No Codex answer had been received before
  this change.
- A run is abandoned, not scored, if any Codex asker gives no answer after three tries. A restart
  of the runner fills such gaps.
- A rate-limited Codex call waits 90 seconds before its next try. Two runs at a time, not three.

Asked what it is given before a prompt, Codex reported no memories or project details: its own
instructions, its tool definitions, and about 65 words on the machine (shell, date, timezone). That
standing context is about 12,000 tokens; the experimenter's Codex settings did not change its size.

## Results

Runs 0131, 0135 to 0158 and 0211 to 0216. The Codex account reached its usage limit during repeat
4, and six runs were abandoned with no score (repeat 4 of `panelx` and `secondx`, repeat 5 of all
four Codex arms). They were rerun the next day after the limit reset (0211 to 0216), with nothing
changed. All 25 runs are now scored. Claude cost of the round: about $13.

| Arm | Askers | Repeats | Surfaced of 40, each repeat | Mean | Range |
|---|---|---|---|---|---|
| `two` | two Sonnet | 5 | 22, 23, 20, 19, 22 | 21.2 | 19 to 23 |
| `twox` | two Codex | 5 | 18, 14, 16, 16, 16 | 16.0 | 14 to 18 |
| `mix` | one Sonnet, one Codex | 5 | 25, 23, 25, 20, 20 | 22.6 | 20 to 25 |
| `panelx` | five viewpoints, all Codex | 5 | 25, 20, 25, 29, 29 | 25.6 | 20 to 29 |
| `secondx` | Sonnet draft, five Codex adders | 5 | 21, 20, 23, 23, 21 | 21.6 | 20 to 23 |

For reference, from round 3: `panel` (five viewpoints, all Sonnet) 28.8
(30.8 in five later repeats, see round 5); `second` (Sonnet draft,
five Sonnet adders) 25.4; one Sonnet asker 20.3.

What each asker surfaced in round 1, mean per run. "Alone" means no other asker in the run surfaced it.

| Arm | Asker | Decisions surfaced | Surfaced alone |
|---|---|---|---|
| `two` | Sonnet 1 | 16.2 | 1.8 |
| `two` | Sonnet 2 | 16.4 | 2.0 |
| `twox` | Codex 1 | 13.0 | 0.4 |
| `twox` | Codex 2 | 14.6 | 2.0 |
| `mix` | Sonnet | 17.0 | 6.2 |
| `mix` | Codex | 13.6 | 2.8 |

In `secondx` the Sonnet draft surfaced 11.6 decisions alone per run; the five Codex adders together
surfaced about 1.6 alone.

## Predictions against results

| Prediction | Result | Held |
|---|---|---|
| `two` 21 to 23 | 21.2 | yes |
| `twox` within 2 of `two` | 16.0, which is 5.2 lower | no |
| `mix` 1 to 2 above the better same-family pair | 22.6, which is 1.4 above `two` | yes, inside the spread |
| `panelx` within 2 of 28.8 | 25.6 | no |
| `secondx` 26 to 27 | 21.6 | no |

## Readings

- On this task Codex, as set up here, is a weaker asker than Sonnet: two Codex askers surfaced 16.0
  against 21.2 for two Sonnet askers, and five Codex viewpoints 25.6 against 28.8 for five Sonnet.
- Mixing may have helped a little. One Sonnet plus one Codex (22.6) came out above two Sonnet
  (21.2), though the Codex asker alone is weaker; with all five repeats the gap fell from 2.0 to
  1.4, which is noise by this bench's own rule. The two families overlap less: in `mix` the two askers surfaced 9.0
  decisions alone between them, against 3.8 in `two`.
- The gain is small next to changing the lens. Five Sonnet viewpoints (28.8) beat every arm here.
- Viewpoints helped Codex as they helped Sonnet: five Codex viewpoints (25.6) against two plain
  Codex askers (16.0). The last two `panelx` repeats, run a day later, both scored 29.
- Codex adders on a Sonnet draft added almost nothing, the same pattern as Sonnet adders in round 3.

## Cautions

- Five repeats, ranges of 4 to 9: the 1.4 gap between `mix` and `two` is inside the spread. The
  5-point gaps are not.
- Six of the 25 runs were made a day later than the rest. Round 5 found the Sonnet `panel` baseline
  moved by 2.0 between days, so the late `panelx` repeats (29, 29 against 25, 20, 25) may partly
  be that.
- "Codex" here means the account's default model at high reasoning, with web and shell off, and a
  prompt written for and tuned on Claude. A different Codex model or prompt may do better.
- The merger, client simulator and marker are all Claude. A Claude merger may favour Claude-style
  questions; this was not tested.
- One product only.
