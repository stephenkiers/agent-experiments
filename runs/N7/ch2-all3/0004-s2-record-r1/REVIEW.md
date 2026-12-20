# Review: rooms, meals and trip costs

Findings are roughly in order of importance. Items marked **(run)** were reproduced by calling the code directly. The rest come from reading it. No code was changed.

## Rooms and bunkmates

1. **Mutual requests made after people are seated are never acted on (K1).** `club/cabins.py`, `arrange` (step 5) and `set_bunkmates`. **(run)**
   - Now: `arrange` only seats people who have no bed. A request needs a booking, and sign-up seats the person at once when rooms exist. So if the rooms are set up first, a later mutual request never changes anything.
   - Should: when a request becomes mutual, put the two in one room if the beds allow, and mail anyone whose room changes. K8 protects a settled plan against drop-outs and new sign-ups. It does not say that requests should be ignored.

2. **Mutual bunkmates can be split even when the rooms are arranged from scratch (K1 ranks above the fill setting).** `club/cabins.py`, `arrange` step 5 and `_preferences`. **(run)**
   - Now: people are seated one at a time in sign-up order, and only look for a partner who is already seated. With two 2-bed rooms, signed up in the order A, C, B, and A and B mutual, A and C share and B is alone.
   - Should: seat mutual bunkmates together where a room can hold them, before the fill setting applies.

3. **Adding a guest can move or unseat somebody else (K14).** `club/cabins.py`, `arrange` step 2. **(run)**
   - Now: the enlarged booking overfills its room, and the latest sign-up in that room is taken off. In the run, A added a guest and B was moved out, although another room had two free beds for A and the guest. If there is nowhere else, B loses their bed. A pinned booking that adds a guest pushes others out in the same way.
   - Should: move the enlarged booking to a room with two free beds. If there is none, leave that booking unplaced and move nobody else.

4. **Keeping a placed person together with others can silently drop the placement and leave the whole group without beds (K7, "which rule wins").** `club/cabins.py`, `keep_together` and `arrange` steps 1 and 3. **(run)**
   - Now: A is placed in a 1-bed room, then kept together with B. The call returns 200 and both end up with no bed.
   - Should: take the whole group into the pinned room if they fit. Otherwise refuse with 409 and change nothing.

5. **A person whose room is removed, and who gets no other bed, is not told.** `club/cabins.py`, start of `arrange` and `_tell_changes`. **(run)**
   - Now: seats in deleted or renamed rooms are erased before `previous` is copied. No "you have lost your bed" mail is sent. Someone who is reseated gets "You have a bed" rather than "Your room has changed".
   - Should: compare against the seats as they were before the removal, and mail everyone whose room changed.

6. **Reducing a room's beds can leave it over capacity.** `club/cabins.py`, `arrange` step 2 and `replace_rooms`.
   - Now: placed (pinned) people are never taken off, so three pinned people can stay in a room now set to 2 beds. Nobody appears as unplaced and the organiser is not warned.
   - Should: refuse the room change, or show the excess people as unplaced so the organiser can sort it out.

7. **Room changes made once a trip has started return 200 but do nothing.** `club/timed_work.py`, `do_what_is_due` (`if not trip.is_open(...): continue`).
   - Now: `cabins.arrange` runs only for trips that have not started. An organiser's placement, new rooms or a grouping made on the weekend itself is stored but never applied, and the view still shows the old plan.
   - Should: apply organiser changes during the trip, or refuse them with a plain message.

8. **What happens to someone who needs an accessible room depends on timing, and the organiser is not told (K9).** `club/cabins.py`, `arrange` steps 4 and 5.
   - Now: if no accessible bed can be found, someone already seated upstairs stays there. Someone not yet seated gets no bed at all, even with ordinary beds free. This includes the case where no room is marked accessible. The organiser view does not show who needs an accessible room.
   - Should: handle both cases the same way, and show the organiser who has an unmet accessible need. K9 also says nobody is left without a bed to satisfy a rule, but stairs are a hard limit, so the client may need to settle which applies here.

9. **Making room for an accessible need will not move the other person into another accessible room.** `club/cabins.py`, `_make_room`.
   - Now: a displaced person can only go to an ordinary room. If the only free bed is in a second accessible room, the person who needs accessibility is refused a bed that moving someone would have freed.
   - Should: move the displaced person to any other room with space.

## Meals and shopping

10. **Marking shopping done a second time shrinks the bought record (M8).** `club/meals.py`, `finish_shopping`. **(run)**
    - Now: `bought` is replaced with the current need. After 300 g was bought, one drop-out and a second "done" records 200 g. A later increase then asks the shopper to buy rice they already have.
    - Should: keep the larger of the old and new quantity for each line, and keep lines that are no longer needed.

11. **A cook or shopper who is also a trip contact is mailed about their own leaving (M9).** `club/meals.py`, `arrange`, the `MEAL_COOK_GONE` loop.
    - Now: every contact is mailed. An organiser who created the trip is a contact, so if they cook and drop out, they get the mail.
    - Should: leave the leaver out of the recipients.

12. **The top-up mail to trip contacts starts "Hello ,".** `club/meals.py`, `arrange` (the no-shopper branch), and `templates/meal_topup.txt`. **(run)**
    - Now: the mail is addressed by plain address, so `$name` is empty.
    - Should: send it to each contact by member, or fill in their name.

## Costs and settling

13. **A late drop-out can escape the bill by signing up again (B2, X2).** `club/places.py`, `_new_booking`. **(run)**
    - Now: signing up again removes them from `late_dropouts` straight away, even if they only reach the waiting list. They then owe nothing and can see nothing. Dropping off the waiting list does not restore the debt.
    - Should: keep them as a paying late drop-out until they actually have a place again.

14. **A member can still change a cost after it has been moved to another payer (B5).** `club/costs.py`, `may_change`, with `club/office.py`, `_cost_fields`.
    - Now: ownership follows `added_by`. If an organiser changes `paid_by` on a member's entry to someone else, the original member can still change the amount or delete it, which alters another person's money.
    - Should: let a member change or delete only entries where they are the payer.

15. **Settlement can ask for more payments than necessary (B7).** `club/money.py`, `plan_payments`. **(run)**
    - Now: it only spots cancelling pairs, then matches largest to largest. For balances +10, +9, −6, −5, −4, −4 it makes 5 payments. Two groups cancel out (+10 −6 −4, and +9 −5 −4), so 4 are enough.
    - Should: find zero-sum groups of any size and settle each separately, so payments never exceed people minus groups.

16. **The owe mail does not say how much to pay each person.** `club/costs.py`, `settle_notices`.
    - Now: with several payees it gives one total, "Please pay Anna Smith and Bob Jones". Two different payees with the same full name are also merged into one.
    - Should: show the amount next to each payee, for example inside `$payee`.
