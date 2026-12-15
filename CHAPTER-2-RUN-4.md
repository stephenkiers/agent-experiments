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

## Results

To be added.
