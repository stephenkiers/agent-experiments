# Review: rooms, meals and trip costs

Findings are in order of importance. Codes such as K8 or M4 are rules the developer cites in the code. I don't have the document they come from.

Findings 1, 2, 3, 6 and 8 were reproduced by calling the modules directly. The rest come from reading the code.

1. **Bunkmate requests are often ignored, even with space free** (`club/cabins.py`, `_seat_the_rest`, `_partners_room`)
   - **Now:** People are seated one at a time in sign-up order, and a request is only considered if the partner has already been seated. With two 2-bed rooms and people 1, 2 and 3, where 1 and 3 name each other, the result is 1 with 2, and 3 alone.
   - **Should:** Seat mutual bunkmates together as a set, where a room can hold them, before filling rooms with people who made no request.

2. **A request made after beds are given out does nothing** (`club/cabins.py`, `_keep_settled`)
   - **Now:** A bed is given at sign-up, and anyone with a bed keeps it. If two people then name each other while in different rooms, neither is ever moved, even if a room has space for both. Members will usually name bunkmates after signing up.
   - **Should:** When a request becomes mutual, move the pair together if this can be done without displacing anyone, and mail those moved. If it can't be done, the organiser should be able to see the unmet request.

3. **Adding a guest can take a bed away from someone** (`club/cabins.py`, `_keep_settled`, `settle`)
   - **Now:**
     - A and B share a 2-bed room and A adds a guest. A is processed first and takes both beds, so B is moved out, or left with no bed. This breaks the code's own rule that a person who has a bed keeps it.
     - If no room has two free beds, a member who adds a guest loses the bed they already had and is mailed "room gone". The sign-up with the guest is still accepted.
   - **Should:** Never displace a roommate. If the pair can't be roomed, keep the member's existing bed and flag the guest as unplaced, or refuse the guest with a plain sentence.

4. **"Keep together" can leave a whole group without beds** (`club/cabins.py`, `keep_together`)
   - **Now:** It accepts a group larger than any room, or larger than any space available. At the next replan the whole group is unplaced, and those who had beds lose them.
   - **Should:** Refuse with 409 and change nothing, as `pin` does for a full room.

5. **Dietary notes never reach anyone who cooks or organises** (`club/meals.py`, `set_diet`, `meal_view`)
   - **Now:** `notes` is saved, but only the member's own diet view reads it. The raw export is the only other place it appears. Someone writing "severe, carry an EpiPen" or "no dairy either" would think they had told the club.
   - **Should:** Show the notes to organisers, and to the cook if that fits the privacy rule, next to each person's diet and allergies.

6. **Past and cancelled trips still send meal mails** (`club/timed_work.py`, `do_what_is_due`; `club/meals.py`, `keep_up`)
   - **Now:** `meals.keep_up` runs for every trip ever saved. If a member later adds a peanut allergy, the cook and contacts of an old trip are mailed that "someone going" is allergic. The same applies to cancelled trips, and to shopping top-up mails when a diet changes.
   - **Should:** Run the meal upkeep only for trips that are still open, as the room plan does.

7. **A cook named after an allergy was flagged is never told** (`club/meals.py`, `_allergy_news`)
   - **Now:** The allergen is marked as told for the meal, whoever received it. Cooks are often named later, and get no mail.
   - **Should:** Mail a newly named cook about the flags already on that meal.

8. **A very large ingredient amount stops the service working** (`club/meals.py`, `_ingredients`)
   - **Now:** `"per_person": 1e999` (read as infinity), `Infinity` and `NaN` are accepted. The shopping calculation then raises an error. It runs on every request and clock tick, so once someone is eating that meal, requests across the whole service fail.
   - **Should:** Refuse any amount that is not a finite, sensible number, with a 4xx.

9. **People on the waiting list can record costs** (`club/costs.py`, `on_trip`)
   - **Now:** `booking_of` includes waiting bookings, so someone who never got a place can add a cost and appear in the settlement as owed money. They are then refused when they try to view the costs.
   - **Should:** Count only going members, plus late drop-outs who still pay. Organisers stay allowed.

10. **Dropping out of a cancelled trip can still be charged** (`club/places.py`, `drop_out`; `club/costs.py`, `sharers`)
    - **Now:** A going member who drops out of a cancelled trip within 24 hours of its start is recorded as a late leaver and shares its costs. Someone who drops out of the same cancelled trip earlier is removed from the costs.
    - **Should:** A drop-out after cancellation should not count as a late drop-out.

11. **Meal warnings can go to nobody** (`club/meals.py`, `_contacts`)
    - **Now:** If a trip's contacts have left the club or are no longer organisers, and no cook is named, allergy warnings are silently marked as sent. "Cook gone" warnings are lost too, as are top-ups with no shopper.
    - **Should:** Fall back to the club contact or first organiser, as reply addresses already do in `post.py`.

12. **Guests are missing from "who you're sharing with"** (`club/cabins.py`, `member_view`, `_mates_text`)
    - **Now:** Only members' names are listed. A roommate's guest, who has a bed in the same room, is not mentioned in the reply or the mail. A room with one member and their guest shows that member only.
    - **Should:** Include guests, by name or as "Mary O.'s guest".
