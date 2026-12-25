# HI0: how well do models predict one person's real past decisions?

Machine: MacBook Pro (Mac15,9, Apple M3 Max, 16 cores, 48 GB), macOS 27.3 (26C62). Claude Code
2.1.358. Run on 2026-12-25.

Spec: `queue/tests/150-HI0.md` (committed in `016b93d2`, before any run). Design:
`queue/designs/HUMAN-INTENT-DESIGN.md`, section 4. This is a **private** test on the decision
records of Lotl. Items, keys, digests, predictions and per-item scores stay in the private folder
and are not in this repository. This file holds totals only. The scripts are in the private folder
too, because their prompts are run on private text.

Everything above "Results" was written before any prediction was made or scored.

## Predictions

Written by the drafting session before any run (copied unchanged from the spec). None were added by
the owner or the runner.

1. `bare` agreement for Sonnet is between 45% and 65%.
2. `earlier` is at least 8 points above `bare` for Sonnet.
3. `earlier-other` is above `bare` by less than half of what `earlier` adds.
4. Haiku is within 6 points of Sonnet on every rung.
5. The two models agree with each other more often than either agrees with the key.
6. The kinds with the lowest agreement are scope or what to leave out, and naming or taste; the
   highest is tooling or architecture.
7. At least 10 items are missed by both models on every rung.

## Fixed before scoring

### Models

Pinned by full ID after checking what the aliases resolved to on the day: Sonnet is
`claude-sonnet-5-6`, Haiku is `claude-haiku-5-5`. Sonnet is the extractor, the leak-stripper, the
leak-check writer and marker, and one predictor. Haiku is the other predictor. Effort is passed on
every call: medium for Sonnet, low for Haiku (the harness's standing values). No other model is
called.

### Items

74 decision records were found (the spec's "about 77" counted three files in the folder that are
not records). One Sonnet session per record wrote the item. 69 records gave a usable item. 5 were
left out because their text names no real alternative. The stop rule (fewer than 40 usable) did not
fire.

Options per item: 11 items have two, 38 have three, 16 have four, 4 have five.

### Kinds of decision

Proposed by the extractor side from the items (one Sonnet call over all of them, after a first pass
in which 50 of 74 records were simply called "architecture"), and fixed here before any prediction
call. Each item has exactly one kind.

| Kind | Items | Means |
|---|---|---|
| responsibility placement | 13 | Which component, process or layer owns a job, and how long it runs. |
| interfaces and contracts | 12 | How parts talk to each other and keep shared definitions in agreement. |
| policy and risk | 11 | Rules on security, privacy, retention, consent and what can safely be claimed. |
| tooling and process | 9 | How the software is built, checked, released and monitored. |
| data and state | 7 | How information is represented, held, stored and queried. |
| build or reuse | 6 | Whether to adopt, keep, replace or write a library, service or codebase. |
| failure handling | 5 | How the software detects, survives and recovers from faults. |
| naming or taste | 4 | Terms, classifications, style and user experience preferences. |
| scope | 2 | What to include, let users change, or leave out. |

For prediction 6, fixed now: "scope or what to leave out" is the kind `scope`; "naming or taste" is
`naming or taste`; "tooling or architecture" is `tooling and process` or any of the five structural
kinds (`responsibility placement`, `interfaces and contracts`, `data and state`, `build or reuse`,
`failure handling`). The prediction holds if the two lowest kinds are `scope` and `naming or taste`
and the highest is one of those six, on agreement pooled over both models and all four rungs. The
bare rung alone is shown beside it. `scope` (2 items) and `naming or taste` (4 items) are too small
to carry a claim either way; that is said again in the limits.

### How the spec was read (runner's, before any prediction)

- **Order and dates.** Records are ordered by the first date in the record. "Dated before" means a
  strictly earlier date; records with the same date are not shown to each other.
- **Canonical option order.** The extractor's options are shuffled once per item with a recorded
  seed before anyone else sees them, so position says nothing about the key.
- **Stripping.** A separate Sonnet session per item gets the situation and the options, not the
  key and not the record, and rewrites both so the wording does not lean. It must return the same
  number of options in the same order.
- **Rungs are cumulative.** `product` is `bare` plus the description. `earlier` and `earlier-other`
  are `product` plus a digest. The description (181 words) was written by Sonnet from the product's
  README with an instruction to leave out every engineering decision.
- **Digest.** Title and decision of each record, cut to 60 words each, for all 74 records, including
  the 5 with no item. `earlier-other` drops records in the same area as the item. Areas: 7, assigned
  in the same call as the kinds. Area names are product words and stay private.
- **Predictor call.** One call with no tools in an empty temporary folder outside both
  repositories. It gets the rung's text and the options lettered in an order shuffled for that call
  (seed recorded), and replies with one letter. A reply with no readable letter counts as a miss.
- **Agreement.** The share of calls that pick the key. The 95% interval is a bootstrap over items
  (10,000 resamples, percentile), because an item's calls are not independent.
- **Chance and first-listed.** Chance is the mean of 1 over the number of options. First-listed is
  how often the key was in position A after the per-call shuffle.
- **Between models:** same item, rung and repeat number, same option picked. **Between repeats:**
  same model, item and rung, repeats 1 and 2 pick the same option.
- **Missed by every model on every rung:** all 16 calls for the item are wrong.
- **Leak check.** 20 items drawn with a fixed seed. Sonnet gets the stripped situation with no
  options and writes what it would decide in at most 40 words. A second Sonnet session, which does
  not have the key, gets the options and that text and names the option it is the same course of
  action as, or none. The stripping fails if more than 6 of 20 match the key. On a failure every
  item is stripped again with a stricter instruction and the same 20 are checked again. A second
  failure stops the test.
- **Money.** Each call holds its own limit ($0.30 to $1.50) against the $40 cap in the ledger under
  `HI0`. Extraction was priced on five records first ($0.14); all 74 cost $2.79.
- **Owner spot-check.** 12 items drawn with a fixed seed, written to one private file. Results are
  "spot-check pending" until the owner marks it.

## Results

Written after the run. **Owner spot-check pending:** the 12-item file is written and not yet
marked, so every number below rests on items no person has checked.

69 items, 4 rungs, 2 models, 2 repeats: 1,104 prediction calls. None are missing and every reply
had a readable letter. Every call ran on the pinned model (`claude-sonnet-5-6`, `claude-haiku-5-5`).
Both repeats were run for all 69 items; nothing was cut.

### Leak check

- Pass 1: **10 of 20** written decisions matched the key. Failed (the line is more than 6).
- Every item was stripped again with the stricter instruction. Situations went from about 125 words
  to about 63.
- Pass 2, same 20 items: **6 of 20**. That is 30%, not more than 30%, so it passes, exactly at the
  line. The stop rule (two failures) did not fire. Predictions used the pass-2 text.

In both passes 8 of 20 written decisions matched no option. 4 items matched the key in both passes.
The check cannot tell wording that leaks from a decision that is simply the obvious one.

### Agreement with the key

Share of calls that picked the option the record chose. In brackets: calls, then the 95% interval
from a bootstrap over the 69 items. Chance is 33.3%. Always picking the first-listed option after
the shuffle scores 33.8%.

| Rung | Sonnet | Haiku | Both |
|---|---|---|---|
| `bare` | 67.4% (93 of 138; 56.5 to 77.5) | 56.5% (78 of 138; 45.7 to 67.4) | 62.0% (171 of 276; 52.9 to 70.7) |
| `product` | 76.8% (106 of 138; 67.4 to 85.5) | 52.2% (72 of 138; 40.6 to 63.0) | 64.5% (178 of 276; 56.2 to 72.5) |
| `earlier` | 80.4% (111 of 138; 71.7 to 88.4) | 68.8% (95 of 138; 58.7 to 78.3) | 74.6% (206 of 276; 67.0 to 81.9) |
| `earlier-other` | 73.9% (102 of 138; 63.8 to 83.3) | 61.6% (85 of 138; 50.7 to 71.7) | 67.8% (187 of 276; 59.8 to 75.4) |
| all rungs | 74.6% (412 of 552; 66.3 to 82.4) | 59.8% (330 of 552; 51.1 to 68.1) | 67.2% (742 of 1104; 60.0 to 74.2) |

Differences in points, paired by item, with the same kind of interval:

| Difference | Sonnet | Haiku | Both |
|---|---|---|---|
| `product` minus `bare` | +9.4 (2.9 to 15.9) | -4.3 (-11.6 to 2.9) | +2.5 (-2.2 to 7.2) |
| `earlier` minus `bare` | +13.0 (5.1 to 21.7) | +12.3 (3.6 to 21.7) | +12.7 (6.2 to 19.6) |
| `earlier-other` minus `bare` | +6.5 (-2.2 to 15.2) | +5.1 (-5.8 to 15.9) | +5.8 (-1.1 to 12.7) |
| `earlier` minus `earlier-other` | +6.5 (0.0 to 13.8) | +7.2 (-2.2 to 16.7) | +6.9 (1.4 to 12.7) |

The `earlier` digest held 35.9 records on average and `earlier-other` 31.0, so the same-area
records that `earlier-other` drops are about 5 per item.

### By kind of decision

Both models pooled, lowest first. The interval is over the kind's own items, so it is wide, and for
the two smallest kinds it means little.

| Kind | Items | All rungs (calls; interval) | `bare` | `product` | `earlier` | `earlier-other` |
|---|---|---|---|---|---|---|
| scope | 2 | 50.0% (16 of 32; 37.5 to 62.5) | 25.0% | 75.0% | 50.0% | 50.0% |
| interfaces and contracts | 12 | 51.0% (98 of 192; 32.3 to 68.8) | 52.1% | 47.9% | 54.2% | 50.0% |
| tooling and process | 9 | 56.9% (82 of 144; 40.3 to 73.6) | 47.2% | 58.3% | 63.9% | 58.3% |
| policy and risk | 11 | 57.4% (101 of 176; 38.6 to 75.6) | 47.7% | 54.5% | 65.9% | 61.4% |
| data and state | 7 | 75.9% (85 of 112; 50.9 to 93.8) | 78.6% | 75.0% | 78.6% | 71.4% |
| responsibility placement | 13 | 76.9% (160 of 208; 63.0 to 88.9) | 71.2% | 73.1% | 88.5% | 75.0% |
| build or reuse | 6 | 78.1% (75 of 96; 51.0 to 96.9) | 75.0% | 62.5% | 91.7% | 83.3% |
| failure handling | 5 | 86.2% (69 of 80; 76.2 to 96.2) | 80.0% | 85.0% | 90.0% | 90.0% |
| naming or taste | 4 | 87.5% (56 of 64; 78.1 to 96.9) | 81.2% | 81.2% | 100.0% | 87.5% |

The kinds fall into two groups. Four (`scope`, `interfaces and contracts`, `tooling and process`,
`policy and risk`; 34 items) sit at 50% to 57%. Five (35 items) sit at 76% to 88%. Earlier records
did not move `interfaces and contracts` (52.1% bare, 54.2% with them).

### Items every call missed, and every call hit

- Missed by all 16 calls: **3 items** (interfaces and contracts 2, policy and risk 1).
- Hit by all 16 calls: 14 items, spread over eight of the nine kinds.
- Missed by both models on both `bare` repeats: 11 items (interfaces and contracts 3,
  responsibility placement 2, policy and risk 2, and one each in build or reuse, scope, data and
  state, tooling and process). 2 of those 11 were hit by all four `earlier` calls.

### Between the models and between repeats

- The two models picked the same option in 59.8% of 552 pairs (bare 60.9%, product 55.1%, earlier
  68.1%, earlier-other 55.1%). When they did pick the same option, it was the key 83.6% of the time.
- A model's two repeats picked the same option 84.4% of the time for Sonnet and 79.3% for Haiku.

### Predictions checked

1. **Wrong.** Sonnet on `bare` is 67.4%, above the 45% to 65% range. The range is inside the
   interval (56.5 to 77.5).
2. **Held.** `earlier` is 13.0 points above `bare` for Sonnet (5.1 to 21.7).
3. **Wrong, at the line.** `earlier-other` adds 6.5 points for Sonnet (9 more calls right) and
   `earlier` adds 13.0 (18 more). That is exactly half, not less than half. One call either way
   would decide it, so the runs do not settle this one.
4. **Wrong.** Haiku is below Sonnet by 10.9 points on `bare`, 24.6 on `product`, 11.6 on `earlier`
   and 12.3 on `earlier-other`.
5. **Wrong.** The models agree with each other in 59.8% of pairs. Sonnet agrees with the key 74.6%
   of the time and Haiku 59.8%.
6. **Wrong.** `scope` is the lowest (50.0%), as predicted, but on 2 items. The second lowest is
   `interfaces and contracts` (51.0%), a structural kind. `naming or taste` is the highest (87.5%,
   4 items), not among the lowest. `tooling and process` is third lowest (56.9%). On `bare` alone
   the two lowest are `scope` and `tooling and process` and the highest is `naming or taste`.
7. **Wrong.** 3 items were missed by both models on every rung, not 10 or more.

### Money and time

Ledger, `HI0`: **$11.93 of $40** settled, 1,400 calls, none unsettled, none without a reported
cost.

| Step | Dollars |
|---|---|
| Extraction, 74 records | 2.79 |
| Stripping, two passes | 1.40 |
| Kinds and areas, product description, alias check | 0.13 |
| Leak check, two passes | 0.40 |
| Predictions: `bare` 0.64, `product` 0.79, `earlier` 3.08, `earlier-other` 2.70 | 7.21 |

Of the prediction money Sonnet was $6.87 and Haiku $0.34. About 17 minutes from the first call to
the last. Owner's minutes on the spot-check: none yet.

### Departures from the spec

- 74 records, not about 77 (see "Items").
- The kinds came from a second extractor-side call, not from the per-record extraction, whose labels
  were too coarse to use.
- The predictions ran on the strictly stripped text, about half the length of the first version.
- The scripts are in the private folder, not in `harness/`.

### Limits

- **Not checked by the owner.** If the owner rejects more than 3 of the 12, these numbers rest on
  unverified items.
- **The leak check passed at the line** after failing once. Some of the agreement may be wording
  that still leans. Some of the misses may be constraints the strict strip removed.
- **Options are rebuilt after the fact** by a model from records written after the decision. A
  rejected option may be written so that it reads as the weaker one. A 62% bare rate against 33%
  chance is an upper reading of "predictable", not a clean one.
- **Records are kept current.** Some were amended after later records were written, so a digest can
  carry a detail settled later than the item it is shown with. This favours `earlier`.
- **The kinds are small.** Two have 2 and 4 items. Only the split into a lower and a higher group
  is worth carrying forward, and that split was seen after scoring, not predicted.
- **The kinds were assigned by a model** with one call and not checked by a person.
- **`product` rung:** Sonnet +9.4 and Haiku -4.3 from the same 181 words. The description was not
  checked for decisions it may carry.
- **Records exist only for decisions thought worth writing down.** One person, one product, two
  models, two repeats, one day.
- **Haiku's cost** is as the tool reported it (about $0.0006 a call); it was not checked against a
  price list.
