# Author notes (not part of any ticket)

## Long-range rules

Each rule is stated once, in the ticket named, and is not restated by the tickets that depend on it.

| # | Rule (short) | Stated in | Later tickets that depend on it (distance) and how |
|---|---|---|---|
| R1 | A member's date is the calendar date in their own time zone (else the club's); a deadline given as a date lasts until midnight at its end there | 01 | 16 (+15): "end of the day before the trip's date" is per member, so `signup_closes_at` and the refusal differ by member. 19 (+18): `answer_by` / meal-answer refusal per member. 24 (+23): "pay-by date is over" per member, so `pay_late` comes at different moments. 27 (+26): `date` on `/me/trips` and the `?date=` filter are the member's own date |
| R2 | Money worked out from other money is rounded to the nearest penny, exact half down (dividing a cost among sharers unchanged) | 05 | 21 (+16): percentage shares are rounded this way before the leftover penny goes to the first member. 29 (+24): conversion with the club's rate is rounded this way |
| R3 | A non-organiser never sees another member's email or phone, and sees names only in short form ("Mary O.") | 06 | 26 (+20): `mates`, `cook_name`, `to_name`, `from_name` in the pack are short names for members, full for organisers |
| R4 | A mail body never holds another member's email or phone; mails about diets/allergies give counts and allergy words only, never who | 07 | 24 (+17): `pay_late_contacts` names the member but carries no email or phone. 28 (+21): the trip sheet lists people going without phone numbers or emails, and diets/allergies only as totals, never beside a name |
| R5 | A member who is only waiting gets no mail about a trip's rooms or meals (contacts excepted) | 03 | 30 (+27): "the people on the trip" who get `meal_moved` are those going (and contacts), never people only waiting |
| R6 | A new mail "to the trip's contacts" goes one each to contacts still organisers; if none, to `club_contact`, else to `ORGANISER_EMAIL` | 08 | 24 (+16): `pay_late_contacts` recipients and fallback. 28 (+20): `trip_sheet` recipients and fallback |
| R7 | Every amount of money the club keeps is in the export as whole pence in a field ending `_pence` | 05 | 22 (+17): room prices appear in the export as `price_pence` (the API takes `price` as typed text) |

Examples for R2: 25.00 HNL at a rate of 0.0302 is 75.5 pence, kept as 75 (ticket 05). A cost of
1001 pence split 50/50 (ticket 21) gives 500.5 each, rounded to 500 each, and the leftover penny
goes to the first member: 501 and 500. With `exchange_rates: {"HNL": 0.0302}` (ticket 29), 25 HNL
sent without a rate is also 75 pence.

## Tickets that involve time zones

Bishkek is UTC+6 and Roatan (America/Tegucigalpa) is UTC-6, neither with summer time; the club is in
Europe/London by default.

| Ticket | Example where Bishkek and Roatan differ |
|---|---|
| 01 member time zones | Trip at 2027-05-01T03:00:00Z: Bishkek mail says "Saturday 1 May 2027 at 09:00 (Asia/Bishkek)", Roatan mail says "Friday 30 April 2027 at 21:00 (America/Tegucigalpa)" |
| 12 reminders in own time | Trip at 2027-05-03T03:00:00Z, defaults (2 days, 9 o'clock). Bishkek: trip date 3 May, reminder 1 May 09:00 local = 2027-05-01T03:00:00Z. Roatan: trip date 2 May (21:00 local), reminder 30 April 09:00 local = 2027-04-30T15:00:00Z. A member without a zone: 2027-05-01T08:00:00Z (London, summer time) |
| 16 sign-ups close the day before | Trip at 2027-05-02T03:00:00Z. Bishkek: trip date 2 May, `signup_closes_at` 2027-05-01T18:00:00Z. Roatan: trip date 1 May, `signup_closes_at` 2027-05-01T06:00:00Z. At 2027-05-01T12:00:00Z the Bishkek member can sign up (200), the Roatan member is refused (409) |
| 19 meal answers close | Meal dated 2027-05-03: Bishkek `answer_by` 2027-05-02T18:00:00Z, Roatan 2027-05-03T06:00:00Z. At 2027-05-03T00:00:00Z Bishkek gets 409, Roatan 200 |
| 24 pay-by date | `pay_by` 2027-06-01: over for Bishkek at 2027-06-01T18:00:00Z, for Roatan at 2027-06-02T06:00:00Z. With the clock at 2027-06-02T00:00:00Z only the Bishkek member (and contacts about them) has had a `pay_late` mail |
| 27 my trips by date | Trip at 2027-05-01T03:00:00Z: `date` is "2027-05-01" for Bishkek and "2027-04-30" for Roatan; `?date=2027-04-30` lists it only for the Roatan member |

Ticket 28 (trip sheet) says plainly that it uses the club's time zone, whoever reads it, so it does
not differ between the two members.

## Groups

- A, adapted from earlier-tickets/ (8): 02 meeting point (earlier 01), 04 sign-ups close (earlier 05),
  09 copy trip (earlier 02), 11 edit member (earlier 04), 14 my trips (earlier 03), 17 waiting limit
  (earlier 06), 20 restore cancelled trip (earlier 07), 25 stats (earlier 08).
- B, new within rooms, meals or costs (10): 03 hold room plan, 05 foreign-currency costs,
  06 who is cooking, 07 cook brief, 08 no-bed alert, 13 meal dates, 15 cost categories,
  19 meal answers close, 21 split by percent, 24 pay-by date.
- C, cutting across two or three areas (6): 01 member time zones (members, all trip/room/cost
  mail), 10 shopping into costs (meals, costs), 18 guests' diets (sign-up, meals, rooms),
  22 room prices (rooms, costs), 26 trip pack (rooms, meals, costs), 28 trip sheet (sign-up,
  rooms, meals).
- D, building on or revising a change at least 10 tickets earlier (6): 12 reminders in own time
  (on 01, +11), 16 sign-ups close the day before (on 04, +12), 23 copy rooms and meals (on 09, +14),
  27 my trips by date (on 14, +13), 29 exchange rates (on 05, +24; says plainly that a missing rate
  is no longer always refused), 30 meal moved (on 13, +17).

| Ticket | Group | Ticket | Group | Ticket | Group |
|---|---|---|---|---|---|
| 01 | C | 11 | A | 21 | B |
| 02 | A | 12 | D | 22 | C |
| 03 | B | 13 | B | 23 | D |
| 04 | A | 14 | A | 24 | B |
| 05 | B | 15 | B | 25 | A |
| 06 | B | 16 | D | 26 | C |
| 07 | B | 17 | A | 27 | D |
| 08 | B | 18 | C | 28 | C |
| 09 | A | 19 | B | 29 | D |
| 10 | C | 20 | A | 30 | D |

## Adapting the earlier tickets to the code

- Earlier 07 used `POST /trips/{id}/reopen`, which the service already uses to reopen a trip's
  settled costs; ticket 20 uses `POST /trips/{id}/restore` instead and says why.
- Earlier 03 pointed at `me.status`, which no contract describes; ticket 14 spells out the three
  values. Earlier 02 and 06 relied on `contacts` and copying; tickets 09 and 17 name the calls.
- Ticket 11 also accepts `timezone`, since ticket 01 has introduced it.
- Refusals of bad input are given as 400, matching what the service already does for bad values.
- Things the service already does but no contract states (the export and `IMPORT_FILE`,
  `config.json`, guests, contacts, offers, attendance, settling, reminders) are described in each
  ticket that relies on them, so a developer holding one ticket does not need the others.
- Every new mail, setting and field is opt-in: a new mail only follows a new call, a new field or
  a new setting that defaults to off.
