# Notes on the faults for T21a–T30c

## How they were checked

- `prove.py` could not run here, for two reasons:
  1. The runner crashes before it runs anything. `prove.main()` calls `checks.load()`, and
     `checks.run()` calls `load()` again. `lib.register` then fails with
     `AssertionError: two checks named T01a`. A workaround is to clear `lib.CHECKS` before each
     load, or to make `load()` load only once.
  2. The sandbox blocks binding local ports, so the check servers cannot start (`PermissionError`).
- What was run instead: every edit applies cleanly (each `old` occurs once). Each faulted tree also
  ran `service/tests` (in-process, no port). Two failures are already there on the clean tree. Each
  fault except T21b, T24b, T24c, T28a and T29b also breaks the service's own unit test for the
  same feature. Those five break no unit test, so they were traced through their checks by hand:
  - T21b (floor): 1001 split 33/67 gives 330 + 670, and the leftover penny makes Ben's share 331,
    not the 330 the check wants.
  - T24b (club zone): at 18:05Z on 1 June it is 19:05 in London, so Bishkek gets no `pay_late`.
  - T24c: `owed` is in `privacy.OWN_FIELDS`, so the post does not remove the payee's email from it.
  - T28a: once Pete is removed, the sheet goes to Pete's address or to nobody, never to the desk.
  - T29b: 2500 × 0.0302 + ½ gives 76, not 75.
- Please re-run `prove.py --only faults` where servers can start.

## Weak spots in the checks

- **T30b, the ticket 03 rule (people only waiting get no `meal_moved`).** This rule is enforced in
  two places. `MealDesk._move_meal` only goes through `trip.going`, and `Post._kept_from_waiting`
  drops every meal and room mail to people only waiting. A fault in the meal-moved code alone
  cannot make a waiting member get the mail. Making the post send it would break the rule for all
  meal and room mails, not just this one. So the T30b fault targets the other half of the check: a
  date given for the first time sends `meal_moved`. The waiting-list half of T30b cannot be
  tripped by a fault in that one place.
