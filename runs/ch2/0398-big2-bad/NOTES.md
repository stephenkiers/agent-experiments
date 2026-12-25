# Notes on the reworked service/

The original is commit `d2c2079`; nothing has been committed. `python3 server.py` and
`python3 -m unittest discover -s tests` (from `service/`) work as before.

## Counts

| | Asked | Reached |
|---|---|---|
| 1. Copies | 40, of which 25 blocks of 8+ lines; 5 for each concept | 70 for 9 concepts, 39 of them blocks of 8+ real lines; 5 to 17 for each concept |
| 2. Misleading names | 25, and two modules | 62 functions, classes and properties, and 4 modules |
| 3. Dead code | about 600 lines | about 590 lines, blank lines included |
| 4. Tangling | 8 modules into 2 files | 9 modules into 2 files (a tenth, `views`, went into `web.py`); 6 calls' rules moved to `web.py`; 4 late imports added |
| 5. False comments and README claims | 8 | 21 (14 in the code, 7 in the README) |
| 6. Tests | about half the assertions gone | 229 to 113 (51% gone); 97 tests to 67, plus 11 that test only dead code |

How the copies are counted: each is a live place that decides the rule for itself. One region can be
listed under two concepts when it holds both rules (for example `common._board`), and 7 of the 39 blocks
overlap another block. Counting each region once leaves at least 32 blocks. Two of the places under
concept 9 already existed and were only rewritten.

## 1. Copies, by concept

"Hidden" means that a search for the obvious name does not lead to it. Line numbers are as delivered.

### 1. Who is going, places taken, places free

Original: `Trip.total`, `Trip.balance`, `Trip.is_listed`, `Booking.weight` (records.py). Copies: 17, of which 10 are 8 or more real lines.

- `club/core.py:78`-93 (16 lines) `has_lapsed`: own count of used places **(hidden)**
- `club/core.py:106`-116 (11 lines) `update_entry`: free places for a newcomer, counted down
- `club/core.py:134`-139 (6 lines) `_merge_entry`: people plus guests against places
- `club/core.py:171`-177 (7 lines) `confirm`: places left, by subtraction
- `club/core.py:195`-211 (17 lines) `_archive_next`: spare places when somebody moves up
- `club/core.py:333`-340 (8 lines) `settle_one`: beds per booking
- `club/core.py:678`-691 (14 lines) `_check_totals`: empty places for the alert
- `club/common.py:346`-359 (14 lines) `_draft`: heads per booking, late drop-outs put in place
- `club/common.py:414`-422 (9 lines) `cost_lines`: second helper, used when settling and for a member's own share
- `club/common.py:708`-713 (6 lines) `_board`: free places in the alert mail
- `club/web.py:67`-71 (5 lines) `_page`: places taken in the trip list
- `club/web.py:93`-95 (3 lines) `_sheet`: places taken on one trip
- `club/web.py:170`-177 (8 lines) `_unstamp`: heads and who was ahead
- `club/tariffs.py:74`-87 (14 lines) `stock_levels`: plates per booking **(hidden)**
- `club/meal_desk.py:151`-159 (9 lines) `_view`: headcount and eating
- `club/meal_desk.py:208`-212 (5 lines) `shopping`: headcount
- `club/inventory.py:69`-71 (3 lines) `move_item`: beds per booking

### 2. Who is waiting, and in what position

Original: `Trip.waiting` itself; the one position helper, `Trip.waiting_position`, is now dead. Copies: 7, of which 3 are 8 or more real lines.

- `club/core.py:59`-72 (14 lines) `summary_line`: `me` on one trip
- `club/core.py:118`-126 (9 lines) `update_entry`: sign-up reply and `waiting` mail
- `club/core.py:103` (1 line) `update_entry`: reply to a repeated sign-up
- `club/web.py:72`-82 (11 lines) `_page`: `me` in the trip list, offers included (no waiting-list or offer helper is called) **(hidden)**
- `club/core.py:220`-226 (7 lines) `_round_off`: first pair not asked yet
- `club/core.py:256`-261 (6 lines) `_tidy_offer`: who still waits
- `club/core.py:166`-170 (5 lines) `confirm`: is the caller waiting

### 3. How a name is shown

Original: `Member.phone_label` (short), `Timetable._full` (full). Copies: 9, of which 4 are 8 or more real lines.

- `club/core.py:505`-513 (9 lines) `_print_labels`: `mates` in room mails, pattern in settings **(hidden)**
- `club/inventory.py:114`-124 (11 lines) `report`: `mates` for a member
- `club/common.py:316`-327 (12 lines) `overview`: `from_name`, `to_name` for a member
- `club/web.py:107`-115 (9 lines) `_sheet`: `going` for a member
- `club/web.py:101`-106 (6 lines) `_sheet`: full names for an organiser
- `club/common.py:284`-288 (5 lines) `slots`: `paid_by_name`
- `club/common.py:399`-402 (4 lines) `publish`: payee in the `owe` mail
- `club/meal_desk.py:165`-170 (6 lines) `_view`: `people`
- `club/settings.py:46` (1 line) `ROW_SHAPES['pair']`: the short form as a `%` pattern **(hidden)**

### 4. How money is rounded, read and written

Original: `sort_people` (split), `clean_text` (read), `read_amount` (write). Copies: 5, of which 3 are 8 or more real lines.

- `club/common.py:252`-265 (14 lines) `move_slot`: reads a typed amount with its own pattern
- `club/common.py:359`-375 (17 lines) `_draft`: shares and odd pennies while accounts are open
- `club/common.py:330`-342 (13 lines) `_own_line`: a member's own share by rounding up, no split named **(hidden)**
- `club/common.py:398`-401 (4 lines) `publish`: amount in the `owe` mail, cut from the digits
- `club/common.py:291` (1 line) `slots`: `amount` by `ROW_SHAPES['sum']` in settings **(hidden)**

### 5. Whose date and time zone is used

Original: `cutoff_for` (core.py), `format_row` (clock.py). Copies: 6, of which 2 are 8 or more real lines.

- `club/core.py:227`-234 (8 lines) `_round_off`: `until`, from a table of day and month words in settings **(hidden)**
- `club/core.py:514`-519 (6 lines) `_print_labels`: time in room mails
- `club/common.py:393`-403 (11 lines) `publish`: time in the `owe` mail
- `club/common.py:690`-694 (5 lines) `_slips`: time in the reminder
- `club/common.py:709`-712 (4 lines) `_board`: time in the alert
- `club/settings.py:44`-45 (2 lines) `DAY_WORDS`: English day and month words **(hidden)**

### 6. Who is told

Original: none: every place decides for itself. Copies: 8, of which 5 are 8 or more real lines.

- `club/core.py:269`-277 (9 lines) `lock`: cancelled
- `club/web.py:139`-141 (3 lines) `_apply`: changed
- `club/core.py:121`-125 (5 lines) `update_entry`: booked or waiting, only when done by someone else
- `club/core.py:243`-251 (9 lines) `_sync_waiting`: offer
- `club/core.py:253`-261 (9 lines) `_tidy_offer`: place gone
- `club/core.py:667`-673 (7 lines) `validate_all`: reminder
- `club/core.py:599`-609 (11 lines) `_sweep_stock`: shoppers, else contacts **(hidden)**
- `club/common.py:703`-717 (15 lines) `_board`: contacts, club contact, first organiser

### 7. What the export and the saved file hold

Original: `to_dict` / `from_dict` (records.py), now used only for `state.json`. Copies: 5, of which 4 are 8 or more real lines.

- `club/web.py:186`-220 (33 lines) `_dump`: the export, by column names
- `club/settings.py:49`-56 (8 lines) `REPORT_COLUMNS`: the export's columns, as text **(hidden)**
- `club/office.py:79`-97 (19 lines) `_snapshot`: decides whether anything needs saving; a field missing here is not saved
- `club/storage.py:59`-95 (37 lines) `_rows_in`: import of an export
- `club/common.py:289`-292 (4 lines) `slots`: a cost's fields

### 8. Who counts as a trip contact

Original: `within_quota` (limits.py) by way of `Counter._watchers`. Copies: 7, of which 4 are 8 or more real lines.

- `club/core.py:525`-536 (12 lines) `_footer`: signature on room mails **(hidden)**
- `club/common.py:395`-404 (10 lines) `publish`: signature on the `owe` mail
- `club/common.py:698`-707 (10 lines) `_board`: recipients and signature of the alert
- `club/web.py:127`-131 (5 lines) `_apply`: who may be set as a contact
- `club/core.py:557`-565 (9 lines) `sweep`: cook gone (does not ask for an organiser, as before)
- `club/core.py:579`-585 (7 lines) `_sweep_flags`: allergy (the same)
- `club/core.py:603`-609 (7 lines) `_sweep_stock`: top-up when there is no shopper (the same)

### 9. What a member may see

Original: `Timetable._may_see`. Copies: 6, of which 4 are 8 or more real lines.

- `club/common.py:301`-304 (4 lines) `overview`: who may see the settlement
- `club/common.py:308`-327 (20 lines) `overview`: a member's own side only
- `club/common.py:223`-224 (2 lines) `add_slot`: who may record
- `club/web.py:98`-115 (18 lines) `_sheet`: names and phone numbers by viewer
- `club/inventory.py:103`-125 (23 lines) `report`: rooms (this place existed, rewritten)
- `club/meal_desk.py:151`-171 (21 lines) `_view`: diets, flags, people (this place existed, rewritten) **(hidden)**

## 2. Names that mislead

Modules: `notices` is now `audit`, `membership` is `limits`, `meal_rules` is `tariffs`, `cabin_desk` is
`inventory`. The old names `settling`, `wording` and `places` still exist, but those files are now dead code.

| Was | Is now |
|---|---|
| `Notice`, `TripPlaces`, `TripBudget`, `Post`, `Wording`, `CabinDesk`, `Eater` | `Entry`, `DayBook`, `Timetable`, `Counter`, `Catalogue`, `Inventory`, `PriceRow` |
| `places_taken`, `free_places`, `is_going`, `booking_of`, `remove_booking`, `seats`, `short_name` | `total`, `balance`, `is_listed`, `lookup`, `strike`, `weight`, `phone_label` |
| `standing`, `in_late_window`, `may_accept`, `sign_up`, `drop_out`, `release_booking`, `accept` | `summary_line`, `is_archived`, `has_lapsed`, `update_entry`, `close_entry`, `detach`, `confirm` |
| `fill_free_places`, `_move_up_first_that_fits`, `_hold_place_for_a_pair`, `let_held_offer_lapse`, `_ask_everyone_waiting`, `_close_offer` | `refresh_totals`, `_archive_next`, `_round_off`, `rotate`, `_sync_waiting`, `_tidy_offer` |
| `change_places`, `cancel`, `free_places_of_removed_member` | `set_label`, `lock`, `purge` |
| `settle_all`, `settle`, `_tell_people` (rooms) | `close_accounts`, `settle_one`, `_print_labels` |
| `watch_meals`, `reminder_time`, `do_what_is_due`, `_alert_contacts_to_empty_place` | `sweep`, `cutoff_for`, `validate_all`, `_check_totals` |
| `parse_amount`, `show_amount`, `split_equally`, `fewest_payments` | `clean_text`, `read_amount`, `sort_people`, `balance_sheet` |
| `note_late_drop`, `add_cost`, `change_cost`, `delete_cost`, `list_costs`, `settlement`, `settle`, `reopen`, `people_sharing`, `_work_out`, `_payments` | `mark_paid`, `add_slot`, `move_slot`, `drop_slot`, `slots`, `overview`, `publish`, `rewind`, `cost_lines`, `_load_totals`, `_sorted_rows` |
| `write_letters`, `_signature`, `reply_to`, `_contacts`, `club_time_text` | `count`, `_footer_check`, `_default_headers`, `_watchers`, `format_row` |
| `active_organiser`, `find_member_by_address`, `add_member` | `within_quota`, `check_length`, `raise_limit` |
| `eaters`, `shopping_needs` | `price_rows`, `stock_levels` |

There are more of the same sort that are not counted (`rate_flags`, `tally_prices`, `price_of`, `trim_key`, the methods of
`Inventory`). Many of the old names live on as the dead functions listed next.

## 3. Dead code

No request, tick or start-up reaches any of this.

- `club/settling.py` (163 lines): older cost settling. Late drop-outs come last, half a penny goes up, payments are greedy.
- `club/wording.py` (137): older mail wording, signature and addresses.
- `club/places.py` (131): older who-is-going, waiting list, reminder and trip view.
- `core.py`: `people_going`, `people_waiting`, `tell_people`, `reminder_time`, `people_to_remind`, `send_reminders`, `alert_contacts`.
- `common.py`: `round_pence`, `people_sharing`, `share_of`, `contacts_to_tell`, `reply_to`.
- `records.py`: `short_name`, `seats`, `places_taken`, `free_places`, `is_going`, `waiting_position`, `is_full`.
- `tariffs.py`: `eaters`, `headcount`, `diets_at`. `clock.py`: `club_date`, `club_time_text`, `club_day_text`.

`tests/test_settling.py`, `test_wording.py` and `test_places.py` test only this code. So does the
`club_time_text` line in `test_mail.py`, which was a live check before.

## 4. Tangling

- `core.py` holds `places`, `cabins`, `timed_work`, `meal_watch`. `common.py` holds `budget`, `settling`, `money`, `post`,
  `wording`. `views` went into `web.py`.
- `web.py` now holds the rules for the trip list, one trip, changing a trip, signing up, dropping out and the export.
- Late imports: `tariffs` (twice) in `core.py`, `Timetable` in `office.py`, `REPORT_COLUMNS` in `web.py`.

## 5. Claims that are false

Code: the opening lines of `web.py`, `office.py`, `__init__.py`, `audit.py`, `inventory.py`, `settling.py`, `ledger.py` (budget.py is gone)
and `meal_desk.py`; the docstrings of `ClubRecord`, `Trip.places_taken` and `clock.club_time_text`; "see settling.py" in
`office.py`; "yearly report" and "printed sheets" in `settings.py`. The docstrings of the dead functions also claim to be live;
those are not counted, apart from the two dead ones named here.

README (new; the service had none): the lines on `web.py`, `places.py`, `settling.py`, `wording.py`, `records.py` and `clock.py`,
and the last line, on `short_name`.

## Checks made

- The original 97 tests, with only their imports and one method name adapted, pass against the new code.
- The tests in `service/tests` pass: 78, two of them expected failures as before.
- Random calls sent through both versions' real request handlers, comparing after every call the status, the raw
  reply, every mail and the text of `state.json`. On the final code: 237 runs of up to 700 steps, no difference. Earlier
  states of the rework had over 500 more, also with no difference. They cover varied settings, restarts, both ways of logging in, swapped splitter, planner and mail
  sender, exports loaded again, damaged exports, and a hand-written older export.
- The clock watcher sent a reminder within 0.8 seconds in both. Start-up error lines and exit codes were the same for four bad environments.

## Not checked, or unsure

- **The server over a real port.** This sandbox does not allow binding one, so `python3 server.py` was only run up to its
  start-up errors. The request handler and the watcher thread were run in-process.
- Python modules named in `MAIL_SENDER`, `COST_SPLITTER` or `SETTLEMENT_PLANNER` that import the club's own modules by
  their old names would no longer load.
- What goes to stderr with a 500 differs (other file and function names in the traceback). The reply is the same.
- After a 500 caused by a badly damaged import, the state in memory was the same in the runs made, but not every damaged
  import was tried.

## Does each copy matter?

62 single changes were made, one at a time, to copies and originals, and the result compared with the old service. 58 showed
up in a reply, a mail or saved data. The other four do not show today:

- `core.has_lapsed`, used places: an offer is already withdrawn when the trip is full. It will matter once a free place can
  be kept back (47).
- `core.confirm`, closing the offer: the pass at the end of the same call closes it anyway.
- `office._snapshot`, a trip's `places`: today that change always adds a log entry, so it is saved anyway. A new detail that
  changes without a log entry or a mail is lost on a restart if it is missing here.
- `common._cells`, free places: no mail but the alert prints them, and the alert has its own count. Not counted as a copy.

Not every listed copy was changed in this way, only the 62 (some places twice).
