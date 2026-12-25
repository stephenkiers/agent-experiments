# Change 46: the walks I have done

- `GET /me/history`, any member, answers 200 with `{"trips": [...], "count": N, "distance_km": N}`.
- `trips` are the trips that have started, are not cancelled, and that the caller was going on when
  they started, latest first. Having only been on the waiting list does not count.
- Each entry has `id`, `title`, `starts_at`, `date` (the day it started, `YYYY-MM-DD`), `grade`,
  `distance_km`, `leader_name` and `guest_name` (each null when there is none), and `present`: true,
  false, or null when nobody marked them.
- A trip on which the caller is marked absent is listed, but it is not in `count`, and nor is its
  distance in the total. A trip on which they are not marked counts. A trip with no distance adds
  nothing. The total has at most one figure after the point and is 0 when there is nothing to add.
- `?year=2027` keeps only the trips whose `date` is in that year, and `count` and `distance_km` are
  then for those alone. Anything that is not four figures is refused with 400 and a plain `message`.
- `GET /members/{id}/history`, organisers only (members get 403), is the same list for another
  member, as that member would see it: the dates and the year are that member's. Only
  `leader_name` is written as the organiser sees names. It takes `year` too. A member who does not
  exist or has been removed answers 404.
- A walk done as somebody's guest is not in anybody's history but that member's.
- Nothing here changes `GET /me/trips`, which still lists what is to come.

Example: a trip with a distance of 12.5 that a member walked, one of 8 on which nobody was marked,
and one of 20 on which they are marked absent: three trips, `count` 2, `distance_km` 20.5.
