# Change 61: find a trip

We now have ninety trips in the list and people scroll until they give up.

- `GET /trips` accepts more things to ask for, alone or together, and together with those it already
  takes (`grade`, `series`, `for_me`, `past`). A trip is listed only when it meets all of them. The
  order is the usual one, and `past=1` is still needed to see trips that have started.
- `from=YYYY-MM-DD` and `to=YYYY-MM-DD` list the trips that have at least one of their days on or
  between those two dates, first and last included, by the caller's calendar. One may be given without
  the other. Something that is not a date, or a `from` later than `to`, is refused with 400.
- `q=` lists the trips that have every word of it somewhere in the title or in the meeting point, as a
  whole word or a part of one. Capitals make no difference. A blank `q` leaves nothing out.
- `leader=N` lists the trips led by that member. A number that leads nothing gives an empty list;
  something that is not a number is refused with 400.
- `free=1` lists the trips on which the caller has no booking and would be going at once if they
  signed up now, by themselves and without a guest. A trip that would make them wait, or refuse them
  for any reason, is not listed. Anything but `1` is refused with 400.
- `limit=N`, a whole number from 1 to 100, gives the first N of the trips found, and the reply then
  also has `more`: true when there are others after them. `after=<trip id>`, which may be used with or
  without `limit`, starts just after that trip in the usual order, also when that trip is not itself
  one of those asked for. An `after` that is not the number of a trip is refused with 400.
- Without `limit` the reply has no `more`, and without any of these the call answers as today. Each
  refusal has a plain `message`.
- Asking books nothing, changes nothing and sends nothing.

Example: a three-day trip from Friday 30 April to Sunday 2 May 2027 is found by `from=2027-05-02`, by
`to=2027-04-30` and by `from=2027-05-01&to=2027-05-01`, and not by `from=2027-05-03`.
