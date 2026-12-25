# Change 35: a cost shared equally by some of us

Four of the ten took the cable car. Working out percents for that is silly, and thirds do not work
at all.

- `POST /trips/{id}/costs` and `PATCH /trips/{id}/costs/{cost_id}` accept `shared_by`: a list of
  one or more member ids, none listed twice, each going on the trip. A list that breaks this is
  refused with 400 and a plain `message`. Null shares the cost the usual way.
- Only those members share the cost, equally by head: a member who has a guest counts twice, and
  owes both parts. Unlike a `split`, the guest does count.
- Odd pennies go one each to the first heads in sign-up order, as when everyone shares, whatever
  order the list is in.
- Someone in the list who is no longer going still shares it, as one head, and comes after those
  who are going (in the order of the list, if there are several). A guest who joins later counts
  from then on.
- `shared_by` and `split` both given, neither null, is refused with 400. A `PATCH` that gives one of
  them takes the other away; a `PATCH` that mentions neither leaves the sharing alone.
- Each cost in `GET /trips/{id}/costs` has `shared_by`, as given, or null.
  `GET /trips/{id}/settlement`, the trip pack and the mails sent when costs are settled reflect it.
- Someone who shares a cost in this way may see the trip's costs, and their own part of its
  settlement, even when they are no longer going.
- The export (`GET /export`) carries it. An export made before this change must still load with
  `IMPORT_FILE`; its costs have no such list.

Example: 1000 pence shared by Ann, who signed up first and brings a guest, and Bo, is 667 for Ann
and 333 for Bo.
