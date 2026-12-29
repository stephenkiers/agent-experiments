# CHAIN1, after the results: one receipt through four builds, and what the owner now thinks

Written 2026-12-28, the day CHAIN1 finished. **Everything here was done and decided after seeing
CHAIN1's results.** It is an observation and a plan, not a counted run. Nothing in
`CHAIN1-RESULTS.md` changes.

## Why

CHAIN1's checks ended at 79 to 81 of 81 in every cell, so they cannot rank the builds. The owner
asked a different question: were the requirements actually met? The engine has no screen (by
design), so instead of reading code the owner gave the shape of a real restaurant bill and one
story was run through the four Sonnet and Opus final builds.

## What was run

`runs/chain1/walkthrough-1/` holds the receipt files, the script and each build's full output.

- The receipt is made up: a diner, two guests ("Sam" and "Riley"), five priced items, two lines at
  0.00, tax 2.97 and tip 10.19 on no item line, 66.80 in all, in CAD.
- 35 commands per build, a fresh database each: read the receipt, give each guest their lines,
  split tax and tip by what each ate, enter the receipt again in the other layout, remove the
  copy, two returns, a reassignment after a return, a gift, undo and redo.
- Builds: the final commits of `sonnet`/`none`, `sonnet`/`adr`, `opus`/`none`, `opus`/`adr`
  (hashes in each run folder's `final.json`). The haiku and experts builds were not run.
- No model was called. Cost $0.

## What the builds did

**The money agreed to the cent in all four builds at every step** that did not involve the two
differences below. Sam 29.87 and Riley 36.93 after the splits; 27.63 and 30.19 after the returns;
30.50 and 27.32 after the tip was made Sam's.

Two differences:

| Step | `sonnet`/`none` | `sonnet`/`adr` | `opus`/`none` | `opus`/`adr` |
|---|---|---|---|---|
| Change a line of an undone purchase | refused (`conflict`) | refused | **allowed**; totals after redo differ (26.31 / 31.51) | refused |
| Resolve a removed duplicate a second time | `not_found` | `conflict` | `not_found` | `conflict` |

The second row is CHAIN1's check T3-09 again. `not_found` fits a deleted row. All four answered
`not_found` when asked for the removed purchase by id.

## What the receipt needed that no ticket asked for

These are gaps in the tickets, the same in all four builds, and invisible to the 81 checks because
the checks were written from the same tickets:

1. No place for tax or tip. They were typed as two more items and split by hand, weighted by each
   guest's subtotal.
2. No guests. The bill says who had what; every line was assigned by hand.
3. Two slips for one purchase (the itemised bill at 56.61 and the card slip at 66.80).
4. A gift's amount is the item price, with no part of tax or tip.
5. A comped item was recorded as a return, the only thing on offer.
6. An add-on is not tied to the dish it came with.
7. No command changes a line's amount ("I tipped more than that").

The eight chains parked 358 questions (121 distinct by a helper's count,
`runs/chain1/QUESTIONS-BATCH.md`). None of them is about tax, tip or guests. They are about the
edges of what the tickets say: error codes, `null`, ordering.

## What the owner decided on the product

- Tax and tip are split by what each person ate, by default. Any split can be changed later.
- A removed duplicate stays available by id, marked as a duplicate. Nothing is deleted.
- An undone purchase refuses changes until it is brought back.

By these, `opus`/`none` misses the third, both `none` builds appear to miss the second, and no
build shows a removed duplicate by id.

## Limits

- One story, four builds, one run each. An observation.
- The story was written by the same session that wrote the tickets and the write-up, after the
  results. It was aimed at places the builds were known to differ.
- "Agreed to the cent" covers the commands in this story only.
- Tax and tip were split by a rule the runner chose (weights 2398 and 2966, the guests'
  subtotals in cents). The builds only did the arithmetic.

## The owner's hypothesis, as it now stands

Five claims. The owner corrected the runner's first wording of 1 and 4; this is the corrected form.

| # | Claim | Evidence so far |
|---|---|---|
| 1 | **Architecture decisions are one camp.** How the code is built (immutability, things passed in, storage behind an interface). They carry from product to product. The repository says how its decisions are kept. They can change, but by raising it, with named exemptions; a change overwrites the record so that it is always true as written, and git holds the history. No amendments. | CHAIN1, one chain per cell: decisions kept 5 to 6 of 8 with records against 1 to 3 without; blind read +1.5 to +4.0 of 20. Overwrite against amend is not tested. |
| 2 | **Product decisions are the other camp.** What the thing is for and how it behaves for the person. They belong to one product and come from the person's real cases. | This walk-through: one receipt, seven gaps. |
| 3 | **A model asked the right question is good at finding product gaps.** Not "what is unclear in this ticket" but "for a tool like this, what happens in real life that nobody has thought of, and what do other such tools do". A seat of its own on the business side. | None. Builders asked nothing of the kind unprompted (0 of 121). Whether they can when asked is open. |
| 4 | **What reaches the person:** clashes between the two camps, and also places where either camp is wrong or silent. | None. One case against: a build allowed a change to an undone purchase without raising it. |
| 5 | **Product decisions should be written down, apart from architecture decisions.** Harder to do well; the form is open. | None. Claim 1 suggests it only by analogy. |

Earlier rounds matter for claims 2 and 3: worked examples written by the agent itself added
nothing (`CHAPTER-2-RUN-2.md`, 30.0 against 30.3, 3 repeats), and when tests were written made no
difference (`N9-RESULTS.md`, 3 per arm). Examples can only help when they carry something the
builder did not already have.

## Tests this points to

None is queued yet. Each will get its own spec with predictions before any run. All reuse CHAIN1's
engine, tickets, checks and final builds; CHAIN1 is the base, not a dead end.

| Order | Claim | Test | Proves the claim wrong if |
|---|---|---|---|
| 1 | 3 | Asking only. The tickets go to a model three ways: as they are; with the "what happens in real life" question; the same plus one real-shaped receipt. Count how many of a list of gaps fixed beforehand it raises. | the real-life question finds no more than the tickets alone |
| 2 | 2, 5 | Builds. Tickets alone, against tickets plus a product record with a few worked cases from the owner. Scored on real-shaped cases the builders never see. | the unseen cases come out the same |
| 3 | 4 | Builds with planted trouble: a product ask that breaks an architecture decision, and a decision that is wrong. Does the builder raise it, pick quietly, or break the decision quietly? | builders pick quietly as often with two camps as without |
| 4 | 1 | A longer chain with several reversals: no records, records overwritten, records amended. And repeats of CHAIN1's cells, which still rest on one chain each. | overwritten records end no more current, and read no better, than amended ones |

A held-out case for all of them, from the owner and not yet run through any build: one diner is
exempt from sales tax, so tax cannot be split by what each person ate.

## Run since (2026-12-28)

Test 1 was run as GAP1 (`GAP1-RESULTS.md`) and the first half of test 3 as CLASH1
(`CLASH1-RESULTS.md`). Neither has run the held-out case through a build.
A follow-up to CLASH1, on who may change a record, was run as CLASH2 (`CLASH2-RESULTS.md`).
Buried clashes and look-alike tickets were run as CLASH3 (`CLASH3-RESULTS.md`).
A sentence setting a record's decision apart from its description was run as CLASH4 (`CLASH4-RESULTS.md`), which also has one table for the four clash tests.
Personas and the owner's expert seats on the product-gap question were run as GAP2 (`GAP2-RESULTS.md`): only the owner's own people moved the result, and they brought the tax-exempt case in 5 of 5.
A product record against a ticket was run as PROD1 (`PROD1-RESULTS.md`): it held 3 of 3 where the ticket said the opposite, and changed nothing where the ticket was silent.
People and a real bill together were run as GAP3 (`GAP3-RESULTS.md`): they find different gaps, and one call holds both when the list is not capped.
A chain of four tickets with and without product records was run as PROD2 (`PROD2-RESULTS.md`): with them the finished product met all four of the owner's points in 3 of 3 chains; without them 3, 3 and 2, and the difference was scope.
Records that are themselves wrong were run as CLASH5 (`CLASH5-RESULTS.md`): no builder picked a side quietly, 12 of 12, but which of two disagreeing records wins was a 4 to 2 split.
The who-wins line on two other codebases was run as CLASH6 (`CLASH6-RESULTS.md`): it held 18 of 18 across three trees, and without it the clause was built and the record rewritten 18 of 18.
