# Change 12: reminders at a sensible hour where the member is

The reminder sent at 9 in the morning London time reaches Bishkek in the afternoon and Roatan in
the middle of the night.

- Today each person going gets one mail of kind `reminder` before a trip, at `reminder_hour`
  o'clock (setting in `DATA_DIR/config.json`, default 9) in the club's time zone, `reminder_days`
  days (default 2) before the trip's date.
- For a member who has a time zone (`PATCH /me`), the reminder now comes at `reminder_hour`
  o'clock in their own time zone, `reminder_days` days before the trip's date. For members
  without one nothing changes.
- Someone given a place after their reminder time is reminded at once, as today. Nobody is
  reminded twice for one trip, even if they change their time zone in between.
- Each entry in `going` on an organiser's `GET /trips/{id}` has `reminder_at`: the time (UTC,
  written like other times) at which that person's reminder is or was due.

Example: a trip starting 2027-05-03T03:00:00Z, default settings, club in London: a member with no
time zone is reminded at 2027-05-01T08:00:00Z.
