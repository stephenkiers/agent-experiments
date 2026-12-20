# Change 19: say by the day before whether you eat

The cook shops the evening before and needs the numbers to stop moving.

- Members going on a trip say whether they eat a meal with
  `POST /trips/{id}/meals/{meal_id}/attendance` and `{"eating": true}` or `{"eating": false}`.
- A new setting in `DATA_DIR/config.json`: `meal_answers_close_day_before`, true or false,
  default false, which changes nothing. Any other value stops the server from starting with one
  plain line.
- When it is true, for a meal that has a date, a member's answer is taken until the end of the
  day before the meal's date; after that it is refused with 409 and a plain `message`. Meals
  without a date are not affected.
- Each meal in `GET /trips/{id}/meals`, asked by someone going, has `answer_by`: the time (UTC,
  written like other times) from which their answer is refused, or null when there is none.
- An organiser may still change a member's answer at any time by adding `member_id` to the body.
  A member who names someone else is refused with 403.
