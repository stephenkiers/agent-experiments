# Change 58: tell us when somebody drops out

In the last week we want to know at once, not when the cook does not appear.

- A new setting in `DATA_DIR/config.json`: `dropout_alert_days`, a whole number, 1 or more, or null
  (the default), which sends nothing. Any other value stops the server from starting with one plain
  line.
- When it is set, each time somebody stops being one of the people going on a trip, from midnight at
  the beginning of the day that many days before the trip's date until it starts, the trip's
  contacts get a mail of kind `dropout_alert`. Date and midnight are in the club's time zone, whoever
  reads it. It does not matter how it came about: by dropping out, by an organiser's doing, by
  changing to another trip or by leaving the club.
- Its subject names the member and the trip. Its body has the member's name, with `+ <guest name>`
  after it if they were bringing one, and then these lines:
  - `Going: N of M`: the places taken and the places of the trip, once any place that came free has
    been passed on;
  - `Waiting: N`: how many bookings are still waiting then;
  - `Was: ` and what they had taken on, separated by commas, in this order: `leader`; `cook (<meal>)`
    and `shopper (<meal>)`, meal by meal in the order the trip lists them; `driver`; and the names of
    their duties, in the trip's order. Or `Was: nothing` if they had taken on none of these.
- Someone who was only waiting, a guest who alone stays behind, and a trip that is cancelled cause no
  such mail. Nor does somebody dropping out earlier than that; and nothing is sent about them later.
- If somebody signs up again and drops out again, that is told again.
- The other mails that a drop-out causes are sent as before.
