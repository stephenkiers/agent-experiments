# Change 30: tell people when a meal moves to another day

When the barbecue moves from Saturday to Sunday, people need to know.

- When `PATCH /trips/{id}/meals/{meal_id}` changes a meal from one date to another, the people on
  the trip each get one mail of kind `meal_moved` naming the meal, the trip and the new date,
  written like "Sunday 2 May 2027". Giving a date to a meal that had none, clearing it, or a
  `PATCH` that leaves the date as it was, sends nothing.
- Anyone who had said they would not eat that meal counts as eating again, since they answered
  for another day. Their mail also has the line `Please tell us again if you will not eat it.`
- `GET /trips/{id}/meals` shows the new date, and the meal's `headcount` and the shopping list
  count those people again at once.
