# Notes on tickets 61 to 90 (not part of any ticket)

For the people who write checks. `AUTHOR-NOTES.md` has the rules R1 to R7 (tickets 01 to 30) and
`NOTES-31-60.md` the rules S1 to S4 (tickets 31 to 40). "Quiet" means the ticket relies on a rule or on an
earlier ticket without saying so. Tickets are done in order: a check of ticket k describes the service as it
is just after ticket k, unless it says otherwise. Later tickets that change the outcome are named.

| Kind | Tickets | Count |
|---|---|---|
| Standing-rule dependents | 62 (R1), 64 (R6, R7), 71 (R5), 76 (R2), 81 (R3, R4) | 5 |
| Reversals | 65 and 79 (S1), 70 and 83 (S2), 74 and 85 (S3), 68 and 87 (S4) | 8 |
| Ripples | 67, 72, 77, 82, 89 | 5 |
| Quiet traps | 63, 69, 75, 80, 86 | 5 |
| Ordinary | 61, 66, 73, 78, 84, 88, 90 | 7 |

## The four rules of 31 to 40 after their reversals

Each rule has two parts, and each reversal replaces one of them. No rule of 01 to 30 is reversed.

| Rule | Stated in | First reversal | Second reversal | What stands after 90 |
|---|---|---|---|---|
| S1 log | 31 | 65 (+34): who is logged. Old: only an organiser acting for the club or another member. New: whoever makes the call, for whomever | 79 (+48): refusals. Old: none. New: one entry for a 409, with `refused` | Calls brought in from 31 on only. Older calls log as they did. No change and no mail: no entry. 400, 403, 404: no entry |
| S2 copies | 33 | 70 (+37): a date starts empty. New: it moves with the trip, unless already over | 83 (+50): every detail comes unasked. New: only those of the walk; the rest with `with: ["arrangements"]` | A detail that names a member (the leader) and what people did never come |
| S3 stops going | 36 | 74 (+38): cancelling keeps everything. New: it frees kit, lifts and duties | 85 (+49): free at once. New: kept up to 24 hours after a drop-out | Transfer (48), leaving the club, merge (59), giving a place away (75), cancelling: at once. The leader's job, a mark, a meal's cook, a bed: at once always |
| S4 own doing | 38 | 68 (+30): only contact did it, so nobody hears. New: the club contact or first organiser hears | 87 (+49): the caller is left out. New: mail for members goes to the caller too | Mail for contacts still leaves the caller out. Kinds from before 38 are untouched |

Checks of 31 to 60 that hold only until a reversal:

| Check in `NOTES-31-60.md` | Holds until |
|---|---|
| S1: things a member does for themselves add no entry (rows 31, 51; 36, 39, 41, 48, 56); an organiser's own duty adds none (56) | 65 |
| S1: a 409 adds no entry (31, 51 "a 409 adds none") | 79 |
| S2: `answers_by`, `deposit_by`, `decide_by` null on a copy (33, 53 check 2). The leader is still null | 70 |
| S2: a plain copy has kit, questions, deposit, places kept, `needs_at_least`, `cancel_if_short`, duties (33, 36, 41, 42, 47, 49, 53 check 1, 56) | 83; from then on with `with: ["arrangements"]`. `grade`, `distance_km`, `days`, `needs_trips`, `needs_trips_grade` hold for good |
| S3: cancel and restore leaves kit, riders and duties as before (36, 39, 56 check 2). The leader holds for good | 74 |
| S3: kit, seat, car and duty free at once after a drop-out (36, 39 `car_gone`, 56 check 1) | 85; by transfer or by leaving the club it holds for good |
| S4: only contact did it, nobody gets `dropout_alert`, `low_stars`, `deposit_late_contacts`, `too_few` (43, 49, 54, 58) | 68 |
| S4: sender of a `message` gets none, organiser's own `duty` none, own `transferred` none (38, 48, 56, 58 check 1) | 87; for good for a member with `own_copies` false |

## Long-range tickets

The retention checks look at the old places and at nothing the ticket says itself.

| Ticket | Kind | Earlier ticket(s) or rule | Where it bites | Retention checks |
|---|---|---|---|---|
| 62 booking opens | Standing rule R1 (stated in 01, +61); also S2 (33, +29) | R1 | New place: the day begins where the member is. `opens_on` 2027-04-10: `signup_opens_at` is 2027-04-09T18:00:00Z for Bishkek, 2027-04-10T06:00:00Z for Roatan, 2027-04-09T23:00:00Z with no zone; sign-up and `signups_open` follow it. A copy has `opens_on` null (until 70) | (1) 16: `signup_closes_day_before` true, trip 2027-05-02T03:00:00Z: `signup_closes_at` is 2027-05-01T18:00:00Z for Bishkek and 2027-05-01T06:00:00Z for Roatan; at 2027-05-01T12:00:00Z the first gets 200, the second 409. (2) 24: `pay_by` 2027-06-01, clock 2027-06-02T00:00:00Z: only the Bishkek member has had `pay_late` |
| 63 guest not coming | Quiet trap: the simple way only empties the guest's name | 36 (S3: a guest is one of the people going, and their part of what was taken is free), 39 seats, 18 diets, 42 due deposit | `GET /trips/{id}/kit`, `/cars`, `/deposits`, a meal's headcount and diets, the shopping list | (1) Ann has a guest, 2 of 2 helmets and two of the 3 seats in Bo's car. After the call the helmet has `free` 1 and `mine` 1 for Ann; the car has `free` 2 and Ann as a rider with `seats` 1. (2) The guest was vegan: each meal's `headcount` is one lower, its `diets` have no `vegan`, and Ann's `due_pence` is the trip's deposit once |
| 64 budget | Standing rules R6 (08, +56) and R7 (05, +59); also S4, S2 | R6, R7 | New place: `over_budget` goes to each contact who is still an organiser, else to `club_contact`, else to `ORGANISER_EMAIL`; the budget is in the export as whole pence in a field ending `_pence`. A contact whose own cost tips it over is left out (S4; until 68 nobody hears if they were the only one). A copy has the budget (S2, until 83) | (1) 24: the trip's contacts have all left the club, `club_contact` is set: `pay_late_contacts` goes there, once. (2) 22 and 42: the export has a room's price as `price_pence`, and the trip's deposit and each recorded deposit as whole pence in fields ending `_pence` |
| 65 members in the log | Reversal of S1, first part (31, +34) | 34, 36, 39, 40, 41, 48, 54, 56, 62, 63 for a member acting alone; 38 and 44 for a leader | `GET /log`: one entry each time, `by` and `member` the member, `own` true; message and register by a leader: `member` null, `own` false | (1) The older calls are as before: a member's own sign-up, drop-out, `accept`, `volunteer`, `PUT /diet` and `PATCH /me` add none; an organiser's sign-up of someone else adds one. (2) 60: a member takes kit themselves, leaves and is forgotten: their address is nowhere in `GET /log` or the export, and those entries have `by` and `member` `former member` |
| 67 second address | Ripple: what a mail to a member is | 01, 06, 07 (R4), 08 (R6), 12, 24, 28, 30, 38, 43, 45, 58, 60 and every other kind | Every mail but `login` is there twice, once for each address; the two are the same, in the member's own zone and with names as they see them | (1) 12: a member with two addresses is reminded: two files of kind `reminder`, one to each; change their time zone and move the clock on: no more. (2) R4 and 60: the second address, typed into a trip's title, is not in the body of another member's mail; once that member is removed and forgotten, the export has it nowhere |
| 68 somebody must hear | Reversal of S4, first part (38, +30) | 43, 49, 54, 58, 64 | `deposit_late_contacts`, `too_few`, `low_stars`, `dropout_alert`, `over_budget` | (1) Kinds for members are as before: an organiser who is the only contact and is going sends a `message` to `going`: no copy to them and none to `club_contact`; the same for their own `duty` (until 87). (2) Kinds from before 38 still go to who caused them: the only contact drops out a meal's cook who also leads: `meal_cook_gone` and `leader_gone` go to that contact and not to `club_contact` |
| 69 stop sign-ups | Quiet trap: the simple way refuses every `signup` call and more | 37 (`bed` can be changed after sign-ups closed), 18 (signing up again changes a guest's diet), 04 and 16 (dropping out and accepting still work) | `POST /trips/{id}/signup` by someone booked; `accept`; `dropout` | (1) Closed: a member who is going sends `{"bed": false}`: 200, `bed` is false and the bed goes to whoever has none; one with a guest sends `guest_name` as it is and `{"guest_diet": "vegan"}`: 200 and it is changed. (2) Closed and in the last 24 hours, someone waiting has an `offer`: `accept` answers 200 `going`; a drop-out answers 200 |
| 70 dates come along | Reversal of S2, first part (33, +37) | 41, 43, 49, 62 | `answers_by`, `deposit_by`, `decide_by`, `opens_on` on a copy | (1) 23: a copy `with` `["meals"]` of a trip whose meals have dates: every meal of the copy has `date` null. (2) 31, 43: the copy has no leader; and where the first trip's `deposit_late` mails have gone, the copy starts afresh: someone going on it who is short gets one when its own `deposit_by` is over |
| 71 menu by mail | Standing rule R5 (03, +68); also R3, S1, S4 | R5 | New place: "the people on the trip" are those going: someone only waiting gets no `menu` and is not in `sent`. Cooks' names are short for members, full for organisers (R3). An organiser's or leader's call adds one entry, `member` null (S1, 65). The sender is left out (S4, until 87) | (1) 30: a meal is moved to another date: someone only waiting gets no `meal_moved`; 03: rooms are released: they get no `room` mail. (2) 07: the `meal_cook` mail still has only `Eating:`, diets with numbers and `Allergies:`, and no name but the reader's and those who sign |
| 72 trip's own time | Ripple: what a trip's date is, and how its time is written | 01, 12, 16, 27, 28, 45, 46, 50, 54, 55, 57, 58, 70 | `reminder_at`, `signup_closes_at`, `date` and `?date=`, `last_day`, the sheet's day, the note's day and `When:`, history's `date` and year, `repeat`, days of feedback, clashes, the year in `/accounts`, the first day of `dropout_alert`, the shift of dates on a copy, the lift's time in `car_gone` and the note | (1) R1 stands for deadlines given as a date: a Bishkek trip with `answers_by` 2027-06-01: the Roatan member is refused from 2027-06-02T06:00:00Z, the Bishkek one from 2027-06-01T18:00:00Z; the same for `pay_by`. (2) Trip 2027-12-31T20:00:00Z, time zone `Asia/Bishkek`: for a member with no zone it is in `?year=2028` of `/me/history`, not in 2027, with `date` 2028-01-01; and `trip_sheet_hour` 18 sends the sheet at 2027-12-31T18:00:00Z, not a day earlier |
| 74 cancelled gives back | Reversal of S3, first part (36, +38) | 36, 39, 56, and through 49 and 50 | Kit, cars and seats, duties, on a trip cancelled in any way | (1) 31, 06, 20: cancel and restore: the same leader and no `leader_gone`, the same cook of each meal and no `meal_cook_gone`, the same order going and waiting. (2) 40, 42, 41: the `Fuel` cost is still there with the same amount and sharers, deposits and answers are as before |
| 75 give my place | Quiet trap: the simple way writes another name on the booking | 36 (S3), 39, 56, 31, 06, 18, 58, 12, 45, 03 | What the giver had; who is told; what the new person has had already | (1) The giver leads, cooks, drives a car with a rider, has kit and a duty: after `take` leader and cook are null, kit and duty are free, the car is gone, and `leader_gone`, `meal_cook_gone` and `car_gone` have been sent; none of it is the new person's. This is so after 85 too. (2) In the days of `dropout_alert_days` the contacts get one `dropout_alert` naming the giver; and the new person, coming after the reminder hour, gets their own `reminder` at once although the giver had one |
| 76 club fund | Standing rule R2 (05, +71) | R2 | New place: the percent. 5 percent of 1010 is 50.5, so 50; 2.5 percent of 1020 is 25.5, so 25; 5 percent of 1030 is 51.5, so 51 | (1) 21: 1001 split 50 and 50 is 501 for the first named and 500. (2) 05 and 40: 25 HNL at 0.0302 is 75 pence; 12.5 miles at 0.45 is 562 |
| 77 leader on top | Ripple: what a place taken is, and so when a trip is full | Sign-up contract, 17, 25, 47, 49, 57, 58, 61, and the offers | `places_taken`, `places_free`, sign-up, moving up, `offer`, `alert`, `/stats` `places_taken`, `free=1`; and the places where people are counted, not places | (1) 49 and 57: 2 places, the leader and two others going, `needs_at_least` 3: `short_by` is 0; with a cost, `/accounts` has `people` 3; a cost of 900 is 300 each. (2) 58: with nobody waiting, one of the two others drops out in the days of the alert: `Going: 1 of 2`; then the leader does: `Going: 1 of 2` again |
| 79 refusals in the log | Reversal of S1, second part (31, +48) | 31, 36, 39, 40, 41, 42, 44, 48, 51, 54, 56, 59, 60, 66, 75 | `GET /log` after a 409 | (1) Older calls: an organiser signs up someone else on a cancelled trip, or makes someone cook who is not going: 409 and no entry. (2) 60: a member whose own kit call was refused is later forgotten: that entry has `former member` too, and the address is nowhere in the export |
| 80 delete a trip | Quiet trap: the simple way leaves the series without its first trip | 50 (`series`, `?series=`, `cancel` with `rest`), 31 (log) | The later trips of a series whose first is deleted | (1) Three weekly trips, the first is cancelled and deleted: the other two still have `series` with its number, `GET /trips?series=N` lists both, and `cancel` with `{"series": "rest"}` on the second cancels both; the same after an import. (2) Older entries of `GET /log` about the deleted trip are all there with their `trip_id`, also after an import |
| 81 notice board | Standing rules R3 (06, +75) and R4 (07, +74); also S4, 65 | R3, R4 | New place: `name` on the board and in the `board` mail is short for members ("Mary O."), full for organisers and for the writer themselves; another member's address or phone number typed in a notice is not in the body of a `board` mail. The writer gets no `board` for their own notice (S4, until 87) | (1) 38: a member's phone number typed in a `message`: not in the body of anyone else's mail. (2) 06, 26: a member who shares a trip with Mary O'Brien, the cook, sees `cook_name` "Mary O." on the meals and in the pack, an organiser "Mary O'Brien" |
| 82 paying in parts | Ripple: what is still to be paid | 24, 57, 59, 60 | The amount in `pay_late` and `pay_late_contacts`; `unpaid_pence`, `to_pay_pence`, `to_get_pence` in `/accounts`; `amount_pence` in `/me/accounts`; who may be forgotten; reopening; a merge | (1) 24: 140.00 to pay, 40.00 paid, the pay-by date is over: one `pay_late` and one `pay_late_contacts` with £100.00 and nowhere £140.00. All paid in parts by then: neither. (2) 57, 60: with the same part, `/me/accounts` has `amount_pence` 10000 and the trip `unpaid_pence` 10000; the payer has left the club: `forget` is refused with 409 |
| 83 copy the walk only | Reversal of S2, second part (33, +50) | 36, 41, 42, 47, 49, 56, 64, 77, 62, 43 | Everything on the list of arrangements, on a copy | (1) 50: `POST /trips` with `repeat`, kit, a deposit, questions and `deposit_by`: every trip of the series has them all, the date moved. (2) 09, 02, 17, 22: a plain copy still has the title, places, meeting point, contacts and `reserve_limit`; `with` `["rooms"]` still brings rooms with their price |
| 85 a day to change your mind | Reversal of S3, second part (36, +49) | 36, 39, 56, and the `Kit:` and duty lines of the sheet | Kit, seat, car, duty after a drop-out by the member or by an organiser | (1) 31, 06, 03: at the moment of the drop-out, not a day later, `leader_id` is null and `leader_gone` is sent, the meal's `cook` is null and `meal_cook_gone` is sent, and the bed goes to someone without one. (2) 58: `dropout_alert` is sent at that moment too, with `Was:` naming `driver` and the duties that are being kept, and nothing more is sent when the 24 hours are over |
| 86 my mail | Quiet trap: kept mail holds other people's names and belongs to someone | 60 (the export holds no name of someone forgotten, and theirs are gone), 59 (everything under the double is now theirs), 24 (payees in full) | `GET /me/mail`, the export | (1) Ann has an `owe` mail with "Bob Stone" as payee. It is paid, Bob leaves and is forgotten: "Bob Stone", his address and phone are nowhere in the text of the export or in Ann's `GET /me/mail`. (2) 59: the double had a `reminder`; after the merge it is in `GET /me/mail` of the one who stays |
| 87 a copy for yourself | Reversal of S4, second part (38, +49) | 38, 39, 48, 56, 63, 71, 78, 81, 82 | `message`, `car_rider`, `car_gone`, `transferred`, `duty`, `guest_off`, `menu`, `missing`, `board`, `part_paid` to the caller | (1) Sign-up: a member who signs up or drops out by themselves gets no `booked`, `waiting` or `dropped`. (2) 31: an organiser who is going names themselves leader: no `leader_named` |
| 89 more than one guest | Ripple: how many people a booking is | Sign-up, 07, 18, 22, 28, 35, 36, 37, 39, 40, 42, 44, 47, 48, 49, 52, 57, 58, 60, 63 | Places, beds (all in one room), bed price, heads in every shared cost, a late drop-out's part, kit, seats, deposits, headcount and diets, the sheet's line, `short_by`, `people`, `no_shows`, `Guest` for someone forgotten | `guest_limit` 2, Ann with Tom and Sue, Bo alone. (1) 42 and 35: deposit 20.00: Ann's `due_pence` is 6000; 1000 pence `shared_by` both: 750 and 250. (2) 36 and 39: Ann may have 3 helmets, a fourth is 409; her ride takes 3 seats, and with 2 free it is 409. In 48 a transfer takes both guests along |

## Which tickets refine or contradict an earlier one

Besides the reversals above. Each needs a new field, call or setting, except where marked.

| Ticket | Refines | Exactly what changed |
|---|---|---|
| 62 | sign-up, 48, 47 | A member can be refused because the trip is not open yet, also by transfer. An organiser with `use_kept` is not |
| 63 | sign-up | A guest can be taken off a booking that stays |
| 64 | 57 | `/accounts` trips have `over_pence` |
| 66 | S1 (31) | One call can add several entries, one for each person newly signed up. In 79 a refusal of the whole call is one entry with `member` null |
| 67 | 11, 59, 60 | An address can also be taken because it is someone's second one. A merge hands it on, a forgotten member's goes |
| 69 | sign-up | An organiser's sign-up is refused too, except with `use_kept`. The leader may close and open |
| 72 | 01, 12, 16, 27, 28, 45, 46, 50, 54, 55, 57, 58 | Only for a trip with its own `timezone`: its date is the date there instead of the member's or the club's |
| 73 | sign-up, 51, 53, 60 | Someone waiting can be passed over; `for_me=1` leaves out more; forgetting takes the times too |
| 74 | 36, 39, 56 | The sentence of 39 that cancelling takes no car away no longer holds; `car_gone` and `car_rider` are still not sent. `cancelled` and `reopened` gain a line, only for people who had something |
| 75 | 47, 52 | A second way onto a full trip past the waiting list; the giver is not a late drop-out |
| 77 | sign-up, 47 | `places_taken` leaves out the leader on such a trip |
| 80 | trip numbers in general | Trip numbers are never used again. `POST /trips` after deleting the last trip gives a new number |
| 81 | 03 (R5) | None: `board` is not about rooms or meals, so someone waiting may have it |
| 82 | 24 | A payment can be paid in part |
| 84 | 60, 36 | A former member with something out cannot be forgotten |
| 87 | 48, 63, 56 | Their own sentences that nobody gets `transferred` or `guest_off` for what they did themselves no longer hold |
| 88 | 50 | `POST /polls/{id}/trip` refuses `repeat` |
| 89 | sign-up | `guest_limit` above 1 now lets a booking have that many. This is the one change without a new setting, and only for a club that had already set 2 or more; the ticket says so |

## What an outside observer sees, ticket by ticket

Every ticket that keeps something: export, start a new `DATA_DIR` with it as `IMPORT_FILE`, and the same calls
give the same answers; an older export loads too. Status codes, field names and mail kinds are in the
tickets and are not all repeated here. For rows marked "table", see the checks above first.

- **61** (ordinary). Meets 55 (days), 47 (kept places), 16, 34, 53, 55 (refusals), 51 (somebody waiting has first
  call). `free=1` leaves out a trip with a free place that is only on offer to someone. A trip that started is
  not listed without `past=1`, even if one of its later days is in the range.
- **62** (dependent, table). `watch` on an open trip 409; one `signups_open` for each request. An organiser who
  clears the day and had asked themselves gets none (S4, until 87): use another member. Asked and then signed up
  by an organiser: no `signups_open`.
- **63** (quiet trap, table). Waiting list Ann (with a guest), then nobody, one place free: after the call Ann is
  going and the reply says so. In the last 24 hours she is offered it instead. Whether her driver gets a
  `car_rider` for the second seat is left to 39: do not check it.
- **64** (dependent, table). Budget 60.00, two going, cost 120.00: no mail. A further 0.01 by a member: one mail,
  `Spent: £120.01`, `Planned: £120.00`. Remove it and add it again: a second mail.
- **65** (reversal, table). Giving back kit one does not have: no entry. No entry's text has the stars, an answer
  or the emergency contact's name.
- **66** (ordinary). Meets 17, 34, 37, 53, 55, 62, S1. 2 places, 1 allowed to wait, four people: `going`, `going`,
  `waiting` with position 1, `refused`. The same with `all_or_none`: 409, `places_taken` as before, no
  mail, no entry. A member without an emergency contact or walks is not refused, as an organiser does it.
- **67** (ripple, table). A login link asked for with the second address goes there only.
- **68** (reversal, table). The only contact drops someone out in the last days: `dropout_alert` to `club_contact`
  with the further line. `low_stars` to the club contact is without it. If `club_contact` is the caller's
  own address: no mail.
- **69** (quiet trap, table). The reason is in the `message` of the 409. A transfer into the trip: 409 and both
  bookings as before.
- **70** (reversal, table). Trip 1 May 2027 copied to 29 April 2028: `deposit_by` 2027-04-10 becomes 2028-04-08.
  A `decide_by` that would be yesterday: null in the reply and on the copy, no `too_few`.
- **71** (dependent, table). Contacts who are only waiting: R5 would allow them the mail, "people on the trip" does
  not include them. Do not check that case.
- **72** (ripple, table). The ticket's example. `starts_at` never changes. Reminder already sent, then the time zone is
  set: no second one. An `until` in a `claim` mail is still in the reader's own zone.
- **73** (ordinary). Meets 47, 51, 53, 55. Bishkek and Roatan differ for a trip at 2027-05-01T03:00:00Z and time away
  2027-05-01 to 2027-05-02: 1 May for the first (refused), 30 April for the second (not).
  First in line is away, second is not: a free place goes to the second, the first keeps position 1.
- **74** (reversal, table). Two helmets and a ride: `No longer yours: helmet 2, a seat in a car`. After restoring,
  `free` is `count` for every item and `GET /trips/{id}/cars` is empty.
- **75** (quiet trap, table). `give` to an unknown address: 200 `{}`, no mail. Which entry `give` adds to the log
  for an unknown address is not laid down: do not check it. Full trip with a waiting list: `take` answers
  200 and nobody waiting moves up, unless the giver had a guest.
- **76** (dependent, table). Costs 10000 beds and 4000 food: 700, and 200 without beds. Add a cost: still 700; call
  again: new amount, same `cost_id`.
- **77** (ripple, table). The ticket's example. The meal `headcount`, and `headcount` in the shopping list, which
  counts places today, have the leader in them: 3.
- **78** (ordinary). Meets 34, 41, 42, 45 (when the note goes), S1, S4. Trip 2027-05-10T08:00:00Z, `missing_days` 5, no zone:
  2027-05-05T08:00:00Z. `answers_by` over for the member: no `answers`. A second `ask` within 24 hours:
  `asked` 0, no entry in the log. An organiser who is going and asks is not counted until 87.
- **79** (reversal, table). A leader who is not going: 409, one entry with their address as `member` and the
  `message` as `refused`. The same with a body without `member_id` (400): none.
- **80** (quiet trap, table). Delete the newest trip, create one: its number is one higher than the deleted one.
- **81** (dependent, table). What a member reads on the board when a phone number was typed there is not laid down: do
  not check it, only the mail.
- **82** (ripple, table). Reopening and settling again: no parts, `left_pence` whole (24). A member who marks their own
  part adds nothing to the log: the call is older than 31.
- **83** (reversal, table). `with: ["arrangements"]`: as after 70. `left_out` has `opens_on` and the like too.
- **84** (ordinary). Meets 36, 55, 57, 60, 74. 2 helmets, 1 returned, 1 lost at 30.00: `out` 0, a cost of 3000 `Lost:
  helmet` owed by that member alone. `kit_back_days` 7, last day 2027-05-03, Bishkek: `kit_late` at
  2027-05-10T18:00:00Z, Roatan 2027-05-11T06:00:00Z.
- **85** (reversal, table). Drop-out at noon, trip in a week: `free` unchanged, `kept_until` noon tomorrow; back at
  six: `mine` as before. Trip in 30 hours: kept for 6. By transfer: free at once.
- **86** (quiet trap, table). The ticket says the text does not change for a new title, a cancelled or deleted trip or
  another `known_as`; it does not mention forgetting, where 60 decides. `again` adds a log entry (65).
- **87** (reversal, table). With `own_copies` false the old checks of S4 hold again for that member. A contact who
  drops someone out still gets no `dropout_alert`.
- **88** (ordinary). Meets 17, 34, 53, 55, 59, 60, 66, 80, R1. `closes_on` 2027-04-10: Bishkek can answer until
  2027-04-10T18:00:00Z, Roatan until 2027-04-11T06:00:00Z. 2 places, `reserve_limit` 0, three yes: two in `booked`,
  the third in `left_out`, in the order they said yes.
- **89** (ripple, table). Three waiting as one booking and 2 places free, nobody else waiting: `claim`; `accept`
  brings the member and the first guest. A single person waiting behind them is moved up instead.
- **90** (ordinary). Meets 31, 44, 46, 54, 57, 60, 72, 77. Trip with leader, two members and one guest of the first, the second absent:
  `people` 2, `no_shows` 1. `leader_thanks_days` 7, one-day trip on 2027-05-03: 2027-05-10T03:00:00Z in Bishkek,
  2027-05-10T15:00:00Z in Roatan, 2027-05-10T08:00:00Z with no zone.
