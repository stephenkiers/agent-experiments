# Change 13: which day each meal is on

On a three-day trip "dinner" is not enough to know which dinner.

- A meal may have a `date`: a calendar day written `YYYY-MM-DD`, or null, which is the default.
- `POST /trips/{id}/meals` and `PATCH /trips/{id}/meals/{meal_id}` accept `date`; null clears
  it. Anything that is not a real date is refused with 400 and a plain `message`. Changing it is
  refused with 409 once the meal plan is locked, like a change to the meal's name.
- Each meal in `GET /trips/{id}/meals` has `date`. Meals with a date come first, earliest date
  first, then meals without one; within each, in the order they were added. A plan with no dates
  lists as today.
- `GET /trips/{id}/meals?date=2027-05-01` lists only the meals on that day. A value that is not a
  date is refused with 400.
- The export (`GET /export`) carries each meal's date. An export made before this change must
  still load with `IMPORT_FILE`; its meals have no date.
