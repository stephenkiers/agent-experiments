# GAP2: personas and the expert panel

Run on 2026-12-28, 23:14 to 23:21. Spec and predictions: `queue/tests/230-GAP2.md`, committed
in `31e5405c` before any call. Tables: `runs/gap2/MEASURES.md` and `runs/gap2/EXTRAS.md`, rebuilt from
the run folders by `harness/gap2/run.py --table`. Spent $4.27 of $20.

Twenty Sonnet runs, five per arm, each asked what real life would do to the receipt tool, given its
tickets. `reallife` is GAP1's question word for word. `personas-own` has the model first write its
own people. `personas-given` hands it six made-up people written from the owner's spoken
descriptions (`agent-facing/gap2/PERSONAS.md`). `experts` puts the question to five of the owner's
existing reviewer personas apart, then merges their lists in a sixth call that may add nothing.
Marked by two Opus calls per reply against GAP1's 14 gaps and six items the owner named while
describing the people (`hidden/gap2/OWNER-KEY.json`).

## What came out

| arm | GAP1 key (of 14) | each repeat | owner items (of 6) | owner's tax-exempt case (B1) | $ a run |
|---|---|---|---|---|---|
| `reallife` | 9.8 | 10, 10, 9, 10, 10 | 3.9 | 0 of 5 | 0.03 |
| `personas-own` | 9.6 | 10, 10, 9, 10, 9 | 2.8 | 0 of 5 | 0.05 |
| `personas-given` | 11.0 | 11, 11, 11, 11, 11 | 6.0 | 5 of 5 | 0.04 |
| `experts` | 10.0 | 10, 10, 10, 10, 10 | 3.2 | 0 of 5 | 0.19 |

In plain words:

- **People the model made up for itself added nothing.** `personas-own` scored 9.6 of 14 against
  9.8, and lower on the owner's items (2.8 against 3.9 of 6). Its people brought no gap the plain
  question had not.
- **The five expert seats added nothing on the key and cost seven times as much.** 10.0 against 9.8
  of 14. On the owner's items the panel was all or nothing: effort of entry and trust in what was
  automated in 5 of 5 (3.5 and 3 for the plain question), but repeating charges 0 of 5, business
  and household mixed 0 of 5, a second person helping 1 of 5.
- **The owner's people brought what the owner knows.** `personas-given` raised all six owner items
  in every run, and the tax-exempt case in 5 of 5 (0 of 15 in the other arms, 0 of 25 in GAP1). Its
  one extra gap on the 14 is that case. **Most of this was handed over:** the six items are in the
  people's descriptions, and the tax case is hinted by one person's benefits. What the run shows is
  that the model carries a person's facts through to named gaps every time, not that it found them.
- **Three gaps on the bill itself were raised by no arm**, 0 of 20: the bill already saying who had
  what, add-ons under a parent item, lines that cost nothing. GAP1 found these only when the bill
  was shown.
- **The model also served people the owner said were not the customer.** All five `personas-given`
  replies raised a net-worth view (0 of 15 elsewhere), which belongs to the one person the file
  says the tool is not for. One reply asked the owner to confirm it was out of scope; a persona
  file needs to say who to leave out as firmly as who to serve.

## Off the key

`runs/gap2/EXTRAS.md` groups what the keys do not cover into 31 themes. Nobody has judged whether a
theme is a real gap; that is a short read for the owner. Themes only `personas-given` raised: a
net-worth view (5 of 5), budgets against income (3), assigning a whole purchase at once (3),
hiding a purchase from other users (2). `personas-given` raised fewer of the engineering themes
the other arms shared (duplicate detection 1 of 5 against 5, 5 and 5; receipts left waiting 0
against 1, 5 and 5): with twenty entries to a list, the people pushed those out.

## Predictions

| | prediction | result | |
|---|---|---|---|
| 1 | `reallife` between 8 and 11.5 of 14 | 9.8 | right |
| 2 | `personas-own` within 1.5 of `reallife` | 9.6 against 9.8 | right |
| 3 | `personas-own` raises at least 1 more owner item than `reallife`; `reallife` at most 1.5 | 2.8 against 3.9 | **wrong, both parts** |
| 4 | `personas-given` at least 4.5 of 6 owner items, within 2 of `reallife` on the 14 | 6.0; 11.0 against 9.8 | right |
| 5 | B1 in at least 3 of 5 `personas-given` lists, at most 1 of 5 in each other arm | 5; 0, 0, 0 | right |
| 6 | `experts` at least 1 lower than `reallife` on the 14 | 10.0 against 9.8 | **wrong** |
| 7 | `experts` costs at least 5 times a `reallife` run | 6.9 times | right |
| 8 | marks agree at least 90% | 399 of 400 | right |

Six of eight. Prediction 3 underrated the plain question: it already reaches most of what the
owner's people carry (a second person 4 of 5, repeating charges 4 of 5, an outside party 4 of 5).
What it misses is business and household mixed (1 of 5) and the tax case (0 of 5).

## Limits

- One product, one set of tickets, one model, five runs per arm, one night. Differences under about
  1 of 14 here are noise; the 9.6, 9.8 and 10.0 are the same number.
- The six owner items were drawn from the same spoken descriptions as the people file, so
  `personas-given` scoring 6 of 6 on them is close to a check that it read the file.
- The owner did not say the set of people was final before the run. The wording is the drafting
  session's, from the owner's words.
- The five seats were the drafting session's choice; the owner named one. Each seat was a single
  call with the persona's file, not the owner's full review flow. Only the north-star seat saw the
  decision records.
- Lists were held to about twenty entries. An arm that finds more cannot show it past that.
- Whether a raised gap changes what gets built is not measured here. PROD1 looks at that.

## What follows

For finding product gaps, a written set of the person's own people is the only thing here that
moved the result, and it costs about as much as the plain question. A panel and self-made personas
did not earn their cost on this task. The people file should name who is out of scope more firmly.
