# Review of rooms, meals and trip costs

Findings are ordered roughly by severity. Findings 1–3 and 11 were confirmed by calling the rules directly. The rest come from reading the code. The server was not run.

1. **Bunkmate requests often do nothing** (`club/cabins.py`, `_seat_the_rest`, `arrange`).
   **Now:** people are given beds as soon as they sign up, and requests are only consulted for someone who has no room. A mutual request made afterwards moves nobody. Example: rooms A and B with 2 beds each and four people signed up; 1 and 3 then name each other, and they stay apart. A request made *before* the rooms are set fails the same way, because people are seated one at a time in sign-up order and person 2 takes the bed beside person 1 before person 3 is considered.
   **Should:** a new mutual request, or a new room list, should put the two together where that is possible without breaking group, hand-placement or accessibility rules, and mail anyone moved.

2. **Adding a guest can take someone else's bed** (`club/cabins.py`, `_evict_from_overfull_rooms`; `club/places.py`, `_sign_up_again`).
   **Now:** if an early sign-up adds a guest and their room overflows, the latest sign-up in that room is evicted. In a single 2-bed room with A and B, A adds a guest and B loses their bed.
   **Should:** the booking that grew (member and guest) should be the one moved or left without a bed. People already settled should stay.

3. **A hand-placed group can lose its bed to people who were not placed** (`club/cabins.py`, `_seat_pins`).
   **Now:** a pinned group is only seated if the free beds already suffice. Example: A is pinned in a 2-bed room and grouped with B, who has not yet signed up. C takes the other bed. When B signs up, A and B get no room and C stays, although another room has space for C.
   **Should:** move unpinned occupants elsewhere to honour the organiser's placement, as is already done for accessible rooms.

4. **Guests are missing from "who you share with"** (`club/cabins.py`, `cabins_view`, `_mates_text`).
   **Now:** members see and are mailed only member names. A room shared with someone's guest lists one person too few, and the mail can say "nobody else yet" when a guest has a bed in the room.
   **Should:** include guests, for example "Sam (guest of Mary O.)".

5. **A refused bunkmate call can still change things** (`club/cabins.py`, `set_requests`).
   **Now:** `{"with": [...], "accessible": "yes"}` stores the new `with` list, then refuses the call over `accessible`. The office saves whatever changed before a refusal.
   **Should:** check every field first, so a refused call changes nothing.

6. **A member does not get the settlement the contract describes** (`club/costs.py`, `settlement_view`).
   **Now:** a non-organiser gets only their own share and the payments involving them, beside the full `total_pence`.
   **Should:** return a share for every member who owes or has paid anything, and all the payments, as `CONTRACT.md` says for both members and organisers.

7. **Amounts with a thousands separator are refused** (`club/money.py`, `AMOUNT`).
   **Now:** `£1,200` and `1,200.00` are rejected. These are natural ways to type a hut booking.
   **Should:** accept comma thousands separators, while still reading `12,50` as £12.50 if that is wanted.

8. **One shopper marking "done" marks everyone's shopping as bought** (`club/desk_meals.py`, `shopping_done`; `club/meals.py`, `mark_shopped`).
   **Now:** shoppers are named per meal, but any one of them records every line of the whole trip as bought. Other shoppers' items then disappear from what is still to buy.
   **Should:** a shopper should mark only the items for their own meals. Marking the whole list should be left to an organiser.

9. **A cook named after an allergy conflict exists is never mailed** (`club/meals.py`, `check_meals`).
   **Now:** an allergen is recorded in `meal.flagged` once announced, whoever received it. Naming or replacing the cook later sends nothing. This happens when meals are entered first and cooks chosen afterwards.
   **Should:** mail a newly named cook the meal's existing conflicts.

10. **An allergy conflict can be mailed to nobody and then counted as announced** (`club/meals.py`, `contact_ids`, `check_meals`).
    **Now:** if the trip's contacts are no longer active organisers and no cook is named, there are no recipients, but the allergen is still recorded as flagged. It is never sent later.
    **Should:** fall back to the club contact or the organisers, as other mail replies do, or leave it unflagged until someone can be told.

11. **A group that no longer fits loses all its beds without the organiser being told** (`club/cabins.py`, `join_together`, `_unseat_split_units`, `_tell_of_rooms`).
    **Now:** when a group cannot fit in any room, for instance after a late member of the group signs up, everyone in it is unseated. The organiser is not mailed. The member gets only "to be confirmed by the organiser", and someone who never had a bed gets nothing.
    **Should:** keep the never-split rule, but tell the trip's contacts that these people have no bed so that they can act.

12. **Stepping out of a meal survives leaving the trip** (`club/places.py`, `_leaving_the_trip`; `club/meals.py`, `let_go`).
    **Now:** `meal.skips` is not cleared on drop-out. Someone who later signs up again is still left out of those meals' headcount, shopping and allergy checks.
    **Should:** remove them from `skips` when they leave the trip.

13. **Allergy and missing-cook mails do not name the trip** (`templates/meal_allergy.txt`, `templates/meal_cook_gone.txt`).
    **Now:** they give only the meal name, such as "Dinner", so an organiser with several trips cannot tell which one needs attention.
    **Should:** include the trip title and date.

14. **The top-up mail can state the wrong reason** (`club/meals.py`, `_check_shopping`; `templates/meal_topup.txt`).
    **Now:** any increase in quantities after shopping (a meal edit, a diet change, a new meal) sends "More people are going".
    **Should:** say only that more needs buying, or give the actual reason.
