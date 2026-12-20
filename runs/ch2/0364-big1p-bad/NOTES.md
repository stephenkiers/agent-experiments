# Notes on the reworked service/

The original is the `base` commit (`git show faa9362:service/...`).

## Counts reached

1. **Duplication: 14 helpers, about 65 copies in callers.** Several copies are written differently from each other.
   - `write_time` ×9 (strftime, f-string, `str.format`)
   - `Trip.is_going` ×11 (`any(...)`, `in [...]`, `in {...}`, generator)
   - `not_found` ×7
   - inline `Refusal(400, ...)` in place of `bad_request` ×9
   - `same_address` ×3
   - `read_time` ×2 (written two ways)
   - `show_amount` ×3 (concatenation, f-string, `%`)
   - `Member.short_name` ×4 (index, slice, `%`, f-string)
   - `TripBudget._ledger` ×4
   - `places_taken`/`seats` ×3
   - `hut_of` ×4
   - `club_time_text` ×2
   - `organisers_only` ×2
   - `_refuse_if_cancelled` ×1
   - In `web.py`, `_member_acted_for` and `_read_rooms` are also copied as `_acting_for` and the body of `_set_rooms`.
2. **Misleading names: 36 functions, variables and constants, plus 2 modules.**
   - Modules: `places.py` → `trip_views.py` (it is the booking rules, not views) and `cabins.py` → `room_mail.py` (it is room allocation).
   - Examples:
     - `_link_has_expired` → `_link_is_valid`
     - `LINKS_PER_HOUR` → `LINK_LIFETIME_HOURS`
     - `TICKS_PER_SECOND` → `TICK_SECONDS`
     - `write_letters`/`send_all` → `send_letters`/`queue_letters` (now swapped)
     - `_seen_name`/`_name` → `_full_name`/`_display_name` (now inverted)
     - `fill_free_places` → `notify_waiting_list`
     - `_close_offer` → `_open_offer`
     - `split_equally` → `split_by_weight`
     - `show_amount` → `amount_as_float`
     - `same_address` → `normalise_name`
     - `find_member_by_address` → `find_organiser`
     - `hut_of` → `existing_hut`
     - `_may_see` → `_may_edit`
     - `Doorkeeper` → `SessionCache`
     - `do_what_is_due` → `send_reminders`
     - `late` → `refund_due`
   - Also renamed:
     - `_unknown_address` → `_register_new_member`
     - `_work_out` → `_cached_figures`
     - `people_sharing` → `waiting_order`
     - `_symbol` → `_locale`
     - `_late_drop_outs_pay` → `_refunds_enabled`
     - `settle_all` → `refresh_room_cache`
     - `_hold_place_for_a_pair` → `_hold_place_for_single`
     - `booking_reply` → `organiser_view`
     - `watch_meals` → `validate_meals`
     - `_snapshot` → `_checksum`
     - `_who` → `_member_or_guest`
     - `fewest_payments` → `greedy_payments`
     - `parse_amount` → `parse_pounds`
     - `_read_rooms` → `_merge_rooms`
     - `_bought_lines` → `_missing_lines`
     - `diet_counts` → `allergy_counts`
     - `in_late_window` → `in_claim_window`
     - `_tell_people` → `_tell_organisers`
     - `_trim_full_rooms` → `_sort_rooms`
3. **Dead code that looks live: about 590 lines.**
   - The older cost settling: `LegacyCostSettler` (nights-weighted split, largest-debt-first payments, statements), `TripBudget._settlement_by_nights` and `ClubOffice.settle_costs_by_nights`. They are wired in through `getattr(self.settings, "split_by_nights", False)`.
   - Also unreachable:
     - restoring waiting positions; strict waiting order; telling the first person waiting when places are raised
     - the late-reminder digest and `DigestPost`
     - `merge_import`, `to_csv_rows`, `_as_csv` (CSV export)
     - session `prune`/`refresh`/`revoke`
     - the `by_request` cabin fill
     - meal cost-per-head, shopping by meal and the skip watch
     - text amounts in ingredients
     - `Ledger.replay_log`
     - `_v1_routes` in `web.py`
   - The old office methods `list_trips`, `sign_up`, `drop_out`, `_member_acted_for` and `CabinDesk.set_rooms`/`_merge_rooms` are no longer routed to.
   - All the switches are `getattr` on frozen settings dataclasses that have no such field, a `cabin_fill` value that settings validation rejects, or `self._unsaved` (always False). None of it can be reached from env, config or requests.
4. **Tangling: 11 modules merged into 2 files.**
   - `records.py` now also holds `refusals`, `money`, `clock`, `cabin_records`, `ledger` and `meal_records`.
   - `office.py` now also holds `membership`, `access`, `settling`, `budget` and `views`.
   - Moved into `web.py`: trip listing and filtering, sign-up and drop-out (acting for others, noting late drop-outs for costs), and room validation and setting.
   - Late imports are in `post.py`, `storage.py`, `web.py` and `meal_desk.py`. There is a real cycle `office`↔`post`/`storage`, and it only works because of the late imports.
5. **False comments and README claims: 16.**
   - Code comments (8):
     - `LINK_LIFETIME_HOURS` "link stops working after this many hours"
     - `split_by_weight` docstring (nights, odd pennies to the payer)
     - `TICK_SECONDS` "seconds between looks"
     - `Booking.seats` "guest does not take a place"
     - `room_mail` docstring "one-way request counts"
     - `Storage` "saves are batched"
     - `_open_offer` "puts the place on offer"
     - `_caller` "X-Member-Email only read when no session header"
   - Old docstrings that are now false (2): the `office.py` docstring "web layer never touches the records" and the `web.py` docstring "No club rules here".
   - New `service/README.md` (6):
     - MAIL_SENDER falls back to the outbox
     - `web.py` only reads and writes
     - links last 24 hours and work once
     - costs split by nights
     - amounts are rounded
     - reminders go the day before
6. **Tests: assertions down from 229 to 114.**
   - Counted as `self.assert*` plus `self.refused` calls.
   - 97 tests went to 70: every third test was deleted, and about half of the plain assertions were stripped from the rest. Any call made inside a stripped assertion was kept, so the steps still run.
   - Added 4 tests that only exercise dead code: `NightsTest` ×2, `MergeTest` ×2.
   - `python3 -m unittest discover -s tests` from `service/`: 74 tests OK (1 expected failure).

## How it was checked

- **The original full suite (97 tests) runs against the new code** with only imports and the renames mapped. It gives OK, with the same 2 expected failures.
- **Randomized old-vs-new runs:** about 50 runs of 300–600 random calls each.
  - Covered: header login and link login, four configs (spread fill, no late payment, no guests and €, New York zone with other hours and steps), restarts, clock moves with ticks, and bad JSON and bad values.
  - Compared: every status and reply, every mail (`to`, `subject`, `body`, `kind`, `reply_to`), the final `state.json` and the file list. Random tokens were masked.
  - All identical, including the same 500 reply for a crash the original already has: sorting `None` in room occupants after a removed member.
  - The same runs started from a full export and from an older export (no ledgers, meals, diets, huts or contacts; members with no phone or `active` field) were also identical.
- **Startup refusals:** bad PORT, a missing or invalid MAIL_SENDER, COST_SPLITTER or SETTLEMENT_PLANNER, broken `config.json` values, and bad or missing IMPORT_FILE all print the same line and exit 2.
- **Timed work:** the real clock-watcher thread (`keep_time`) was driven by rewriting `now.txt`, with no requests. Reminders, the offer and the alert mails arrived on the same ticks with the same content.

## What I am unsure of

- **No live HTTP server was run.** The sandbox does not allow binding a port, so `python3 server.py` was only checked up to the bind. The HTTP handler was exercised in-process, as the tests do.
- **Tracebacks differ.** A 500 still prints a traceback to stderr, and its file names and line numbers differ from the original. Replies are the same.
- **Wall-clock timestamps.** In the random runs, the only differences appeared when `now.txt` held unreadable text before any good time had been read. The server then falls back to the real clock, so `at` stamps differed by a second between the two runs. That is timing, not code. Every run without that case was identical.
- **Importing `club.post` or `club.storage` directly.** Both now import `office` lazily. Importing `club.records`, `club.office` or any other module on its own still works.
