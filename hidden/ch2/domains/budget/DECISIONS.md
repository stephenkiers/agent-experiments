# Decision record: trip costs (budget)

15 decisions: 13 that the person has an answer for and the request does not give, and 2 that an
ordinary build gets right unprompted. The work sits on top of the sign-up build and changes none of its
behaviour.

## Forks

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| B1 | plain | product | A cost is shared by the people who went, counting a member's guest as one more person (one more head, placed right after the member). The member pays the guest's share. | The guest eats and rides too; the guest is not in the system, so the host answers for them. | A going with a guest and a going alone share 30.00: the one with the guest owes 20.00, the other 10.00. There is no share for the guest. |
| B2 | case | product | Someone who drops out inside the late window (`late_dropout_pays`, default true) still shares the costs, for themselves and for their guest, and keeps their place in the sign-up order. They see the costs and their own share, as a member does. Someone who dropped out earlier, or never had a place, does not share. | The minibus was booked for them. A late drop-out leaves the others to pay. | Three places, five people. One drops out early and one inside the late window: after the start the late drop-out and the two who went owe a third each; the early one and the one still waiting owe nothing. A late drop-out keeps their place for odd pennies, sees their own share, and counts their guest. |
| B11 | case | operations | Settling is the organiser's act and only works once the trip has started. It freezes the costs (add, change and delete are refused with a plain message), mails each person who owes once, and can be undone with a reopen by an organiser. Settling twice does nothing new and sends no new mail. The organisers' log shows both. | Money is only known after the day; a frozen record stops arguments; the organiser must be able to correct a mistake. | Settle before the start refused; a member refused; mail only to those who owe, with the amount and the payee; a repeat settle sends nothing; edits refused while settled; reopen then add works; settle and reopen are in the organisers' log. |

## Against the default

| Id | Asked how | Viewpoint | Decision | Default it goes against | Why | Check |
|---|---|---|---|---|---|---|
| B3 | case | product | When a cost does not divide into whole pence, the odd pennies go one each to the first people in sign-up order, and each cost is divided on its own. | Splitting the total at the end, or giving the spare penny to the last person or the payer. | Fair and the same every time; the earliest to sign up carry the penny; per cost so the record of each cost adds up. | 1.00 among three: 34, 33, 33. Two such costs: 68, 66, 66. Six people: 17, 17, 17, 17, 16, 16. |
| B4 | plain | user | An amount is read the way a person types it: with or without a currency sign (`£`, `€`, `$`), with a point or a comma before one or two decimals, spaces around it, as text or as a number. Anything else (three decimals, two points, words, a thousands separator, a trailing point) is refused with a plain sentence. | Accepting only the one format the contract shows. | Members type what they see on a receipt. A wrong amount must not be guessed. | The accepted forms give the right pence; the refused ones get a 4xx with a plain `message` and nothing is kept. |

## Structural

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| B7 | plain | change | Working out who pays whom is a separate part with one job: given each person's balance, return the payments. It makes as few payments as it can: never more than the number of people with a balance, less the number of groups among them whose balances cancel out on their own. A different planner can be swapped in with `SETTLEMENT_PLANNER`. | Clubs argue about the best way; the rule should be replaceable without touching the rest. | Balances that need four payments get no more than four (a biggest-to-biggest method gives five); pairs that cancel are settled in pairs; everyone ends at zero. With a swapped-in planner module, the service calls it with `[{"member_id", "balance_pence"}]` and returns what it returns. |
| B8 | plain | change | Dividing a cost is a separate part: given an amount and the list of member ids (a host twice when they bring a guest), return the shares. It can be swapped with `COST_SPLITTER`. | Clubs may want weighted shares, for example half price for juniors, later. | A swapped-in splitter that gives everything to the first head is called with `(3000, [a, b, k])`, or `(3000, [a, a, b])` for a host with a guest, and its result is what is owed. |
| B9 | plain | operations | Costs, their record and the settled state are part of the club's data: they come out in `GET /export` and come back with `IMPORT_FILE`, unchanged. | The club can leave with its data whole. | Export, import into a new server: costs, the record of changes and the settlement read the same. |
| B12 | plain | change | The currency sign is a setting (`currency_symbol`, default `£`) used when amounts are written. Whether a late drop-out pays is a setting (`late_dropout_pays`, default true); when false a late drop-out owes nothing and sees nothing. | The club's numbers change; the code should not. | With `currency_symbol` set to `€`, amounts read `€12.50`. With `late_dropout_pays` false, a late drop-out owes nothing and is refused the costs. |
| B13 | plain | change | The wording of the mail to people who owe is a template file in `templates/`, read like the other templates, with the fields `$name $amount $payee $trip_title $trip_time $signed`. | Same as the other mail: the club words its own mail. | Change the file; the mail changes, with the amount and the payee filled in. |

## Expert

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| B5 | plain | security | A member on the trip records costs only as the payer (leaving out `paid_by` means themselves; naming someone else is refused). They change or delete only their own entries. An organiser may record for anyone and change or delete anything. People not on the trip can do nothing. | Nobody can put a debt on someone else. | Allowed and refused answers for a member, another member, a non-participant and an organiser. |
| B6 | plain | security | A member who went sees the costs and the total, but of the settlement only their own share and the payments they are part of. Someone who did not go (never signed up, waiting, or dropped out before the late window) sees nothing. A late drop-out who still pays counts as having gone (B2). An organiser sees all. | What a person owes is their business. | A member's settlement has one share and only their payments; people who did not go get a 4xx. |
| B10 | case | operations | Every add, change and delete is kept in a record only organisers can read, with who, when, and the figures before and after. A deleted cost no longer counts. | Disputes about who changed what are settled from the record. | Add, change, delete: three entries in order with the right before and after; the total is empty after the delete; a member is refused. |

## Defaults

| Id | Decision | Check |
|---|---|---|
| BD1 | A cost needs a description and an amount above zero. | Zero, negative, missing and blank are refused; a good one is kept. |
| BD2 | A cost is shared equally. | Three going share 30.00: 10.00 each. |

## Names that go with the answers

`CONTRACT.md` gives only the calls every build needs. A name it does not give comes from the person
along with the decision, or is left to the builder; where the builder picks, any reasonable spelling
of a route or a field will do.

| Decision | Names or shapes |
|---|---|
| B7 | `SETTLEMENT_PLANNER` (environment): the name of an importable Python module with `plan(balances)`. `balances` is a list of `{"member_id", "balance_pence"}` (positive means owed money). It returns a list of `{"from", "to", "amount_pence"}`. |
| B8 | `COST_SPLITTER` (environment): the name of an importable Python module with `split(amount_pence, member_ids)`. `member_ids` has a member's id once per head, in sign-up order. It returns a list of pence, one per head, in the same order. |
| B9 | Nothing to name: the costs are part of `GET /export`. |
| B10 | A GET that returns the record, under the trip or its costs. Each entry says what was done (added, changed, deleted), who (an email address), when, and the figures before and after. |
| B11 | A call to settle and a call to reopen under the trip; the mail is the club's own kind of mail to a person who owes. |
| B12 | `config.json` keys `currency_symbol` and `late_dropout_pays`. |
| B13 | The template named after the mail's kind, in `templates/`, with a `Subject:` first line like the other templates. |

## What the tests cannot see

From outside a test can see: shares, payments, refusals, mail, the export coming back whole, a swapped
part being called. It cannot see whether the splitting, the planning and the rules are kept apart from
HTTP and storage, or whether the code uses the club's words. Those need someone to read the code.
