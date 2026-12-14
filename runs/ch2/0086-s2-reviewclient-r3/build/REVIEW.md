# Review of the build

## How the code is written

1. **Repository root (no file or function): there is no single check command.** Standard 1 requires one command that runs lint, type check and all tests. There is only `tests/test_service.py`, with no linter or type-checker configuration. Add a script or Makefile target that runs all three, with their configuration checked in.
2. **All `club/*.py` (e.g. `context.Work`, `bookings.book`, `notify.tell`, `members.view`): nothing is typed.** Standard 2 is unmet: there are no annotations, records travel as `sqlite3.Row`, request `data` and config as loose dicts, and `notify.tell_contacts` fakes a member with a dict. Add typed models for Member, Trip, Booking, Config and each request body. Replace the status, audience (`who`), mail-kind and history-action strings with enums, and type-check in strict mode.
3. **`club/config.py`, `Config.load` and `create_if_missing`: bad configuration is silently replaced or ignored.** An unreadable file, a wrong type, an out-of-range number or an unknown timezone falls back to a default, unknown keys are dropped, and `except Exception` covers the zone lookup. `site_url` and `club_contact` get no format or length check. Parse the file into a typed Config, validate every field at startup and fail with a clear message. Since the file is re-read while running, raise on an invalid reload rather than using defaults (standards 3 and 4).
4. **`club/clock.py` `Clock.now`, `club/mail.py` `render`, `club/web.py` `Handler._after_change`: failures are swallowed.** `now` returns the last good or real time on a bad `now.txt` without even logging. `render` substitutes a made-up message that dumps every value when a template cannot be read. `_after_change` catches everything, logs and carries on. Raise typed errors, and check the templates at startup. Where carrying on is deliberate (the change is already committed), catch only the expected database and file exceptions. Also guard `_last_good`, which is shared between threads without a lock.
5. **`club/bookings.py`, `book`, `rebalance` and `drop`; `club/trips.py`, `update`: functions are too long and do several jobs.** Split `book` into creating a booking and changing an existing one, with the room-for-a-guest rule as its own function. Split `rebalance` into automatic promotion and late-window offers. Split `trips.update` into parsing the changes, checking they are allowed, saving, describing them for history and notifying.
6. **`club/bookings.py`, `members.py`, `trips.py`, `web.py`: business rules are tangled with SQL and HTTP code.** Standard 11 asks for them apart. Booking, promotion and organiser rules run raw queries inline. `web.signup` holds the guest and over-limit rules, and `web.mail_failures` queries the mail table itself. Move queries into a storage layer with named methods, move those rules into the domain modules, and leave handlers to parse and reply.
7. **`tests/test_service.py`, `test_guest_refused_on_full_trip_and_over_full_keeps_everyone`: the over-full half cannot fail.** The trip already has 1 place, so `PATCH {"places": 1}` changes nothing and reducing places is never exercised. Start with 2 places and 2 people going, reduce to 1, and assert the PATCH status and that both stay. Split the test into one per behaviour (standard 14).
8. **`club/history.py` `entries`, `club/web.py` `mail_failures` and `Server`, `club/mail.py` `Mailer.deliver_due`, `club/members.py` and `club/trips.py` `listing`: growth is unbounded.** Queries have no LIMIT, given-up mail and history rows are never removed, and `ThreadingHTTPServer` starts unlimited threads (`request_queue_size` only limits the backlog). Add explicit page sizes, a batch size for due mail, a retention or cap on stored rows and a worker limit (standard 9).
9. **`club/mail.py`, `Mailer._deliver`: check-then-act on a queued mail.** It checks the row still exists, releases the lock, then sends, so `trips.cancel` or `reminders.withdraw` can delete it in between. Claim the row atomically (for example a `sending` state set in one transaction) and have withdrawal respect that state (standard 8).
10. **All modules, e.g. `bookings.book`, `members.add`, `trips.update`, `auth.log_in`, `mail.queue`: public functions do not document their contracts.** Most have no docstring, and the rest do not say what must be true on entry or how they fail. State preconditions (such as running inside a `Work` transaction) and every failure: each `Refused` status, database errors and file errors (standard 5).
11. **`club/notify.py`, `bookings.py`, `trips.py`, `members.py`, `auth.py`: the same logic is written several times.** `contact_ids` and `reply_addresses` repeat one query. The member-id range and lookup check is repeated in `members.get` and `trips._set_contacts`. Session and token deletion is in both `auth.log_out` and `members._sign_out_completely`. Booking size is computed in `size`, in `book` (`2 if guest_name else 1`) and in SQL. The `site_url.rstrip('/')` link building is in two places. Give each one a single function.
12. **`club/validate.py`, `members.add`/`update`, `trips.py`, `web.signup`, `bookings.in_late_window`, `auth.request_link`, `notify.tell`: values are unnamed.** Name the text limits (40, 100, 200, 1000, 4000), the email length 254, `2**62`, `3600` and the token byte counts as constants. Phone's limit of 40 is repeated in `add` and `update`. Keep one `SECONDS_PER_HOUR` and `SECONDS_PER_DAY` for all modules.
13. **`club/web.py`, `build_app` and `main`: environment values are not fully validated at the boundary.** `PORT` is only checked for presence and then passed to `int()` after the app has been built, so a bad value ends in a traceback. `DATA_DIR` gets no type or length check. Parse all environment variables once at startup into a typed settings object with clear errors (standard 3).
14. **`club/web.py`, `Handler._handle`, `_after_change` and `_timer`: errors cannot be traced to a request.** "Error sending mail" names no request at all, and a 500 reply carries nothing that matches the log line. Give each request an id, include it in every log record and in error replies, and log the trip or member involved (standard 15).
15. **`club/bookings.py` `someone_waiting_fits` and `club/context.py` `App.__init__`: unused code.** No caller passes `besides`, and `App.organiser_email` is stored but never read. Remove both, along with the argument in `build_app` (standard 12).

## What it does in cases nobody asked about

**1.** The mail service is down for more than two days (say over a long weekend) after an organiser cancels a trip that is weeks away, or after someone is moved up from the waiting list.

It does this today: Everything except reminders is given up after 48 hours, or at the trip's start if that is sooner. It then sits in /mail/failures marked gave_up. Nothing resends it when mail comes back, and nobody is alerted. People may turn up to a cancelled walk, or not know they have a place.

**Client:** Don't mind.

**2.** Mail is failing. Ann is moved up into a place (or offered a free one), then drops out, or the trip's date changes again, before mail recovers.

It does this today: Only unsent reminders are withdrawn on drop-out. The old 'you have a place', 'a place is free', 'signed up for you' and 'trip changed' emails stay queued and are delivered later, even though they are no longer true.

**Client:** Don't mind.

**3.** Bob's email address was mistyped, so his mail keeps failing. An organiser corrects it.

It does this today: Mail already queued keeps the old address and goes on retrying there until it gives up. Bob never receives the waiting-list, cancellation or reminder email, and a reminder already marked as queued is not made again for the new address.

**Client:** Don't mind.

**4.** An organiser changes the meeting point, which is written in the trip's description, the evening before the walk.

It does this today: Only title and start-time changes are emailed. A description change tells nobody, and the log records only '(text) -> (text)'.

**Client:** Don't mind.

**5.** Someone drops out the night before a full trip and there is no waiting list.

It does this today: The place is freed and recorded in the log, but no one is emailed. The organisers only find out if they look, so the seat is likely to stay empty.

**Client:** No. If a place is still empty a set number of hours before the start, the trip's contacts should be emailed so they can fill it. That's `empty_place_alert_hours` in the config, 6 unless changed.

**6.** After a committee meeting someone edits config.json to change a number and leaves a stray comma, or misspells a setting's name.

It does this today: With a stray comma, every setting silently reverts to its default, including time zone, club contact, late window, reminder timing and the website address in login links. A misspelled name is ignored without any message. Only a broken file or bad value is noted in the server log.

**Client:** No. A broken `config.json` should stop the server from starting, with one plain line saying what's wrong and a non-zero exit. It must never fall back to defaults silently.

**7.** The first organiser, whose address was used to set up the service, leaves the club and is removed. Later a trip has no contacts left.

It does this today: On first start their personal address was written into config.json as club_contact. Removing them does not change it, so members' replies and organisers' 'place free' notices for such trips still go to someone who has left.

**Client:** Don't mind.

**8.** The screens send a trip time as the organiser typed it, '2027-06-12T09:00', with no Z or offset.

It does this today: It is taken as UTC, so in summer every email and reminder says the walk starts at 10:00.

**Client:** No. Every time is in the club's own time zone, the `timezone` in the config. A time typed as 09:00 means 09:00 club time, and the emails must say 09:00.

**9.** An organiser presses 'create trip' twice, or the screen retries after a slow connection.

It does this today: Two identical trips are created. Members may split between them, and the duplicate can only be cancelled, so it stays in the list marked cancelled and emails anyone who had joined it.

**Client:** Don't mind.

**10.** The first organiser's email was mistyped in the start-up setting. They restart the server with the right address.

It does this today: An organiser already exists (the mistyped one), so the corrected address is ignored. Nobody can log in to fix it without editing the database.

**Client:** Don't mind.

**11.** A member loses their phone and rings an organiser to ask to be logged out.

It does this today: Only the member can use 'log out everywhere', from a session they still have or by logging in again. An organiser has no sign-out action. Their options are removing the member, which gives away their places, or changing the email address.

**Client:** Don't mind.

**12.** The committee sets the reminder to the same day (reminder_days 0) at 09:00, and a walk starts at 08:00.

It does this today: The reminder time falls after the start, so no reminder is ever sent for that trip, and nothing says so.

**Client:** Don't mind.

**13.** The secretary, rewording an email, saves a template as an empty file or mistypes a placeholder such as $titel.

It does this today: Members receive a blank email, or one with '$titel' in it. No error is raised and nothing is logged.

**Client:** Don't mind.

**14.** An organiser signs up a phoning member with the 'over the limit' option ticked when the trip still has room, and it is later queried.

It does this today: The log says 'organiser allowed over the limit' even though the limit was not exceeded.

**Client:** Don't mind.

