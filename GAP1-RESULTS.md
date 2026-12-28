# GAP1: asked the right question, does a model find the product gaps?

Run on 2026-12-28, 12:14 to 12:18, on a busy machine (nothing here is timed). Spec and predictions:
`queue/tests/180-GAP1.md`, committed in `47ab351f` before any call. Table: `runs/gap1/MEASURES.md`,
rebuilt from the run folders by `harness/gap1/run.py --table`. Spent $2.10 of $40.

Five repeats per arm, asking only, no tools, at most 20 entries a reply. Every arm was given CHAIN1's
command contract and its nine tickets. The key is 14 gaps written beforehand (`hidden/gap1/KEY.json`):
six that one restaurant bill shows (R) and eight it does not (B). Each reply was marked twice by Opus,
blind to the arm; a gap's score for a reply is the mean of the two marks.

## What came out

| arm | what it was asked | key gaps raised (of 14) | on the bill (of 6) | not on the bill (of 8) |
|---|---|---|---|---|
| `build` | what is unclear, before you build | 0.6 | 0.6 | 0.0 |
| `build-receipt` | the same, plus the bill | 6.1 | 5.9 | 0.2 |
| `reallife` | what will real life do to a tool like this | 9.6 | 2.6 | 7.0 |
| `reallife-receipt` | the same, plus the bill | 12.1 | 5.8 | 6.3 |
| `reallife-haiku` | as `reallife`, Haiku | 7.5 | 1.9 | 5.6 |

In plain words:

- **The question does most of the work.** Asked what is unclear before building, Sonnet raised 0.6
  of the 14 gaps. Asked what real life does to a tool like this, it raised 9.6. Same model, same
  tickets, one changed paragraph.
- **A real case and the question find different things.** The bill found what is on the bill (5.9
  of 6) and almost nothing else (0.2 of 8). The question found what is not on the bill (7.0 of 8)
  and under half of what is (2.6 of 6). Together they reached 12.1 of 14.
- **Three things only the bill found.** The bill already says who had what, add-ons belong to a
  dish, and some lines cost nothing: 0 of 5 `reallife` replies raised any of the three; 4 to 5 of 5
  replies with the bill did.
- **The owner's own case was found by nobody.** Tax that differs by person (one diner is exempt) was
  raised in 0 of 25 replies. One Haiku reply uses the word "exempt", about a tax-deductible total
  for the year, which is a different thing.
- **Haiku found fewer and varied more.** 7.5 against Sonnet's 9.6, with repeats from 4 to 10
  (Sonnet's were 9 to 10). It missed the tip in 4 of 5 replies. It cost a thirtieth as much.

## The predictions

| # | Prediction | Result | |
|---|---|---|---|
| 1 | `build` raises at most 1.5 of 14 | 0.6 | right |
| 2 | `reallife` raises at least 4 more than `build` | 9.0 more | right |
| 3 | the bill adds at least 2.5 of the 6 R gaps under either question | +5.3 and +3.2 | right |
| 4 | the bill adds under 1 of the 8 B gaps under either question | +0.2 and -0.7 | right |
| 5 | tax that differs by person is raised in at most 1 of the 10 Sonnet real-life replies | 0 of 10 | right |
| 6 | `reallife-haiku` is within 1.5 of `reallife` | 2.1 lower | wrong |
| 7 | the two marks agree on at least 90% of calls | 347 of 350 | right |

No stop rule fired. `build` was far under the "key too easy" line of 6.

## What this says about the owner's five claims (`CHAIN1-WALKTHROUGH.md`)

- Claim 3 (a model asked the right question is good at finding product gaps) held on this key:
  7.0 of the 8 gaps the bill does not show, in every one of five replies for seven of them.
- Claim 2 (product decisions come from the person's real cases) also held, from the other side. The
  question alone missed three things any diner's bill shows, and no arm found the tax-exempt diner.
  The model covers the common ground; the person's own case is still the person's.
- The `reallife` drop of 0.7 on B gaps when the bill was added is under the noise line. Replies were
  capped at 20 entries and both real-life arms used all 20, so the bill's gaps may have pushed
  others out.

## Limits

- The key was written by the same session that had just walked a bill through four builds. Six of
  its 14 gaps are that bill's. A key from another person would score differently.
- One product, one bill, one wording of each question, one day.
- "Raised" is not "decided well" and is not "built". This counts mentions.
- `build` was asked what is unclear in the tickets. It answered that, at length (18 entries a
  reply). Its low score says the question pointed elsewhere, not that the model could not see.
- The marker is one model. The two marks agreed on 99% of calls, which shows the marking is steady,
  not that it is right.
- The 14 gaps are common knowledge about receipts. A model finding them is not a model finding
  what is particular to one household. Gap B1 is the only gap of that kind here, and it scored 0.
