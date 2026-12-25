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
