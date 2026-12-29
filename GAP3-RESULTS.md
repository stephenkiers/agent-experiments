# GAP3: the person's people, one real bill, and whether one call holds both

Run on 2026-12-28 and 29, 23:55 to 00:02. Spec and predictions: `queue/tests/250-GAP3.md`, committed
in `6f1adb61` before any call. Tables: `runs/gap3/MEASURES.md` and `runs/gap3/EXTRAS.md`, rebuilt from
the run folders by `harness/gap3/run.py --table`. Spent $5.19 of $15.

Thirty Sonnet runs, five per arm, each asked what real life would do to the receipt tool, given its
tickets. `reallife` is GAP1's plain question. `people` adds six made-up people written from the
owner's descriptions (GAP2's `personas-given`, the same prompt to the byte). `bill` adds one real
restaurant bill (GAP1's `reallife-receipt`). `people-bill` gives both in one call, at most 20
entries. `people-bill-open` is the same with no limit on entries. `two-calls` is a `people` call and
a `bill` call, both lists read as they are. Two Opus marks per reply against GAP1's 14 gaps (6 that
are on the bill, 8 that are not) and the owner's six items.

## What came out

| arm | of 14 | on the bill (of 6) | not on the bill (of 8) | owner items (of 6) | entries | $ a run |
|---|---|---|---|---|---|---|
| `reallife` | 10.0 | 3.0 | 7.0 | 3.6 | 20 | 0.025 |
| `people` | 10.2 | 3.0 | 7.2 | 6.0 | 20 | 0.028 |
| `bill` | 12.5 | 5.8 | 6.7 | 3.1 | 20 | 0.032 |
| `people-bill`, 20 entries | 11.0 | 3.8 | 7.2 | 6.0 | 20 | 0.036 |
| `people-bill-open` | 13.2 | 5.4 | 7.8 | 6.0 | 34 | 0.053 |
| `two-calls` | 13.4 | 5.8 | 7.6 | 6.0 | 40 | 0.052 |

In plain words:

- **The people and the bill find different things.** The bill brought the three gaps that are only
  visible on a bill (the bill already says who had what, add-ons under an item, lines that cost
  nothing): 4, 5 and 5 of 5, against 0 of 5 each for the plain question and for the people. The
  people brought the owner's six items in 5 of 5 each (3.6 of 6 without them) and nothing from the
  bill. Neither does the other's work.
- **One list of twenty does not hold both.** Given both, with 20 entries, the bill's three gaps fell
  to 0, 2 and 2 of 5, and the score to 11.0. The people crowded the bill out; the owner's items
  stayed at 6.0.
- **The limit was the list's length, not the single call.** With no limit the same one call wrote
  34 entries and reached 13.2 of 14, level with two separate calls (13.4) at the same cost. Its
  repeats were 11, 13, 14, 14, 14; two calls gave 14, 13, 12, 14, 14.
- **The tax-exempt case is not steady.** Tax that differs by person or item came up in 2 of 5 with
  the people alone, on the prompt that gave 5 of 5 in GAP2 an hour earlier. With people and bill
  together it was 4 of 5 and 4 of 5; with two calls 3 of 5; without the people 0 of 10. The people
  are what brings it, about two times in three, not every time.
- The bill alone was weaker on the owner's items than the plain question on two: effort of entry
  (1.5 of 5 against 4) and business mixed with household (0 of 5 both).
- Off the keys (`runs/gap3/EXTRAS.md`, 32 themes, nobody has judged them): the net-worth and
  balances theme came only with the people, 5, 3, 5 and 5 of 5, and 0 of 10 without them, as in GAP2.

## The predictions

| # | prediction | result | |
|---|---|---|---|
| 1 | `reallife` between 8 and 11.5 | 10.0 | right |
| 2 | `bill` between 11 and 13.5; R3, R5, R6 each in at least 3 of 5 | 12.5; 4, 5, 5 | right |
| 3 | `people` between 10 and 12; B1 in at least 4 of 5; R3 and R5 at most 1 of 5 | 10.2; B1 2 of 5; 0 and 0 | wrong on B1 |
| 4 | `two-calls` highest, 13 or more, B1 in at least 4 of 5 | highest at 13.4; B1 3 of 5 | wrong on B1 |
| 5 | `people-bill` at least 1 below `two-calls` | 11.0 against 13.4 | right |
| 6 | `people-bill-open` at least 1 above `people-bill`, at least 25 entries | 13.2 against 11.0; 34 entries | right |
| 7 | owner items: `people`, `people-bill`, `two-calls` at 5.5 or more; `bill` at most 4 | 6.0, 6.0, 6.0; 3.1 | right |
| 8 | marks agree on at least 90% | 596 of 600 | right |

Six of eight. Both misses are the same thing: GAP2's 5 of 5 on the tax case was taken as settled, and
it is not.

## Limits

- Five per arm, one model, one night, one product, one bill, one set of people.
- The owner's six items are written into the people; scoring 6 of 6 on them is handing over, not
  finding.
- `people-bill-open` against `two-calls` (13.2 and 13.4) is inside the noise. So is `people` against
  `reallife` on the 14.
- More entries means more for a person to read: 34 and 40 against 20, about 1,100 and 1,400 words
  against 700. Nothing here measures whether the extra entries are worth reading.
- The off-key themes are unjudged.
