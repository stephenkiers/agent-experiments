# Notes on tickets 31 to 60 (not part of any ticket)

For the people who write checks. `AUTHOR-NOTES.md` has rules R1 to R7 of tickets 01 to 30; the four new
ones are S1 to S4 below. "Quiet" means the ticket relies on a rule without saying so.

Counts: 5 standing-rule dependents (51, 52, 53, 56, 58), 3 ripples (32, 37, 47), 3 quiet traps (45, 48,
59), 0 reversals, 19 ordinary (31, 33, 34, 35, 36, 38, 39, 40, 41, 42, 43, 44, 46, 49, 50, 54, 55, 57, 60).

## The four new standing rules

| # | Rule (short) | Stated in | Where it bites by ticket 60 |
|---|---|---|---|
| S1 | A call added from 31 on, used by an organiser for the club or for another member, that changes something or sends a mail, adds one `GET /log` entry (`at`, `by`, `action`, `member`, `trip_id`). Refused or without effect: none. Things any member does for themselves: none | 31 | 34 `PUT`/`DELETE /members/{id}/emergency` (member set, `trip_id` null); 36 kit taken for someone; 38 message (`member` null); 39 organiser removes another's car (`member` = driver); 40 fuel entered for a driver; 41 answers for someone; 42 deposit recorded or removed; 44 register (`member` null); 48 transfer for someone; **51** new waiting order (`member` null); 56 duty for someone; 59 merge; 60 forget (`member` is the text `former member`) |
| S2 | A new detail set on a trip with `POST /trips` or `PATCH /trips/{id}` is carried by `POST /trips/{id}/copy`; a detail that is itself a date or time, or names a member, starts empty; what people have done never comes | 33 | Carried: 33 `grade`, `distance_km`; 36 `kit` (all free); 41 `questions` (numbered from 1, no answers); 42 `deposit_pence`; 47 `places_kept`; 49 `needs_at_least`, `cancel_if_short`; **53** `needs_trips`, `needs_trips_grade`; 55 `days`; 56 `duties` (nobody down). Not carried: 41 `answers_by`, 43 `deposit_by`, 49 `decide_by`, 31 leader |
| S3 | Someone who stops going, however it comes about, frees at once whatever they had taken or been given on the trip besides their place. Cancelling is not that: a restored trip has it all back | 36 | Things: 31 leader, 36 kit, 39 seat and car, 44 mark, **56** duty. Ways: `dropout`, an organiser's `dropout`, `DELETE /members/{id}`, 48 transfer, 59 the booking that is let go |
| S4 | Nobody gets a mail of a kind brought in from 38 on about what they have just done themselves; if that leaves no contact, there is no fallback to `club_contact` | 38 | 38 `message` (sender going); 39 `car_rider`, `car_gone`; 48 `transferred` (the ticket says so itself); 54 `low_stars` from a contact; 56 `duty` for an organiser's own duty; **58** `dropout_alert`; also 43 and 49 when a contact's own call sets a date that is already over |

Kinds of tickets 01 to 37 are outside S4: `no_bed`, `meal_cook_gone`, `leader_named`, `leader_gone` and the
rest still go to a contact who caused them (`leader_named` has its own sentence in 31).

## Long-range tickets

Each "new place" is what ticket k must do without having said it; the retention checks look at the old places.

| Ticket | Kind | Earlier ticket(s) or rule | Where it bites | Retention checks |
|---|---|---|---|---|
| 32 known as | Ripple: how a member's name is shown | 06 (R3), 07, 08, 21, 24, 26, 28, 31, and the accounts | 06 `cook_name`, `shopper_name`; `going` on `GET /trips/{id}`; 08 `no_bed`; 24 `owe`, `pay_late`, `pay_late_contacts`; 26 `mates`, `cook_name`, `to_name`, `from_name`; 28 sheet; 31 `leader_name`; `mates` in `room` mails; "Hello ..." and the signature; `paid_by_name` on a cost | (1) Settle a trip on which Margaret Hughes is owed, then set `known_as` Peggy. The pack of the member who owes her has `to_name` "Peggy H."; an organiser's `GET /trips/{id}/settlement` has `to_name` and the share's `name` "Peggy Hughes". (2) Margaret is going with a guest Tom and has no room: `GET /trips/{id}/sheet` has the line `Peggy Hughes + Tom, no room` |
| 37 no bed needed | Ripple: who takes part in a trip's rooms | 03, 08, 18, 22, 23, 26, 27, 28 | `unplaced` and occupants in `GET /trips/{id}/cabins`; 08 `no_bed`; 22 bed charges; 03 mails on release; 26 pack and 27 `room`; `cabins/place` refuses them (409, as for someone not going) | (1) `no_bed_alert` true, one room of 1 bed, Ann in it, then Bo signs up with `bed: false`: no `no_bed` mail, `unplaced` is `[]`; Cy signs up without `bed`: one `no_bed` mail, naming Cy. (2) Room at 10.00, Ann with a guest and `bed: false`, Bo with a bed: `cabins/charge` makes one cost, for Bo, 1000 pence |
| 47 kept places | Ripple: what a free place is (and so when a trip is full) | Sign-up contract, 04, 16, 17, 18, and the offers, late window and empty-place alert | A sign-up; moving up; the place held for a pair (`claim`); the late-window `offer`; adding a guest to a booking; 17 `reserve_limit`; the empty-place `alert`; raising `places` | (1) 3 places, 1 kept, 2 taken, `reserve_limit` 0: a sign-up is refused with 409 and `places_taken` stays 2. (2) The same trip without a limit, someone waiting, clock moved into the last 24 hours and then the last 6: no `offer` and no `alert`; lower `places_kept` to 0 and they are offered the place |
| 45 joining note | Quiet trap: the simple way reads the room straight from the plan | 03: while a trip is held a member sees no room. Also 06 (R3) and 01 (R1) | `Room:` and `Sharing with:` in the mail and in `GET /trips/{id}/note` | (1) Rooms set and held, the clock reaches the note's hour: a member's `joining_note` has `Room: not known yet`, no `Sharing with:` line, and the room's name nowhere; `GET .../note` likewise. (2) On release that member still gets one mail of kind `room` (it is not true that they were already told) |
| 48 change to another trip | Quiet trap: the simple way moves the booking from list to list | 17 limit, 04 and 16 closing, 34 `emergency_required`, 18 guest's diet, 06 cook's job, S3 kit and lifts, S1, S4 | The other trip's refusals; what is left on this one | (1) The other trip is full with `reserve_limit` 1 and one person waiting: 409; `GET /trips/{id}` of both trips has the same `going` and `waiting` as before. (2) Transfer the cook of a meal, who has a vegan guest: the meal's `cook` is null and a `meal_cook_gone` mail goes to the contacts; on the other trip `guest_diet` is `vegan` |
| 59 same person twice | Quiet trap: the simple way marks the double as removed and rewrites only current bookings | 20 restore as booked, 12 nobody reminded twice, 24 each `pay_late` once, 03 told rooms, 08 told once | The bookings kept while a trip is cancelled; who has been reminded, told a room, chased | (1) Cancel a trip on which the double was second of three going, merge, restore: three are going in the same order, the one who stays is second and gets one `reopened` mail. (2) The double has had the `reminder` for a trip; merge; move the clock on: no second `reminder` to the one who stays. Likewise no second `pay_late` |
| 51 waiting order | Standing rule S1 (stated in 31, +20) | S1 | New place: `PUT /trips/{id}/waiting` adds one entry with `member` null and the `trip_id`; sending the order it already has adds none, and a 409 adds none | (1) `PUT /trips/{id}/leader` still adds exactly one entry with the new leader's email, and none when it names the present leader. (2) `POST /trips/{id}/deposits` adds one with the payer's email; a member taking kit for themselves adds none |
| 52 late drop-outs pay part | Standing rule R2 (stated in 05, +47) | R2 | New place: the percent. Ann, Bo, Cy sign up in that order, Cy drops out late, 50 percent, one cost of 1000: Cy's part is 333, half is 166.5, so 166; Ann and Bo 417 each | (1) 21: with the same setting, 1001 split 50/50 is 501 for the first named and 500. (2) 05 and 40: 25 HNL at 0.0302 is 75 pence; 12.5 miles at 0.45 is 562 |
| 53 experience needed | Standing rule S2 (stated in 33, +20) | S2 | New place: a copy has the same `needs_trips` and `needs_trips_grade` | (1) A copy of a trip with grade, distance, kit, deposit, `places_kept` and `needs_at_least` has them all, the kit all free. (2) The same copy has `answers_by`, `deposit_by` and `decide_by` null and no leader |
| 56 duties | Standing rule S3 (stated in 36, +20) | S3 (and S1, S2, S4) | New place: a duty is free again after a drop-out, a transfer, or its holder leaving the club; it is still theirs after cancel and restore | (1) Someone with 2 helmets and a seat in a car is dropped by an organiser: kit `free` is up by 2 and the car's `free` by their seats. (2) Cancel and restore: kit, riders and leader as before |
| 58 drop-out alert | Standing rule S4 (stated in 38, +20) | S4 (and R6) | New place: of two contacts, one drops a member out: only the other gets `dropout_alert`. If the one contact drops someone out, nobody gets it, not even `club_contact`. If the member drops out themselves, both contacts get it | (1) An organiser who is going sends a `message` to `going`: everybody but them gets it. (2) The older kinds still go to whoever caused them: a contact drops out a meal's cook and does get `meal_cook_gone`. With no contact left who is an organiser, a member's own drop-out sends `dropout_alert` to `club_contact` (R6) |

## Which tickets refine an earlier one

Everything else is additive. No rule of 01 to 30 is reversed, and each refinement below needs a new field,
call or setting before anyone notices it.

| Ticket | Refines | Exactly what changed |
|---|---|---|
| 31 | 28 | `GET /trips/{id}/sheet` also answers the trip's leader; other members still get 403 |
| 32 | 01, 06 | `PATCH /me` with `known_as` alone is accepted. Full and short names start with `known_as` where one is set |
| 33 | 12 | The `reminder` body has a `Walk:` line, only for a trip with a grade or distance |
| 34 | sign-up | With `emergency_required`, a member's new sign-up can be refused |
| 35 | 21 | A second way to share among named people, this one with guests; not both on one cost |
| 36, 37, 56 | 28 | The sheet gains `Kit:` and duty lines, and `no bed needed`, only on trips that use them. Order after `Allergies:`: kit, then duties |
| 42 | 24, settlement | `paid_pence` in a share takes deposits into account and can be below zero |
| 44 | 25 | `/stats` has `no_shows` |
| 47 | sign-up, 17 | A kept place is not free. With 0 kept, all as before |
| 50 | cancel, `POST /trips` | `cancel` reads `series` in its body; `ids` in the reply only with `repeat` |
| 52 | how late drop-outs share | At a percent below 100 they owe less and those going owe more |
| 54 | 46 | History entries have `stars` |
| 55 | 27 | `?date=` on `/me/trips` lists a trip of several days on each of them (27 said only its start date). With `one_trip_at_a_time`, someone waiting can be passed over |
| 56 | 45 | The joining note has a last line `Duties:` for someone who has any |
| 59 | 11 | The double's address stops logging in, and may be used again |
| 60 | 06 | A forgotten member is `Former member` in full, also where names are short |

## What an outside observer sees, ticket by ticket

Every ticket that adds something to keep: `GET /export`, start a new `DATA_DIR` with that file as
`IMPORT_FILE`, and the same calls give the same answers; an export from before the ticket loads too. Money in
the export is in `_pence` fields (R7). Other field names inside the export are free, so check them by loading.
Status codes, field names and mail kinds are in the tickets and are not all repeated here.

- **31** (ordinary, states S1). Leader named: `leader_id`, `leader_name` (short for members, full for
  organisers and for the leader), one `leader_named`, one log entry. Leader drops out: both null, one
  `leader_gone` for each contact (R6). Leader's sheet: own full name, others "Mary O.", rooms hidden while held.
- **32** (ripple). See the table. `PATCH /me` with `"a b"`: 400. `GET /me` keeps the name as entered.
- **33** (ordinary, states S2). `?grade=`, `?grade=&past=1`, 14.55 or "12" as distance: 400. Reminder line
  `Walk: hard, 14.5 km`; distance 12.0 reads `12 km`.
- **34** (ordinary). `GET /trips/{id}/emergency` for organisers only. With the setting: own sign-up 409, sign-up by
  an organiser 200, adding a guest 200, accepting 200.
- **35** (ordinary). 1000 by Ann (with guest) and Bo: 667 and 333, also when the list is `[Bo, Ann]`. Ann drops
  out early: she is one head and comes last, so Bo 500, Ann 500.
- **36** (ordinary, states S3). `free`, `mine`, `taken_by`; 409 for a third helmet with a guest; `PATCH` to less than
  is taken 409. Sheet line `Kit: helmet 3, ice axe 1`; items nobody took are left out of it.
- **37** (ripple). See the table. Change after the start 409, after sign-ups closed 200.
- **38** (ordinary, states S4). One `message` for each reader but the sender. The sender's name is short in a member's
  mail and full in an organiser's, unless the sender is the reader's own self. R4 holds: a member's email address
  typed in the text is not in the mail's body.
- **39** (ordinary). Seats, `car_rider`, `car_gone`. The time in `car_gone` is in the rider's own zone with the zone in
  brackets (01). The driver drops out: the car is gone and each rider has one `car_gone`. An organiser who is
  the driver drops a rider out: no `car_rider` (S4). Trip moved by 2 hours: `leaves_at` moves by 2 hours.
- **40** (ordinary). Rate 0.45, 10 miles: 450 pence; 12.5 miles: 562 (R2, quiet). Driver, and one rider with a
  guest: three heads. Same `cost_id` the second time.
- **41** (ordinary). `answers_by` 2027-06-01: Bishkek is refused from 2027-06-01T18:00:00Z, Roatan from
  2027-06-02T06:00:00Z (R1, quiet). Members see their own answers only.
- **42** (ordinary). Deposit 20.00, Ann paid it to Bo; Bo paid a cost of 3000; both going. Ann: owes 1500, paid 2000,
  balance 500. Bo: owes 1500, paid 1000, balance -500. One payment, Bo to Ann, 500. The pack shows the same.
- **43** (ordinary). Same moments as 41 for `deposit_late` (R1, quiet). One mail for the member and one for each contact, once.
  A contact whose own call sets a `deposit_by` already over gets no copy (S4); use a second contact, or move the
  clock, to see the mail.
- **44** (ordinary). Allowed from exactly 2 hours before the start. The counts include guests. `/stats` `no_shows`.
- **45** (quiet trap). `joining_note_days` 3, trip 2027-05-03T03:00:00Z: Bishkek 2027-04-30T03:00:00Z, Roatan
  2027-04-29T15:00:00Z, no zone 2027-04-30T08:00:00Z. Names are short for members. What an organiser who is going
  reads while rooms are held is not laid down: do not check it.
- **46** (ordinary). Trip at 2027-01-01T03:00:00Z, over: in `?year=2027` for Bishkek, in `?year=2026` for Roatan. An organiser
  who asks for the Roatan member's history sees 2026-12-31 too.
- **47** (ripple). See the table. `use_kept` with a guest lowers `places_kept` by 2; nobody ahead in line is moved.
  `booked` is sent only when an organiser signs up someone else, as today.
- **48** (quiet trap). See the table. An organiser's transfer: one `transferred`; none for a member's own, one log entry (S1).
- **49** (ordinary). `decide_by` 2027-04-20, club in London: decided at 2027-04-20T23:00:00Z. With
  `cancel_if_short`: `cancelled` to everyone booked, `too_few` to the contacts, no log entry. Restored: stays on.
  A contact who sets a date already over is left out (S4).
- **50** (ordinary). The three times in the ticket's example. `{"series": "rest"}` on the second trip: the first stays, one
  `cancelled` for each booking on each other trip, one log entry each. Dates that go with a trip move by the same days.
- **51** (dependent). See the table. `position` on `GET /trips/{id}` follows; the next place goes to the new first.
- **52** (dependent). See the table, and 150, 375, 375 for the ticket's example. Late window: 24 hours by default.
- **53** (dependent). See the table. Trip needs 2, member has 1 plus one marked absent: 409, `walks_missing` 1, not in
  `?for_me=1`. An organiser signs them up: 200.
- **54** (ordinary). Trip at 2027-05-03T03:00:00Z closes for Bishkek 2027-05-17T18:00:00Z, for Roatan 2027-05-17T06:00:00Z,
  with no zone 2027-05-17T23:00:00Z (R1, quiet). Stars 5, 4, 4, 4: average 4.3. `low_stars` never names the giver, nor
  goes to a contact who gave the stars (S4). 5 then 2: a mail. 2 then 1: none. 2, then 4, then 1: two in all.
- **55** (ordinary). Trips at 2027-05-01T03:00:00Z and 2027-05-01T12:00:00Z clash for Bishkek (both 1 May), not for Roatan
  (30 April and 1 May). R1 is told in the ticket.
- **56** (dependent). See the table. Sheet `Washing up: Ann Lee, Bo King` or `Washing up: nobody`; the leader's sheet has
  short names (31). An organiser who puts themselves down gets no `duty` mail and adds no log entry.
- **57** (ordinary). 1000 pence for 3 people: `per_person_pence` 333; 1001 for 2: 500 (R2, quiet). `to_name` and `from_name`
  in `/me/accounts` are short for members (R3, quiet). No export change.
- **58** (dependent). See the table. `dropout_alert_days` 7, trip 2027-05-10T08:00:00Z: from 2027-05-02T23:00:00Z. 2 places
  taken of 2, one waiting, one drops out outside the last 24 hours: `Going: 2 of 2`, `Waiting: 0`. In the last 24 hours:
  `Going: 1 of 2`, `Waiting: 1`.
- **59** (quiet trap). See the table. `/stats` `members` is one lower. Both going on the same trip: `places_taken` goes down by
  the double's places and the first waiting gets `moved`.
- **60** (ordinary). After forgetting, the text of `GET /export` contains neither the address, the phone nor the full name
  (use values nobody typed elsewhere). `GET /trips/{id}/settlement` figures are the same as before. A member who
  shared a past trip sees `Former member`, not `Former m.`.
