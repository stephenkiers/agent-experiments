# Review: rooms, meals and trip costs

The 27 existing tests pass, but they miss the problems below. Findings are listed roughly by severity. "Reproduced" means I ran the case against the club office; the rest come from reading the code.

## Rooms

1. **Bunkmate wishes made after people have beds do nothing** (`club/cabins.py`, `arrange` step 5 and `_preferences`; reproduced).
   - **Now:** wishes are only consulted when an unseated person is being placed. People are seated as soon as they sign up, and must be signed up before they can name bunkmates. With rooms already set, two members who then name each other stay in separate rooms, even when a swap would satisfy them.
   - **Should:** rearrange (move or swap, leaving organiser placements alone) when a wish becomes mutual, so that asking to share has an effect.

2. **Anyone who needs an accessible room gets no bed if none is free** (`cabins.py`, `arrange` steps 4 and 5; reproduced).
   - **Now:** step 4 skips them if the trip has no accessible room, and step 5 skips everyone flagged accessible. A room sent as `{"name", "beds"}`, as in the contract, is not accessible. A member can be left unplaced while beds are empty, and gets no mail about it. The same happens when the accessible rooms are full.
   - **Should:** give them a bed anyway, or at least tell them and the organiser that the need cannot be met.

3. **Losing a bed because a room is removed or renamed sends no correct mail** (`cabins.py`, `arrange`, first lines; reproduced for removal).
   - **Now:** seats in vanished rooms are deleted before `previous` is recorded. Someone who cannot be re-seated hears nothing. Someone who is re-seated gets "You have a bed" instead of "Your room has changed".
   - **Should:** record the old seats first, then mail every person whose room changed or was lost.

4. **Rooms can hold more people than they have beds** (`cabins.py`, `arrange` step 2; reproduced by reducing beds).
   - **Now:** organiser-placed people are never taken out of an overfull room. If `PUT .../rooms` cuts A from 2 beds to 1 with two people placed there, both stay in A. A placed person adding a guest can do the same.
   - **Should:** never show a room over capacity. Release or move someone and tell them and the organiser, or refuse the change.

5. **A placed person can be left with no bed for good** (`cabins.py`, steps 1, 3 and 5).
   - **Now:** if the organiser keeps a placed person together with others and the group does not fit the chosen room, step 1 unseats them, step 3 cannot seat them, and step 5 skips anyone with a placement. They stay unplaced even if another room would take the whole group.
   - **Should:** refuse the grouping, or seat the group elsewhere and drop the placement.

6. **Guests are invisible to roommates** (`cabins.py`, `member_view` and `_mates`).
   - **Now:** a guest takes a bed but is left out of `mates` and of the "In the room with you" line. A member can be told "nobody else so far" while sharing with someone's guest.
   - **Should:** list the guest among the people in the room.

## Meals and shopping

7. **A cook named after an allergy conflict is never warned** (`club/meals.py`, `arrange`; reproduced).
   - **Now:** mail goes out only when an allergen is new to the meal. If the cook is assigned or replaced later, or another person with the same allergy joins, nothing is sent to the cook.
   - **Should:** send the current warnings to a newly named cook.

8. **Allergy warnings can go to nobody** (`meals.py`, `contact_emails` and `arrange`).
   - **Now:** if the trip's contacts are empty, or have left or are no longer organisers, and there is no cook, no mail is sent. The allergen is still marked as reported, so it is not sent later either. The same function silences "lost its cook" mail.
   - **Should:** fall back to the club contact or first organiser, as `Post.reply_to` does.

9. **Dietary notes are collected but nobody who plans food can see them** (`meals.py`, `meal_view`; reproduced).
   - **Now:** `PUT /diet` stores `notes`, but only the member (and the full export) can read it. A note such as "carries an EpiPen" never reaches the organiser or cook.
   - **Should:** show notes, with the person's diet and allergies, to organisers (and to the cook if appropriate).

10. **Pressing "shopping done" a second time forgets what was already bought** (`meals.py`, `finish_shopping`; reproduced).
    - **Now:** the bought record is replaced by what is needed now. Buy for 3, one drops out, press done, they return: the shopper is asked to buy their 100 g again. The code's own comment says a headcount drop never shrinks the record.
    - **Should:** keep, for each item, at least the quantity already recorded as bought.

11. **The top-up mail can be wrong or unaddressed** (`templates/meal_topup.txt`, `meals.py` `arrange`).
    - **Now:** it always says "More people are going", even when the cause is a changed meal, diet or attendance. With no shopper it goes to the contacts and begins "Hello ,".
    - **Should:** use wording true for any cause, and a greeting that works without a name.

12. **`NaN` or `Infinity` is accepted as `per_person`** (`meals.py`, `_ingredient`; `NaN` reproduced).
    - **Now:** the meal is saved, then the shopping calculation crashes (a 500 error). It keeps failing until the meal is removed, which becomes impossible once meals are locked.
    - **Should:** refuse non-finite numbers with a 400.

## Costs and settling up

13. **A late drop-out can avoid paying by signing up again** (`club/places.py`, `_new_booking`; reproduced).
    - **Now:** signing up again removes them from `late_dropouts`. If they land on the waiting list (others are waiting), they are neither going nor a late drop-out. Their share moves to everyone else and they can no longer see the costs.
    - **Should:** keep them as a sharer unless they actually get a place again.

14. **The "you owe" mail does not say how much to pay each person** (`club/costs.py`, `settle_notices`; reproduced).
    - **Now:** "you owe £35.00 in total. Please pay Anna Adams and Ben Brown."
    - **Should:** give the amount for each payee.

15. **The "you owe" mail shows members other people's full names** (`costs.py`, `settle_notices`, `_display(..., True)`; reproduced).
    - **Now:** full surnames are sent to ordinary members, although the rest of the service shows them "Mary O.".
    - **Should:** use the short name in mail to non-organisers.

16. **A member's settlement is cut down to their own lines** (`costs.py`, `settlement_view`).
    - **Now:** a non-organiser gets only their own share and the payments they are part of, while `total_pence` covers the whole trip.
    - **Should:** as the contract says, return a share for every member who owes or has paid, plus the payments, to any member on the trip or organiser.

17. **Members are restricted more than the contract's "Who" column says** (`club/office.py`, `change_cost`, `remove_cost`, `_cost_fields`).
    - **Now:** a member can edit or delete only costs they entered, and can record a cost only with themselves as `paid_by`.
    - **Should:** allow any member on the trip to do these, with any member as payer. The history already records who changed what. If the restriction was agreed with the client, disregard this one.
