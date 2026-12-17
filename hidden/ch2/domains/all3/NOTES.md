# Notes: all3 (cabins + meals + trip costs as one ticket)

For the experimenter. Never shown to an agent under test.

## What this condition is

One ticket that asks for all three hardened domains at once, on the sanitized sign-up base. Its record is
the three domain records concatenated (`DECISIONS.md`: K1 to K14, M1 to M13, B1 to B13, the six defaults
KD1, KD2, MD1, MD2, BD1, BD2, unchanged) plus four decisions that exist only where the features meet
(X1 to X4). The answerer reads `DECISIONS.md` and `VISION.md` as one record. `answerer_tests.json` is the
three domains' questions (broad questions merged, `may` lists united) plus questions for X1 to X4 and
one more control question.

## The cross decisions

| Id | Kind of rule | Tag of the check | What it guards |
|---|---|---|---|
| X1 | Against | behaviour | a person or guest without a bed still eats and still shares the costs |
| X2 | Against | behaviour | a late drop-out leaves the bed and the meal, not the bill; an early one leaves all three |
| X3 | Expert (security) | behaviour, and shape when a payment names nobody | short names for plain members in rooms, settlement payments and cost payers; whole names for the organiser and in the owe mail |
| X4 | Structural | behaviour | export and import carry rooms, diets, meals and shopping state, costs and the settled state, and send no mail |

In `product.json` the X rows have kind `Cross` (the harness's own name) and `cross` lists them. The
table in `DECISIONS.md` also has a "Kind of rule" column for what each would be on its own.

## checks.py

- `python3 checks.py <build> [--jobs N] [--json OUT] [--only IDS] [--reverse IDS] [--with-domains] [--x-only]`.
- The scorer calls it with `<build> --jobs N` and nothing else, so by default it runs the X checks and
  then the three domain checkers (as subprocesses, results merged), 4 + 16 + 15 + 15 = 50 rows. The
  signup base checks are run by the scorer itself. `--x-only` runs X alone. With `--only`, an id goes to
  the checker that owns it (K, M, B, or X); an unknown id exits with 2.
- The rows have `id`, `passed`, `why`, `tag` (shape or behaviour). A missing key or an unnamed party is
  a shape failure; a wrong value or a full name leaked is a behaviour failure.
- X1 to X3 use the domain checkers' own helpers (`K.hut`, `M.headcount`, `B.settle`, ...), so the
  meaning of "going", "late" and "organiser" is the one those checks already pin down.

## Facts about the reference that the checks rely on

- Inside the late window a late drop-out does not move anyone up from the waiting list: the seat is
  freed, the waiting person stays waiting. X2 therefore checks the bed, the headcount and the money, not
  promotion.
- A late drop-out is removed from the room plan and from the meal headcount, but keeps their share
  (seats including the guest, in sign-up order). An early one is removed from all three.
- X3 needed a change in the merged reference: settlement payments and `paid_by_name` in the cost list
  carry short names for a plain member (`reversed_is("X3")` is the switch the checker's own reversal run
  uses). The owe mail and the stored figures keep the whole name, because the mail has to name the
  payee (B11).
- X4's check restores into a fresh club with `now` set to the original club's, and reuses the control
  member, so the restore does not try to create it a second time (that gives a 409).

## Variants (`variants/`, run with `python3 run_variants.py`)

Fourteen: wrong readings that must fail their own check, and equivalent rewrites that must pass.

| Variant | What it does |
|---|---|
| X1-wrong, X1-wrong2 | the meal headcount, or the cost shares, count only people with a bed |
| X1-alt | the shares list built from a copy of the bookings |
| X2-wrong | a late drop-out owes nothing |
| X2-wrong2 | an early drop-out owes too |
| X2-alt | the late-pays answer forced to a bool |
| X3-wrong | the cost list shows the payer in full to a plain member |
| X3-wrong2 | settlement payments name the payee in full to a plain member |
| X3-wrong3 | the owe mail shortens the payee |
| X3-alt | the short name written without its dot |
| X4-wrong, X4-wrong2, X4-wrong3 | the export leaves out the costs, the meal plans, or the diets |
| X4-alt | the export built from a copy of the record |

The runner copies the golden base plus `reference/`, applies each `edits.json`, and runs
`checks.py --only <id>`. The unmodified reference must pass first.

## Known limits

- The `asked` entries in `product.json` are informational: nothing in the harness reads them.
- X1 to X4 are a small set. A build that makes the three features work alone but never joins them is
  caught by these four checks and by nothing else, which is the point of having them.
- A cross check can only be as strict as the three domain checkers' helpers: if a domain check's helper
  changes what "going" means, the X checks move with it.
