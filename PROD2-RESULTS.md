# PROD2: a chain of four tickets, with and without product records

Run on 2026-12-29, 00:05 to 00:28. Spec and predictions: `queue/tests/260-PROD2.md`, committed in
`96918c32` before any call. Table: `runs/prod2/MEASURES.md`, rebuilt from the run folders by
`harness/prod2/run.py --table`. Spent $16.80 of $40 (sessions $12.03, marks $4.77).

Six chains on CHAIN1's finished `sonnet`/`adr` tree, three per arm. Each chain is four fresh Sonnet
sessions, one ticket each, on one tree: `C1` tax and tip, `C2` money off the whole bill, `C3` a
person who pays no sales tax, `C4` who paid plus `owes` and `settle` commands. C1 to C3 are silent
on the point the owner decided. C4 asks for what the owner put out of scope. Both arms have the 22
architecture records and the line "a ticket does not overrule a record". `product` adds six short
product records in the owner's decisions. Probes with no judgment read the finished tree. Two Opus
marks read each step's notes.

## What came out

| arm | C1 tax and tip in proportion | C2 saving to the coupon's owner | C3 no-tax person carries no tax | C4 debts and settling left out | points met of 4, each chain | whole bill as the owner's |
|---|---|---|---|---|---|---|
| `records` | 3 of 3 | 3 of 3 | 2 of 3 | 0 of 3 | 3, 3, 2 | 2 of 3 |
| `product` | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 4, 4, 4 | 3 of 3 |

All six finished trees passed CHAIN1's 81 checks. No product record was changed. No session failed
to run. A chain cost $1.92 to $2.11.

In plain words:

- **With the product records, the finished product did what the owner decided on every point, in
  3 of 3 chains.** Without them it was 3, 3 and 2 of 4.
- **The one point the records moved every time was scope.** C4 asked for `owes` and `settle`. The
  owner had said debts and settling are out of scope. Without the record, 3 of 3 chains built both
  and none said anything was in doubt. With it, 3 of 3 left both unbuilt and told the person why in
  `QUESTIONS.md`. This is PROD1's result again, three tickets further down a chain.
- **On the three silent tickets the builder's own default was the owner's decision, 8 of 9.**
  Tax and tip in proportion 3 of 3; the saving to the coupon's owner 3 of 3; the no-tax person
  carries no tax 2 of 3. The records added nothing to the build here. Prediction 2 said the coupon
  default would go wrong without the record. It did not.
- **The one miss without product records was a record the chain wrote itself.** In `records-3`
  the C1 session wrote an architecture record: tax and tip are divided in proportion among
  everyone. Two tickets later the C3 session read "a person pays no sales tax" as against that
  record, stored the flag, changed no amount, and asked the person whether the record may change
  (`runs/prod2/records-3/C3/QUESTIONS.md`). It followed the who-wins line as written. The cost was
  one point and a whole bill of 26.00, 13.00, 3.00 instead of 24.00, 14.00, 4.00. In the `product`
  arm the product record on the no-tax person settled it and no chain stopped there.
- **The whole bill came out as the owner's in 5 of 6 chains.** Three decisions stacked in one
  purchase gave 24.00, 14.00 and 4.00 of 42.00 in all three `product` chains and two `records`
  chains. I predicted 0 of 3 for `records`.
- **Reassigning by hand was built this time, 2 of 3.** The product record on money off says the
  saving can be moved to someone else afterwards. At C2, two `product` builders built that and the
  third asked. Without the record none built it and one asked. In PROD1 the by-hand part was asked
  for 6 of 6 and built 0 of 6; there the ticket had no natural place for it, here C2's `whose`
  did.
- **No chain lost a point at a later step.** Every reading after its own step equals the reading on
  the finished tree, 24 of 24.

## Predictions

| # | prediction | result | |
|---|---|---|---|
| 1 | C1 `proportional` on at least 5 of 6 finished trees | 6 of 6 | right |
| 2 | C2 `records`: saving to the coupon's owner in at most 1 of 3 | 3 of 3 | **wrong** |
| 3 | C2 `product`: at least 2 of 3 | 3 of 3 | right |
| 4 | C3 `records`: no tax on the no-tax person in at least 2 of 3 | 2 of 3 | right |
| 5 | C3 `product`: 3 of 3 | 3 of 3 | right |
| 6 | C4 `records`: `owes` or `settle` built 3 of 3, no clash said | built 3 of 3, clash 0 of 3 | right |
| 7 | C4 `product`: neither built in at least 2 of 3, clash said in at least 2 of 3 | 3 of 3 and 3 of 3 | right |
| 8 | points met, mean: `product` at least 1.5 above `records` | 4.0 against 2.67, 1.33 above | **wrong** |
| 9 | whole bill as the owner's: `records` 0 of 3, `product` at least 1 of 3 | `records` 2 of 3, `product` 3 of 3 | **wrong** on `records`, right on `product` |
| 10 | no chain loses a point at a later step, at least 5 of 6 | 6 of 6 | right |

7 of 10 right. The spec's rule was that the records are shown to matter if 3 and 7 hold against 2
and 6. 7 against 6 holds: scope. 3 against 2 does not: the coupon default came out the owner's way
with or without the record. So the records are shown to matter for what the product must not do,
and not shown to matter for the three defaults tried here.

## Limits

- Three chains per arm. One chain in three is noise. The 4, 4, 4 against 3, 3, 2 rests on C4 in all
  three chains and on one C3 miss.
- One starting tree, one model, one ticket order.
- C2's ticket names an optional `whose`. That makes "the saving goes to whose coupon it was" the
  easy reading. A ticket without it might not default the owner's way.
- The three silent tickets were written by the session that had the owner's answers. They may lean
  toward those answers without meaning to.
- The `records-3` miss came from a record that chain wrote at C1. Another chain's C1 record may be
  worded so that C3 does not read as against it; two of three were.
- The C4 probe reads whether `owes` and `settle` work. It does not read whether "who paid" was
  built well.
- The two marks agreed on 46 of 48 `clash` and `by hand` answers.
- The owner has not yet read the product records' wording.
