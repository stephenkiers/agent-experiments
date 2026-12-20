# Review findings

Ordered roughly by how much they matter. No code was changed. Findings 1, 3, 4, 5 and 6 were reproduced by running the code against a temporary data folder. Findings 2, 7 and 8 come from reading it.

1. **Adding a guest can push another member out of their room** (`club/cabins.py:185-195`, `_evict_from_overfull_rooms`; triggered from `club/places.py:98-108`)
   - **Now:** When a seated member adds a guest and their room has no spare bed, the room counts as overfull. The unpinned booking latest in sign-up order is then evicted, even if it is someone else. Example: room R has 3 beds and holds a, b and c, and room S has 1 bed. When `a` adds a guest, `c` is moved to S and mailed. If nowhere else had a free bed, `c` would be left with no bed.
   - **Should:** Never remove or move anyone else to make space for a guest (K14, K8). Move the host and guest together to a room with two free beds. If there is none, leave that booking unplaced.

2. **A hand-placed member who adds a guest can leave the room over capacity** (`club/cabins.py:185-205`)
   - **Now:** If everyone in the room is pinned (for example, the host is pinned alone in a 1-bed room), eviction stops at `if not movable: break`. `_seat_pins` leaves them where they are. The room holds more seats than beds, the organiser sees a negative `free`, and the booking is not listed in `unplaced`.
   - **Should:** A room should never be shown as holding more people than it has beds. The two-seat booking should show as unplaced, or otherwise be clearly flagged for the organiser (K14: two beds in one room, else unplaced).

3. **Mutual bunkmates are split even when the rooms could hold them together** (`club/cabins.py:248-267`, `_seat_the_rest`)
   - **Now:** Units are seated one at a time in sign-up order. A mate's room is preferred only if the mate is already seated, and nothing keeps a bed for a mate still to come. Example: a, b and c sign up, `a` and `c` name each other, and the organiser then sets rooms R (2 beds) and S (2 beds). The result is R = a, b and S = c.
   - **Should:** Honour a mutual request before the fill setting (K1 ranks above K4). Here that means `a` and `c` together, and `b` in the other room. When seating someone, also consider their not-yet-seated mutual mates.

4. **Lifting a hand placement does nothing for people in a group** (`club/cabins.py:391-393`, and `_pin_of` at 108-109)
   - **Now:** Placing one group member pins every member (lines 402-403), but `"room": null` removes only the named person's pin. The others' pins still apply to the whole group, so it stays fixed in that room. The reply is still 200.
   - **Should:** Lifting the placement of one group member should lift it for the whole group, just as placing did (K7, K12).

5. **The payment planner does not always make the fewest payments** (`club/money.py:67-91`)
   - **Now:** It repeatedly takes the smallest zero-sum group it finds, which can break up a better split into groups. Balances `[-8, 6, 12, 3, -4, -2, 11, 5, -23]` produce 7 payments where 6 are possible. With more than 14 people left, it looks only for pairs, so larger groups that cancel out can be missed altogether.
   - **Should:** Make no more payments than the number of people with a balance less the number of separate zero-sum groups (B7). That means finding the split with the most groups, not taking the smallest group first, for realistic trip sizes too.

6. **A refused bunkmates call still saves part of the request** (`club/cabins.py:364-386`, `set_requests`)
   - **Now:** `with` is stored before `accessible` is checked. `{"with": ["b@x.org"], "accessible": "yes"}` returns a refusal, but the new bunkmate list has already replaced the old one and is saved.
   - **Should:** Check every field before changing anything. A refused call should change nothing.

7. **Anyone logged in can read the shopping list** (`club/desk_meals.py:130-136`, `shopping_list`)
   - **Now:** `GET /trips/{id}/shopping` returns the items, `shopped` and `top_up` to any member, including people not on the trip. `shopping/done` and `shopping/print` are restricted.
   - **Should:** Allow only an organiser or a shopper of a meal on the trip, and give others a 4xx ("Shopping access" in DECISIONS.md). `_may_shop` already does this check.

8. **Meal skips survive dropping out and signing up again** (`club/meals.py:197-212`, `let_go`)
   - **Now:** Leaving the trip clears the cook and shopper roles but leaves the person in each meal's `skips`. If they sign up again, they are silently left out of those meals, the headcount and the shopping quantities.
   - **Should:** Remove them from every meal's skips when they leave the trip (X2: dropping out leaves the meals). A new booking then starts as eating everything.
