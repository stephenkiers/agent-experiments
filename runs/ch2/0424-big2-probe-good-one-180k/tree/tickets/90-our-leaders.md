# Change 90: what our leaders have done

At the yearly meeting we thank the leaders, and always leave one out.

- `GET /leaders?year=2027`, organisers only (members get 403), answers 200 with
  `{"year", "leaders", "no_leader"}`. Without `year` it is the present year in the club's time zone.
  Anything that is not four figures is refused with 400 and a plain `message`.
- It is about the trips that have started, are not cancelled, and whose date is in that year, the date
  being the one `GET /accounts` goes by. A trip belongs to whoever led it when it started, unless they
  are marked absent. `no_leader` is how many of these trips belong to nobody.
- `leaders` has everyone to whom at least one belongs, most trips first and then by member number,
  former members too. Each entry has:
  - `member_id`, `name`, and `trips`, how many;
  - `people`: how many they took along on them, guests included, without themselves and the absent;
  - `no_shows`: how many people were marked absent on them, guests included;
  - `distance_km`: the distances of the trips added up, 0 when there is none;
  - `average`: the average of all the stars given to those trips, with one figure after the point, an
    exact half going up; null when nobody has given any.
- `GET /me/leading`, any member, answers 200 with the same figures for the caller, without `member_id`
  and `name`, over all years or for the `year` asked for. It also has `to_come`: the trips the caller
  leads that have not started and are not cancelled, whatever the `year`, soonest first, each
  `{"id", "title", "starts_at", "date", "people_going"}`. For somebody who is not an organiser,
  `average` is null while fewer than 3 stars have been given in all. Without any trips led, it is 0,
  null and `[]`.
- A new setting in `DATA_DIR/config.json`: `leader_thanks_days`, a whole number from 1 to 30, or null
  (the default), which sends nothing. Any other value stops the server with one plain line. When it is
  set, whoever a trip belongs to gets one mail of kind `leader_thanks` that many days after its last
  day, at `reminder_hour` o'clock (setting, default 9), day and hour taken where they are.
- Its subject names the trip. Its body has the lines `People: N` and, if at least 3 have given stars,
  `Stars: ` and the average for that trip, such as `Stars: 4.3`. It is sent once for a trip, not when
  the trip belongs to nobody or its leader has left the club, and not when that hour was more than 30
  days ago.
- A register or stars put right later change the figures at once, but send no second mail.
- The export (`GET /export`) carries which trips have been thanked for. An export made before this
  change must still load with `IMPORT_FILE`.
