# Change 28: the trip sheet the evening before

The leaders want one mail the day before with everything they need at the meeting point.

- A new setting in `DATA_DIR/config.json`: `trip_sheet_hour`, a whole number from 0 to 23, or null
  (the default), which sends nothing. Any other value stops the server from starting with one
  plain line.
- When it is set, at that hour in the club's time zone on the day before the trip's date (both
  taken in the club's time zone, whoever reads the sheet), the trip's contacts get a mail of kind
  `trip_sheet`. It is sent once per trip, not for a cancelled trip, and not for a trip created or
  moved after its sheet time.
- Its body has the trip's title, time and meeting point; one line for each person going, in
  sign-up order, with their name, `+ <guest name>` if they bring one, and their room or
  `no room`; then `Diets: ` with the number going of each diet (such as `none 5, vegan 1`); then
  `Allergies: ` with the allergies among them, or `none`.
- `GET /trips/{id}/sheet`, organisers only (members get 403), answers 200 with `{"text": ...}`:
  the body the mail would have now.
