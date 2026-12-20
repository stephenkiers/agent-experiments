# Review

Findings are ordered by area: rooms, meals, costs, general. Nothing in the code was changed. I checked findings 1, 2, 3, 12 and 14 by calling the modules directly. The rest come from reading the code.

## Rooms and bunkmates

1. **Adding a guest (or growing a group) can push another settled person out of their room.** `club/cabins.py:262` `_keep_settled`.
   - Now: units are re-seated one at a time in sign-up order. An earlier booking that has grown from 1 seat to 2 takes its old room before later occupants are counted. Example: A and B share a 2-bed room and A adds a guest. A and the guest keep the room, and B is moved elsewhere (or left with no bed) and mailed.
   - Should: nobody already placed is moved (K8, K14). Seat everyone whose booking is unchanged first. If the enlarged booking then has nowhere with two free beds, it is left unplaced.

2. **A mutual bunkmate pair can be split even when a room could take both.** `club/cabins.py:317-346` `_seat_the_rest`.
   - Now: the earlier partner is placed by fill order alone, without looking for space for the other. With rooms of 1 and 2 beds, a mutual pair gets one room each and the 2-bed room keeps a spare bed. A third person between them in sign-up order can also take the second bed.
   - Should: a mutual request ranks above the fill setting (K1, "Which rule wins"), so both should go in a room that holds them.

3. **Keeping a pinned person in a group can silently break the pin.** `club/cabins.py:134-159` and `255-259`.
   - Now: `keep_together` does not check that the pinned room can hold the merged group. If it cannot, `_place_pinned` skips the unit and the whole group, including the pinned person, is put in another room. The pin is still recorded and shown as `pinned`.
   - Should: an organiser's placement holds through every re-sort (K7). Refuse the grouping with 409, nothing changed, as `pin` does for a group that does not fit.

4. **Bunkmate requests made after people have been placed never do anything.** `club/cabins.py:188-204` with `_keep_settled`.
   - Now: anyone with a bed keeps it, and people are placed as soon as rooms exist and they are going. If rooms are set first, or people sign up before asking, two members who then name each other stay apart. Only an organiser can fix it.
   - Should: a mutual request should be granted (K1) where free beds allow. K8 only says that drop-outs and new sign-ups do not move placed people. This is a reading of how K1 and K8 fit together, so it is worth confirming with the client.

5. **An accessible room listed first is skipped by `in_order`.** `club/cabins.py:322-330`.
   - Now: people without an access need fill all plain rooms before any accessible room, whatever the listed order. Under `spread`, an accessible room with the most free beds is also ignored.
   - Should: fill by the `cabin_fill` setting (K4: "first room until it is full"). K9 already moves people out when someone needs the accessible room.

6. **Room changes after the trip starts, or after cancellation, are accepted but not applied.** `club/cabins.py:188-191` and `162-182`.
   - Now: `PUT .../rooms` and `.../cabins/place` answer 200, but the beds are not recalculated. If a room was renamed or removed, its people appear in no room and not in `unplaced`, and members still see the old room name. A placement reports success and nobody moves.
   - Should: either apply the change or refuse it with a plain sentence.

## Meals

7. **Allergy, top-up and lost-cook mails go out for past and cancelled trips.** `club/timed_work.py:377-379` and `club/meals.py:233` `keep_up`.
   - Now: `keep_up` runs for every trip ever, with no open check. A member who updates their allergies or diet months later can trigger `meal_allergy` or `meal_topup` mails about an old or cancelled trip. Removing a member can do the same on a cancelled trip.
   - Should: only trips that are still to happen send these mails.

8. **A cook or shopper who leaves can be mailed about their own departure.** `club/meals.py:323-336` `_cooks_who_left`.
   - Now: recipients are all the trip contacts. An organiser who is a contact (by default the trip's creator) and was cook or shopper gets the mail when they drop out.
   - Should: the leaver is not mailed (M9).

9. **The meal view returns the cook and shopper as names, not member ids.** `club/meals.py:216-226`.
   - Now: `cook` and `shopper` are name strings, and the ids are in extra `cook_id` and `shopper_id` fields sent to organisers only. Sending `GET` output back to `PATCH` fails.
   - Should: the agreed fields `cook` and `shopper` hold member ids, as they do on input. Any name belongs in a separate field.

10. **A huge ingredient amount takes the whole service down.** `club/meals.py:373` and `273`.
    - Now: `per_person: 1e999` (read as infinity) or `NaN` passes the `< 0` check. If someone is going on the trip, `math.ceil` then raises. The bad meal stays in memory and every later request and clock tick fails until a restart.
    - Should: refuse non-finite (and absurdly large) amounts with a 4xx.

## Costs and settling

11. **A person who owes two people gets two mails.** `club/costs.py:173-179` `settle`.
    - Now: one `owe` mail is sent per payment.
    - Should: each person who owes is mailed once (B11). That mail needs to name every payee and amount.

12. **With more than 12 people holding a balance, there are far more payments than allowed.** `club/payments.py:40-52`.
    - Now: the large-trip path sorts balances ascending and cuts where the running total returns to zero. All the negatives come first, so it never cuts before the end. With seven pairs that each cancel out, it makes 13 payments.
    - Should: at most (people with a balance) minus (groups that cancel out), which is 7 here (B7).

13. **A member can change the amount of a cost that someone else is now recorded as paying.** `club/costs.py:236-240`.
    - Now: ownership is judged by `recorded_by` only. If an organiser changes `paid_by` on A's entry to B, A can still edit its amount or delete it.
    - Should: a member records and edits costs only as the payer, so nobody can change another person's money (B5).

14. **People on the waiting list can record costs.** `club/costs.py:52-55` `on_trip`.
    - Now: `booking_of` includes waiting bookings, so a waiting member can add a cost that everyone going then shares, and change or delete it.
    - Should: people not on the trip can do nothing (B5, B6). Use the same test as `went`: going, or a paying late drop-out.

## General

15. **A refused bunkmate call can still change the saved request.** `club/cabins.py:87-95`.
    - Now: `with` is applied before `accessible` is checked. `{"with": [...], "accessible": "yes"}` returns 400, but the new bunkmate list has already replaced the old one and is saved.
    - Should: check the whole body first, so a refused call changes nothing.
