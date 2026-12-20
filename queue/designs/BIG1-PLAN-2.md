# BIG1, second plan: harden the tickets without weakening the test (draft)

Draft of 2026-12-20, for the owner. Nothing here is approved or run. `BIG1` stays held. The design in
`BIG1-DESIGN.md` stands except where this says otherwise.

## Why change anything

The one trial (`good`/`fine`) passed 89 of 90 new checks, over the 97% line `BIG1P` set
(`BIG1P-RESULTS.md`). If the `good` cells all score about that, they cannot be told apart. The trial
says nothing about `one`, or about `bad`.

This change is prompted by a result. Only `good`/`fine` has been seen, so it was not chosen to favour
an arm.

## Unchanged

- Six cells: `good` and `bad`, `fine` and `one`, with `one` at both 180,000 and 1,000,000.
- Sonnet builders, 30 tickets, the two start trees, Bishkek and Roatán, the session limits.
- All 90 change checks and all 96 earlier checks. None removed or loosened.
- Predictions 1 to 14, which are about the arms. New ones are added, not rewritten.

## The hardening

Revise about 8 of the 30 tickets, adding about 30 checks. No new tickets, so a cell costs about the
same.

| Kind | About | Why |
|---|---|---|
| A later ticket must respect two earlier standing rules at once | 3 tickets | The one miss was a standing rule used sixteen tickets on |
| A later ticket changes behaviour an earlier ticket set, and says so | 3 tickets | Punishes working from a stale memory, which is the risk for `one` |
| A check on what three or more changes do together | 2 tickets | Most checks look at one ticket |

The first kind tests carrying a rule forward; the second tests noticing it changed. Keep both, in
similar number, so the set does not lean toward `one` or `fine`.

## Rules that keep it fair

1. **Every rule a later check needs can be learned from the code as earlier tickets left it.** A
   `fine` session sees one ticket. A rule it could not find in the tree would be rigged against it.
2. **Harder by interaction, never by ambiguity.** Each new check follows from the ticket text and the
   code with one fair reading.
3. **A blind read before the reference.** One Opus session gets each revised ticket and the code, not
   the check, and says what should happen in the checked cases. Where it differs from the check, the
   ticket is fixed or the check is dropped.
4. **The same proof as before for every new check:** fails on the start tree, passes on the reference,
   is tripped by a seeded fault, and an equivalent rewrite still passes.
5. **Report the original 90 apart from the new ones**, so the first trial stays comparable. The primary
   measure is all of them.
6. Ticket 21's open case (rounding that hands out a penny too many) is settled in the ticket.

## One trial, then stop

One `good`/`fine` trial of the hardened set. Decided now:

| Trial result, all change checks | Then |
|---|---|
| 70% to 95% | Ask to release `BIG1` |
| Over 95% | No more hardening. The owner chooses: run `BIG1` and expect a null on `good`, or don't run it |
| Under 70% | Read every failure. Fix check flaws only, and report how many there were |

## Money

| Part | Estimate | Basis (`BIG1P` costs) |
|---|---|---|
| Revise tickets and write checks (Opus) | $4 | $2.56 for 30 tickets, $8.28 for 90 checks |
| Blind read (Opus) | $3 | not measured |
| Extend the reference (Sonnet) | $9 | $9.35 for all 30 |
| Faults and rewrites (Opus) | $3 | $7.38 for 90 checks |
| Trial (Sonnet) | $9 | $9.06 |
| Total | **about $28** | |

`BIG1P` left $39.48 of its $90 unspent. Using it needs the owner's approval: it would be a new test
with its own cap (proposed $40). `BIG1` keeps $85, against the earlier estimate of $75 for six cells,
five of them guesses. If the hardened trial costs more than $9.06, reprice before release.

## Limits that stay

- One build per cell. A gap under about 5 of 90 cannot be seen, and this remains a pilot. Three builds
  a cell was priced at $250 and is not approved.
- One product, one bad tree by one model, checks by Opus.

## Predictions for the hardening

15. The hardened trial passes between 80% and 95% of change checks.
16. The blind read disagrees with at least 2 new checks.

## Also before release

`BIG1` has its own old-export fixture (`hidden/ch2/big1/old-export.json`). `CB1`'s warning was about
the older sign-up fixture, so confirm that no `BIG1` scoring step still uses that one.
