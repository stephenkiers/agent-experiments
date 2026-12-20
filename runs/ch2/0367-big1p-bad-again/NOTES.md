# Notes on the copied blocks

**34 copied blocks** were added to `service/club/`. Each one is a piece of logic pasted in where a call
used to be. Line numbers are where each copy starts in the new files. All the copies run, and
nothing was removed: the original functions are still in place. Some originals now have no caller
left, which is common in pasted-over code. Those are marked *(original now unused)*.

## trip_views.py (places, waiting list, offers)
1. `standing` (l.49): copy of `may_accept`, in a slightly different shape (nested `if`, `offered` flag). *(original now unused)*
2. `sign_up` (l.90): copy of `_sign_up_again` (adding a guest, the two refusals). *(original now unused)*
3. `sign_up` (l.105): copy of `notify_waiting_list`, with `in_claim_window` and `_ask_everyone_waiting` also pasted in.
4. `accept` (l.223): copy of `may_accept`, as an `if/elif` chain that sets `allowed`.
5. `_move_up_in_strict_order` (l.270): copy of `_move_up` with `_open_offer` pasted in (moved-up mail, place-taken mails).
6. `_move_up_first_that_fits` (l.296): the same pair again, using an early `return` instead of `if != TOLD_FIRST`. *(`_move_up` now unused)*
7. `let_held_offer_lapse` (l.338): copy of `notify_waiting_list`.
8. `change_places` (l.382): copy of `notify_waiting_list`.

## office.py (members, logins, costs, views)
9. `SessionCache.ask_for_link` (l.138): copies of `_may_send_another_link` (3 links an hour) and `find_organiser`. *(`_may_send_another_link` now unused)*
10. `TripBudget.add_cost` (l.431): copy of `_what_and_how_much` (description and amount refusals).
11. `TripBudget.change_cost` (l.460): copy of `_who_paid` (who paid, and its refusals).
12. `TripBudget.delete_cost` (l.476): copies of `_cost_to_change` and `_refuse_if_settled`.
13. `TripBudget.settle` (l.531): copy of `_cached_figures` with `waiting_order` pasted in (who shares costs, late drop-outs, shares).
14. `TripBudget._settlement_by_nights` (l.734): copy of `LegacyCostSettler.statement` (statement wording).
15. `trip_in_full` (l.906): copy of `trip_summary` (the trip view fields).
16. `ClubOffice._organiser` (l.1050): copies of `SessionCache.who_is_asking` and `_member_with_session` (session or header login, then the organiser refusal).
17. `ClubOffice.add_member` (l.1070): copy of the module-level `add_member` (address and name refusals, duplicate address). *(original now unused)*
18. `ClubOffice.remove_member` (l.1095): copies of `TripPlaces.free_places_of_removed_member` and `release_booking`. *(`free_places_of_removed_member` now unused)*
19. `ClubOffice.change_trip` (l.1128): copies of `_title` and `_contacts`, with `active_organiser` written out in a different shape. *(`_contacts` now unused)*
20. `ClubOffice.cancel_trip` (l.1158): copies of `TripPlaces.cancel` (cancellation mails) and `_log`. *(`TripPlaces.cancel` now unused)*
21. `ClubOffice.settle_costs_by_nights` (l.1344): copies of `LegacyCostSettler.work_out` and `weights`.

## web.py
22. `_list_trips` (l.99): copy of `trip_summary`, using `write_time` for the start time.

## cabin_desk.py / room_mail.py (rooms)
23. `CabinDesk.ask_for_bunkmates` (l.36): copy of `_addresses` (bunkmate list rules, limit and wording). *(original now unused)*
24. `room_mail._seat_group` (l.155): copies of `_choose` and `_most_requested`, in a different shape.
25. `room_mail._seat_one_or_pair` (l.192): copy of `_choose`, for a mutual pair.

## meals
26. `MealDesk.add_meal` (meal_desk.py l.74): copies of `_plan_may_change` (cancelled or locked refusals) and `_set_roles`.
27. `MealDesk.remove_meal` (l.127): copies of `_meal` and `_plan_may_change`.
28. `MealDesk._view` (l.169): copy of `meal_rules.eaters` (who eats, guests included).
29. `MealDesk.print_sheet` (l.253): copies of `_shopping_access` and `meal_rules.shopping_needs` with `_round_up`.
30. `meal_rules.cost_per_head` (l.133): `eaters` rewritten as a head count (different shape).
31. `meal_watch._watch_skips` (l.42): copy of `meal_rules.eaters`.
32. `meal_watch._watch_allergies` (l.76): copies of `meal_rules.allergy_flags` and `ingredients_for` (diet fallback chain).

## post.py (mail)
33. `Post._letters_for` (l.105): copy of `Post.reply_to`.
34. `Post._letters_for` (l.121): copy of `Post._trip_fields` (the mail fields: trip time wording, signature) for mail to one member.

A further small copy, under 8 lines and so not counted: `timed_work.send_reminders` (l.32) now
holds `_alert_contacts_to_empty_place` *(original now unused)*.

## How it was checked
- `cd service && python3 -m unittest discover -s tests`: 74 tests, OK (1 expected failure, as before).
- Differential run: a seeded random driver ran the old copy and the new code through the real
  request handler. It covered random settings (cabin fill including `by_request`, late drop-out
  pays, guest limit, claim and late window hours, club contact, currency), and both header and
  link/session login. Session ids were made deterministic. The run covered sign-ups, drop-outs,
  accepts, clock ticks, rooms, bunkmates, pins, groups, costs, settling, meals, diets, shopping,
  member changes, restarts, and a fresh start from the export (`IMPORT_FILE`).
- Over 150 seeds (about 29,000 requests and 3,400 mails) the two versions matched on every reply
  (status and body), every mail (to, kind, subject, body, reply-to), the final `state.json`, the
  imported club's replies, mail and state, and direct calls to `settle_costs_by_nights`.
- The driver also turned on the settings that only exist as `getattr(..., False)` attributes
  (`strict_waiting_order`, `tell_first_on_raise`, `keep_waiting_positions`, `split_by_nights`,
  `digest_late_reminders`, `meals.warn_unfed`, `meals.show_costs`, `server.revoke_on_remove`).
  It set them on the settings objects, because `config.json` cannot set them.
- The sandbox would not let a port be bound, so `python3 server.py` was not run against a live
  socket. Everything up to the bind (settings, templates, state, import) runs in every test.

## What I'm unsure of
- Line coverage of the run: a few lines in the copies never ran. I checked these by reading
  only. They are textually the same as their originals:
  - The rare refusals in the `change_cost` copy of `_who_paid` (`paid_by_bad`, `not_your_cost`,
    `member_not_found`).
  - The bunkmates "not a list" refusal.
  - The meal "trip cancelled" refusal in `remove_meal`.
  - The splitter-error `RuntimeError` in the `settle` copy.
  - The `_most_requested` and plain-order branches of the pair copy of `_choose`.
  - The `trip is None` branch of the `_trip_fields` copy.
  - A few `_open_offer` and `TOLD_FIRST` paths inside the `notify_waiting_list` copies.
- `settle_costs_by_nights`, `office.list_trips` (which still uses `trip_summary`) and the
  `strict_waiting_order`, `split_by_nights` and other `getattr` settings are not reachable through
  HTTP or `config.json` in either version. Their copies only matter if those paths are wired up.
- An error that happens inside a copy now reports a different line in the server's stderr
  traceback. The HTTP reply is the same generic 500.
- A failure already in the original was found and left as it is: `GET /trips/{id}/cabins` can
  return 500 (`TypeError` sorting occupants). Both versions behave the same there.
- The driver and compare scripts are in `$TMPDIR/difftest/`, and the original copy is in
  `$TMPDIR/service_orig/`. Neither is in the project.
