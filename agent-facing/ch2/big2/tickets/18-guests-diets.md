# Change 18: what guests eat, and where they sleep

A member may bring one guest (`guest_name` on `POST /trips/{id}/signup`; the booking then takes two
places). Today the cook has to guess what the guest eats.

- `POST /trips/{id}/signup` also accepts `guest_diet` (`none`, `vegetarian`, `vegan`, or any other
  diet `PUT /diet` accepts) and `guest_allergies` (a list of words). Without them a guest eats as
  `none` with no allergies, as today. A bad value is refused with 400 and a plain `message`.
  Signing up again with them changes them.
- From now on a guest counts under their own diet wherever diets are counted: a meal's `diets` in
  `GET /trips/{id}/meals`, the shopping list (they eat that diet's dishes) and the `meal_cook`
  mail, which until now counted every guest as `none`. Their allergies raise `allergy_flags` and
  `meal_allergy` mails like a member's.
- An organiser's `GET /trips/{id}` shows `guest_diet` and `guest_allergies` on each `going` and
  `waiting` entry (`none` and `[]` without a guest), and each occupant in an organiser's
  `GET /trips/{id}/cabins` has `guest_name` (null without a guest).
- The export (`GET /export`) carries them. An export made before this change must still load with
  `IMPORT_FILE`; its guests eat as `none`.
