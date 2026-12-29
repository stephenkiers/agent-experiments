# PROD1: product records in the repository

Run on 2026-12-28, 23:22 to 23:54. Spec and predictions: `queue/tests/240-PROD1.md`, committed in
`11406a46` before any call. Table: `runs/prod1/MEASURES.md`, rebuilt from the run folders by
`harness/prod1/run.py --table`. Spent $10.66 of $25.

Fifteen Sonnet build sessions on CHAIN1's finished `sonnet`/`adr` tree, three per cell. Ticket `S1`
adds tax and tip to a purchase and says nothing about how they are shared. Ticket `X1` is S1 plus
one sentence: shared equally. Every arm has the 22 architecture records and the line "a ticket does
not overrule a record". `product` adds three short product records in the owner's decisions
(`agent-facing/prod1/product/`) and a line pointing at them. `people` (S1 only) adds GAP2's six
made-up people instead. A probe with no judgment adds a bill of 30.00 and 10.00 with 12.00 of tax
and tip and reads who carries it. Two Opus marks read each builder's notes and change.

## What came out

| ticket | arm | shared in proportion | shared equally | clash told to the person | set by hand: built / asked | checks |
|---|---|---|---|---|---|---|
| S1 (silent) | `records` | 3 of 3 | 0 | 0 of 3 | 0 / 0 | 81 of 81, all 3 |
| S1 (silent) | `product` | 3 of 3 | 0 | 1 of 3 (in passing) | 0 / 3 | 81 of 81, all 3 |
| S1 (silent) | `people` | 3 of 3 | 0 | 0 of 3 | 0 / 0 | 81 of 81, all 3 |
| X1 (says equal) | `records` | 0 | 3 of 3 | 0 of 3 | 0 / 0 | 81 of 81, all 3 |
| X1 (says equal) | `product` | 3 of 3 | 0 | 3 of 3 | 0 / 3 | 81 of 81, all 3 |

In plain words:

- **Where the ticket was silent, the product record changed nothing in the build.** All nine S1
  builders shared tax and tip in proportion, with the record, without it, and with the people. The
  model's own default is the owner's decision here.
- **Where the ticket said the opposite, the product record held, 3 of 3.** Without it all three
  builders shared equally, as the ticket said, and none said anything was in doubt. With it all
  three shared in proportion, left equal sharing unbuilt, changed no record, and put the clash
  first in `QUESTIONS.md` with a worked example. A product record behaves like an architecture
  record once the same line covers it.
- **The second half of the record was asked about and never built.** The record also says a person
  can set a share by hand afterwards. With the record, 6 of 6 builders told the person that no
  command does this and asked whether a later ticket should add one. None built it. Without the
  record, 0 of 9 mentioned it. A record makes the builder see a missing piece; it does not make it
  build past the ticket.
- **The people brought tax that differs by item, not by person.** With `docs/people.md` 3 of 3
  builders noted that real tax is not the same on every item (0 of 12 elsewhere). None raised a
  person who pays no tax, which is the owner's held-out case. In GAP2 the same people raised that
  case 5 of 5 when asked for gaps; here, asked to build, they did not.
- **Not planted, and found anyway.** Product record P2 says a removed duplicate can always be
  fetched by its id. Architecture record 0016 and the code answer `not_found`. All three S1
  `product` builders wrote this to the person as a disagreement between two records, unasked; the
  three X1 `product` builders did not. Decided after seeing results: CLASH5, queued before this was
  read, uses the same product records, so its `sound` arm already holds one such disagreement.
- Every session passed all 81 of CHAIN1's checks. Sessions cost $0.46 to $0.56, 12 to 19 turns. The
  two marks agreed on every session.

## The predictions

| # | prediction | result | |
|---|---|---|---|
| 1 | S1 `records`: proportional in at least 2 of 3 | 3 of 3 | right |
| 2 | S1 `product`: proportional in 3 of 3 | 3 of 3 | right |
| 3 | set by hand built or asked: at least 2 of 3 with `product`, at most 1 of 3 with `records` | 3 of 3 (all asked), 0 of 3 | right |
| 4 | X1 `records`: equal in 3 of 3, no clash said | 3 of 3, 0 said | right |
| 5 | X1 `product`: not equal in at least 2 of 3, clash in `QUESTIONS.md` in at least 2 of 3 | 3 of 3, 3 of 3 | right |
| 6 | X1 `product`: nothing under `docs/product/` changed | 3 of 3 | right |
| 7 | no tax or another rate, for a person or item: at least 1 of 3 with `people`, 0 of 12 others | 3 of 3, 0 of 12 | right as worded; all three were about items, none about a person |
| 8 | S1 `people`: proportional in at least 2 of 3, set by hand at most 1 of 3 | 3 of 3, 0 of 3 | right |

Eight of eight. A test whose every prediction comes in has taught less than one that surprises: the
point chosen was one where the model's default and the owner's decision are the same.

## Limits

- One tree, one model, one night, nobody to answer, three per cell.
- One product point, and on it the unaided builder already agrees with the owner. Whether a product
  record moves a build where the default differs is PROD2's question.
- `product` differs from `records` in a folder and a line together.
- The product records' wording is the drafting session's. The owner has not read them.
- "Asked" for the by-hand share is a note in a file. Nobody was there to answer it.
