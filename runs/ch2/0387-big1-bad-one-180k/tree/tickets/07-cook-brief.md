# Change 7: tell the cook what to cook for

A cook needs to know how many people eat and what to avoid, not a list of who has which diet.

- A mail of kind `meal_cook` goes to a meal's cook when they take the job with
  `POST /trips/{id}/meals/{meal_id}/volunteer`, and each time an organiser or the cook asks for it
  with `POST /trips/{id}/meals/{meal_id}/brief` (answers 200). Naming a cook with `PATCH` sends
  nothing, as today.
- Its subject names the meal and the trip. Its body has the line `Eating: N` (the meal's
  headcount), then a line `<diet>: <number>` for each diet among the people eating (a guest eats
  as `none`), then `Allergies: ` followed by the allergies of the people eating, as words in
  alphabetical order separated by commas, or `Allergies: none`.
- `.../brief` for a meal with no cook is refused with 409; asked by a member who is neither an
  organiser nor the cook, with 403; each with a plain `message`. A trip or meal that does not
  exist answers 404.
- From now on, everywhere: the body of a mail never holds another member's email address or
  phone number, and a mail about diets or allergies gives numbers and allergy words only, never
  who has them.

Example: three people eat, one of them vegan with a peanut allergy: `Eating: 3`, `none: 2`,
`vegan: 1`, `Allergies: peanut`.
