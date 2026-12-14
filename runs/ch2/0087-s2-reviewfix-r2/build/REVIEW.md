# Review of the build

## How the code is written

1. **Failures are swallowed or replaced by substitutes (Std 4)**: `club/config.py` `Config.load`, `club/clock.py` `Clock.now`, `club/templates.py` `render`, `club/api.py` `handle`, `club/app.py` `_reminder_loop`/`_mail_loop`. A bad config falls back to old values. A bad `now.txt` falls back to the last value or real time. A missing template sends a dump of the raw values, `safe_substitute` leaves unknown `$placeholders` in the mail, and catch-all handlers log and carry on. Catch only specific expected errors and surface or refuse the rest. Where carrying on is deliberate (mail must not block a sign-up), narrow it and record the failure where organisers can see it.
2. **Untyped data and string-valued sets (Std 2)**: all modules, especially `club/context.py` `Context`, `club/api.py` `Request` and `club/config.py` `Config.load`. There are no type hints. Members, trips and bookings travel as `sqlite3.Row`, request bodies and config as loose dicts, and `_alert_contacts` fakes a member as a dict with `id: None`. Booking status, mail kind, log action and caller role are bare strings. Add dataclasses for the records, config and each request body, use enums for the fixed sets, and type-check them.
3. **`club/bookings.py` `sign_up` is far too long and does several jobs**: it parses input, checks permission, applies the guest limit, inserts or upgrades a booking, chooses a mail kind, logs, mails, offers and settles. Split it into request parsing, `create_booking`, `change_booking` and `notify_booking`. Replace the interacting `adding_guest`, `upgrade`, `going`, `action` and `kind` variables with one explicit result from each branch.
4. **No single check command (Std 1)**: the repository shows only `python3 -m unittest discover tests`, noted in the `tests/test_api.py` docstring. There is no lint or type check and no configuration for either. Add one script or make target that runs lint, strict type check and all tests, and document it.
5. **Removing a booking is implemented twice and the copies differ**: `club/members.py` `remove` repeats the delete, log and settle steps of `club/bookings.py` `drop_out` with its own SQL. It does not call `withdraw_mail`, so its `reminders` rows are left behind, and its log entry omits guests. Extract one `remove_booking` function in `bookings.py` and call it from both.
6. **Other duplicated rules and queries**: the guest line is built in both `bookings._guest_line` and `reminders.queue_due`. The active organiser contacts query appears in both `Context.reply_to` and `bookings._alert_contacts`. The cancelled/started refusals in `trips.update` and `trips.cancel` repeat `bookings._check_open`. Member lookup is split between `bookings._member` and `members.get`, and promotion to going is written in both `settle` and `accept`. Give each a single function, and decode `guests` once in a typed booking instead of calling `json.loads` throughout.
7. **Incomplete boundary validation (Std 3)**: `club/api.py` `main` only checks that the environment variables are present. `PORT` range, `ORGANISER_EMAIL` format (checked only when first seeding), `DATA_DIR` and `MAIL_SENDER` need type, format and length checks at startup. `Config._read` accepts any string for `club_contact` and `site_url` and silently ignores unknown or misspelt keys. The login token and bearer session have no length check, and unknown body fields are ignored. Validate all of these and reject what is not recognised.
8. **Raw login tokens are kept in the database (Std 6)**: `club/context.py` `Context.mail` stores the full body of login mail, including the live link, and sent rows are never removed. This contradicts the `club/auth.py` `_hash` docstring saying a copy of the database cannot log anyone in. Delete or redact login bodies once sent or expired. Also sanitise the raw exception text that `Postman._deliver` logs, stores and exposes through `failures`.
9. **Unbounded growth and work (Std 9)**: `club/db.py`, `club/api.py` `Server`, `club/history.py` `entries`. Expired `sessions` and `login_tokens`, sent `mail`, `log` and `reminders` are never pruned. `login_requests` accepts any number of distinct addresses. `ThreadingHTTPServer` starts unlimited threads. `/log`, `/members`, `/trips` and `/mail/failures` return everything, and the `contacts` list has no length limit. Set explicit limits, retention and pagination.
10. **More overlong, mixed-purpose functions**: `club/trips.py` `update` (validate, diff, write, withdraw mail, compose the change summary, notify, settle), `club/members.py` `update` (permissions, parsing, writing, several side effects) and `club/api.py` `handle` (routing, body parsing, auth, transaction, mail delivery). Split each into named steps. In `handle`, make routes a named type instead of indexing `r[0]`, `r[1]` and unpacking a five-part tuple.
11. **Business rules are tangled with SQL and HTTP (Std 11)**: `club/bookings.py`, `trips.py`, `members.py`, `auth.py` and `reminders.py` mix rules with raw queries through `ctx.one/all/run`, and `errors.Refused` carries HTTP status codes into the domain. Move queries into a storage layer and raise domain errors that `api.py` maps to statuses. Rename vague or overloaded terms: `size` to `party_size`, `late` to `in_late_window`, `_subject_of` to `booking_member`, and the mail kind `removed` (which clashes with removing a member) to `dropped_by_organiser`.
12. **Public functions do not document their contracts (Std 5)**: for example `bookings.accept`, `trips.create`/`update`/`cancel`, `members.add`/`remove`, `auth.log_in` and `Postman.deliver_due`. Many have no docstring, and none list preconditions and every way they can fail, including `Refused` cases and database and file errors. Add these.
13. **Unnamed values**: `club/trips.py`, `members.py`, `bookings.py`, `fields.py`, `mail.py`, `auth.py`, `api.py` and `app.py` repeat or bury limits such as 100, 200, 4000, 1000, 50, 254, 10000, `2**62`, 500, `token_urlsafe(32)`, the 30 s timeout and the 5 s join. Give them named constants such as `MAX_TITLE_LENGTH`, `MAX_PLACES` and `MAX_ID`, defined once.
14. **Errors cannot be traced to a request (Std 15)**: `club/api.py` `Handler._serve` and `log_message`. There is no request id, refusals and normal requests are not logged, and the 500 reply gives nothing to quote. `_deliver` and timer errors carry little context. Assign a request id, include it in logs and error replies, and log the member id, trip id and mail kind where relevant.
15. **Tests can pass when the behaviour is broken (Std 14)**: `tests/test_api.py` `test_reminder_at_nine_club_time_exactly_once` uses fixed `time.sleep(0.6)` before asserting that nothing, or nothing extra, was sent, so a slow or dead timer thread can still pass those checks. Drive a reminder tick directly, or wait for an observable tick, before asserting absence.

## What it does in cases nobody asked about

**1.** The mail service is down when Sam is moved up from the waiting list. Before it recovers, Sam drops out or the trip is cancelled.

It does this today: Only unsent reminders and offers are withdrawn. The older 'you have a place' email stays queued and is retried, so it can arrive after the drop-out or cancellation email. It has no expiry, so it can even arrive after the trip date.

It should do this: When a booking or trip changes, withdraw unsent emails that are no longer true (promoted, going, waiting, trip changed), and stop sending them once the trip has started.

**2.** In the last 24 hours a place comes free and the waiting list is emailed. Before anyone accepts, a member who already has a place adds a guest.

It does this today: The guest is accepted immediately because only the free-place count is checked. The waiting members who were just offered the place are told there is no room.

It should do this: While someone waiting could use the free place, refuse to give it to a late-added guest. A newcomer is already held back in the same way.

**3.** One late place comes free and the first person waiting is booked with a guest, so they need two.

It does this today: Everyone waiting is sent an offer, including parties too big to fit. If they try to accept, they are told there is no longer room.

It should do this: Send the offer only to people whose whole party fits. The others keep their position.

**4.** On a full trip, a member wants to swap their guest (their partner can't come but a friend can) or fix a misspelled guest name.

It does this today: A new name is refused as a second guest. The only way is to remove the guest first, which immediately gives the place to the waiting list (or offers it out if late), so the replacement is then refused.

It should do this: Let the member or an organiser rename or replace the guest in one step without giving up the place.

**5.** An organiser changes the meeting point in a trip's details the evening before.

It does this today: The change is saved and logged but nobody is emailed. Only changes to the title or start time are sent. A reminder that has already gone still shows the old meeting point.

It should do this: Email people signed up and waiting when the details change.

**6.** A member's address was typed wrongly, or the mail service is down for more than three days. An organiser later fixes the problem.

It does this today: Mail that has been given up on is never sent again, even after the address is corrected, and a lost reminder is not re-queued. It stays on the failures list for good, and nobody is alerted to look at that list.

It should do this: Re-send still-relevant mail when an address is corrected, offer a manual retry and dismiss, and tell organisers when something is given up on.

**7.** An organiser removes the wrong member by mistake, then adds them again.

It does this today: All their upcoming places and waiting-list positions are already gone and passed to others, and they get no email. Adding them again restores the login but no bookings, and the log entry for the removal doesn't record their guests.

It should do this: Ask for confirmation by showing which trips will be affected, and record enough (including guests and queue position) for an organiser to put them back.

**8.** The only organiser's address is mistyped, either in ORGANISER_EMAIL at first start or when they edit their own email later.

It does this today: They can't get a login link; editing the address also logs them out at once. Restarting with a corrected ORGANISER_EMAIL does nothing because members already exist, so the club is locked out until someone edits the database.

It should do this: At start-up, make sure the ORGANISER_EMAIL address can be used to recover organiser access, or require a new address to be confirmed before it replaces an organiser's old one.

**9.** The first organiser has since left and been removed, no club_contact has been set, and a trip has no contacts left.

It does this today: Replies, and the late-place alerts listing who is waiting, still go to the removed person's address from ORGANISER_EMAIL.

It should do this: Fall back to the current active organisers, never to a removed member's address.

**10.** A member who asked to be left off the going list is removed (say for a lapsed membership) and later added back.

It does this today: Adding them again silently switches 'hidden' off, so other members with places can see their name.

It should do this: Keep their previous privacy choice when the record is switched back on.

**11.** A member gets the reminder, drops out, then gets a place again. Or a trip is moved to another day and then moved back after people were reminded.

It does this today: The service remembers a reminder for that member and start time, so no new one is sent, even though they rejoined or were last reminded of a different date.

It should do this: Send a fresh reminder when someone rejoins or when the date they were reminded of is no longer the latest.

**12.** A member waiting with a guest removes the guest, and that lets them straight onto the trip.

It does this today: They get one email saying they keep their position on the waiting list, and another saying they have been given a place.

It should do this: Send only the email that says they now have a place.

**13.** The committee edits config.json after a meeting and leaves a typo in it.

It does this today: The running service carries on with the old settings and only writes a server log line, so people think the new rules apply. At the next restart the service refuses to start.

It should do this: Email the organisers or show a warning that the file is being ignored, and keep a copy of the last good settings to start from.

**14.** The committee sets reminder_days to 0 (remind on the morning), and a walk starts before the reminder hour.

It does this today: The reminder time falls after the start, so nobody on that trip ever gets a reminder.

It should do this: In that case send it at an earlier time, such as the previous day, or reject the setting.

