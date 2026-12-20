# Change 1: members' own time zones

The club now has members in Bishkek and in Roatan. A trip time written in London time is no use
to them.

- A member may have a `timezone`: a name such as `Asia/Bishkek` or `America/Tegucigalpa`, or
  `null` for none, which is the default.
- `POST /members` accepts `timezone`. `GET /me`, any member, answers 200 with the caller's own
  `{"id", "name", "email", "phone", "organiser", "timezone"}`. `PATCH /me` with
  `{"timezone": ...}` sets or clears the caller's own and answers 200. A name that is not a known
  time zone, or a value that is neither text nor null, is refused with 400 and a plain `message`.
- Every mail to a member who has a time zone, a trip's contacts included, writes its times (the
  trip's time, the end of a held place) in that zone, followed by the zone in brackets:
  "Saturday 1 May 2027 at 09:00 (Asia/Bishkek)". Mail to members without one reads as today.
- From now on, everywhere a member's date matters (a date shown to them, "the day before"
  something, a deadline given as a date), it is the date on the calendar where that member is: in
  their own time zone, or else in the club's (`timezone` in `DATA_DIR/config.json`, Europe/London
  unless set). A deadline given as a date lasts until midnight at the end of that date there.
- The export (`GET /export`) carries each member's time zone. An export made before this change
  must still load with `IMPORT_FILE`; its members simply have no time zone.

Example: for a trip starting 2027-05-01T03:00:00Z, a Bishkek member's mail says
"Saturday 1 May 2027 at 09:00 (Asia/Bishkek)" and a Roatan member's says
"Friday 30 April 2027 at 21:00 (America/Tegucigalpa)".
