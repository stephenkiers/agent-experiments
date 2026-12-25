# Change 8: tell the organisers when someone has no bed

When the rooms are full, a new booking is left without a bed and nobody notices until the hut.

- A new setting in `DATA_DIR/config.json`: `no_bed_alert`, true or false, default false, which
  changes nothing. Any other value stops the server from starting with one plain line.
- When it is true, each time someone going on a trip that has rooms is left without a bed (they
  are listed in `unplaced` in an organiser's `GET /trips/{id}/cabins`), the trip's contacts get a
  mail of kind `no_bed` naming that person and the trip. Each person is told about once; again
  only if they are given a bed and later lose it.
- A trip that is cancelled or has started sends no such mail, and nor does a trip with no rooms.
- A trip's contacts are the organisers in its `contacts` list, which every trip shows and
  `PATCH /trips/{id}` sets (the organiser who created it, unless changed). From now on, every new
  mail to a trip's contacts goes, one mail each, to those contacts who are still organisers in the
  club; if none is left, to the club contact (`club_contact` in config.json), or if that is not
  set, to the first organiser (`ORGANISER_EMAIL`). The empty-place alert already works this way.
