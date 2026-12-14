# Review of the build

## How the code is written

1. **club/web.py `App.handle` and the `tick` closure in `App.start_background`; club/mail.py `Mailer.run`: failures are caught, printed and passed over (standards 4 and 15).** Catch only the failures you expect (database, file, send) and let programming errors surface. Count or record repeated background failures where an operator or `/health` can see them. Include the method, path or job name and a request or mail id in every log line. A bare `traceback.print_exc()` cannot be traced to its request.
2. **club/config.py `Config.load`, club/senders.py `load` and club/clock.py `Clock.now`: errors are replaced by a substitute (standard 4).** A bad config keeps the old values, a bad `MAIL_SENDER` becomes a `BrokenSender`, and an unreadable clock returns the last good time. Make a bad `MAIL_SENDER` stop startup, which also removes `BrokenSender` and the `isinstance` check in `main`. In the other two, raise a typed error. If a fallback is really intended, name it explicitly, catch only the specific exceptions and expose the degraded state.
3. **club/web.py `main` and `App.__init__`; club/config.py `Config._read`: startup input is only partly validated (standard 3).** `PORT` goes straight to `int()`. `ORGANISER_EMAIL` is checked only when the database is empty, yet is always used as the fallback contact. `DATA_DIR` and `MAIL_SENDER` have no format or length check. `club_contact` and `site_url` are only checked to be strings, and unknown config keys are silently accepted. Parse all of these once into a validated settings object that fails with a clear message.
4. **club/web.py `read_log` and `make_handler`; club/members.py `login` and `logout`; club/trips.py `signup`, `dropout`, `listing` and `_clean_contacts`: request input is not checked consistently (standard 3).** `trip_id` and `member_id` query values and the login token have no type, format or length check. The contacts list has no length limit. `over_limit`, `guest_only` and `everywhere` use `is True`, so a wrong type silently means false. Add one set of boundary parsers that returns a typed request per route and refuses anything malformed.
5. **All of club/, notably `web.Context`, `mail.queue`, `config.Config._read` and `trips.view`: there are no type annotations and records are loose maps (standard 2).** `db`, `now` and `user` are `object`, config is a `dict`, and members, trips, bookings and mails travel as `sqlite3.Row` or ad hoc dicts. Add typed dataclasses (`Settings`, `Member`, `Trip`, `Booking`, `Mail`, `Message`), a `Sender` protocol and annotations on every function.
6. **club/trips.py, club/mail.py, club/web.py and club/store.py `SCHEMA`: fixed sets of values are bare strings (standard 2).** This covers booking status (`'going'`, `'waiting'`), mail state, mail kind, log action and the `ANYONE`/`MEMBER`/`ORGANISER` roles. Make each an enum. `trips.mail_still_wanted`, `forget_unsent_reminders` and the template lookup in `mail.render` should use the same mail-kind enum, so a typo cannot silently skip a rule.
7. **Repository root: there is no single check command and no lint or type-check configuration (standard 1).** Add one command, such as a `check` script or Make target, that runs lint, a strict type check and all of `tests/`, with the tool versions declared.
8. **club/mail.py `Mailer._deliver` and `queue`: the raw login link, token included, is stored in `mails.context`, although `tokens` keeps only a hash (standard 6).** It is cleared on `sent` and `dropped` but not when the state becomes `failed`. Clear it on every terminal state, and avoid persisting the plain token where possible. Also sanitise the sender's exception text before it is printed and stored in `last_error`.
9. **club/trips.py, club/members.py and club/web.py: business rules, SQL, HTTP status codes and email composition are mixed in the same functions (standard 11).** Examples are `trips.update`, `trips.settle`, `members.add` and `web.read_log`. Move queries into a storage layer and keep the booking, waiting-list and reminder rules as functions over typed models. Handlers should only translate requests and replies, and domain errors should not carry HTTP statuses.
10. **club/trips.py `update`, `view` and `mail_still_wanted`; club/mail.py `Mailer._deliver`; club/web.py `App.handle`: these functions are long and do several jobs.** Split `update` into parsing changes, replacing contacts, saving and notifying. Split `view` into summary, organiser detail and member detail. Split `_deliver` into loading, sending and recording success or failure. Split `handle` into routing, authentication and post-commit work.
11. **Duplicated logic in club/members.py and club/trips.py.** The active-member lookup is written in `members.get_active`, `trips.tell` and `trips._subject_of`. Text cleaning is repeated in `members.clean_text`, `trips._clean` and `trips._guest_name`. `members.update` and `trips.update` each build a dynamic `UPDATE` by joining column names. The `over_limit` kwargs expression appears twice, and the 'mark mail dropped' SQL is in both `mail._deliver` and `forget_unsent_reminders`. Extract one helper for each, and prefer fixed parameterised statements over assembled SQL (standard 7).
12. **Unnamed values in club/members.py, club/trips.py, club/web.py, club/clock.py and club/mail.py.** Examples are the text limits 200, 320 and 100, the places limit 10000, the one-hour rate window in `request_link`, the 20 retries and 0.01 s sleep in `Clock.now`, the 0.5 s polls in `Mailer.run` and `tick`, `timeout = 30`, and `limit == 1` in `_change_booking`. Give each a named constant, shared where the same rule applies.
13. **club/web.py `App.start_background` and `read_log`; club/store.py `Store`; club/mail.py `Mailer.flush` and `failures`: growth and cleanup are not managed (standards 9 and 10).** Log, mail-failure, member and trip listings and the due-mail query have no limit. The `mails`, `log`, expired `tokens` and `sessions` rows are never bounded or pruned, and request threads are unlimited. The SQLite connection and server are never closed, and the background threads have no stop signal. Add explicit limits and a shutdown path that closes these.
14. **Public functions across club/, for example `trips.signup`, `trips.settle`, `mail.queue`, `members.remove` and `Store.transaction`: preconditions and failure modes are mostly undocumented (standard 5).** State what must already hold, such as being inside a transaction, and which `Refused`, database, file and network errors each can raise.
15. **Vague names in club/trips.py, club/members.py and club/web.py.** `_done`, `_clean`, `_subject_of`, `tell`, `settle`, `get`, `add`, `listing`, `update` and `size` do not say what they act on. Use names such as `record_and_notify_booking_change`, `parse_trip_field`, `member_being_acted_for`, `fill_free_places`, `add_member` and `booking_places`. `_clean` should also become three separate parsers rather than switching on a key string.

## What it does in cases nobody asked about

**1.** In the last 24 hours a place is free and Bob, on the waiting list, has been emailed about it. Cat, who was never on the list, signs up.

It does this today: Cat is told they are waiting, because the place is held for the list. Cat can then immediately call accept and take it, ahead of Bob and everyone else who was waiting. Cat also gets no email saying a place is free.

It should do this: Decide who may accept. I would let only people who were already waiting when the place was offered accept it for a set period, or at least until they have had a fair chance to see the email. A newcomer should not be able to get round the hold with a second call.

**2.** In the last 24 hours a place frees up and the waiting list has been emailed. A member who already has a place then adds a partner as their guest.

It does this today: The guest is added because a place is free. The place just offered to the waiting list is gone, and the people who were emailed are refused when they try to accept.

It should do this: While someone who fits is waiting, refuse the late guest with a plain message and leave the member's booking as it was, as already happens for new sign-ups.

**3.** In the last 24 hours one place is free. A member and their guest are waiting for two, and then drop the guest so that they fit.

It does this today: The guest is removed, but no offer email goes to the member or the organisers, because the number of free places did not change. Unless the member happens to try accept, the seat can stay empty.

It should do this: When a change to a waiting booking makes it fit a free place in the late window, tell that member the place is there and tell the organisers.

**4.** In the last 24 hours one place frees up, and some of those waiting have a guest and need two.

It does this today: Everyone waiting is emailed that a place is free, including the pairs. When a pair tries to accept, they are refused because there is no room.

It should do this: Email only the people whose booking fits, or tell pairs plainly that there is one place and they can take it only by removing their guest.

**5.** The night before a walk someone drops out and nobody is on the waiting list.

It does this today: No organiser is emailed. The leader finds out only by looking at the trip or the log. Organisers hear about a late freed place only when somebody is waiting.

It should do this: Email the trip's contacts about any drop-out in the late window, so they are not left waiting at the meeting point and can offer the seat by phone.

**6.** The first organiser leaves the club and is removed. club_contact was never filled in, and later a trip has no contacts left.

It does this today: The club contact still falls back to ORGANISER_EMAIL. Replies from members, and late-place notices listing who is waiting, go to the person who has left.

It should do this: Fall back only to an address belonging to a current organiser, or require club_contact to be set before the first organiser can be removed or demoted.

**7.** A member's address was typed wrongly, so their 'you have a place' or cancellation email keeps failing. An organiser corrects the address.

It does this today: Queued and failing mail keeps the old address. It is retried there until it is given up, and the member never gets it.

It should do this: When an address is changed, send that member's unsent trip mail to the new address.

**8.** The mail service is down or misconfigured for more than three days and a trip is cancelled in that time.

It does this today: After three days the cancellation emails are marked failed and never tried again, even once mail is working and the trip has not yet happened. Organisers can see the list but have no way to resend.

It should do this: Keep retrying trip news until the trip has started, or give organisers a way to resend failed mail.

**9.** Someone moved up from the waiting list never received the email because mail was failing, and the organiser checks the failures list on the morning of the walk or afterwards.

It does this today: Once the trip has started or been cancelled, the next retry marks the reminder, promotion or late-place email as dropped. It then disappears from the failures list.

It should do this: Stop sending it, but keep it listed as never delivered so organisers can see who did not hear.

**10.** The secretary rewords an email and mistypes a placeholder, for example $whn instead of $when.

It does this today: The email is sent to members with the literal '$whn' where the date and time should be. Nothing reports an error.

It should do this: Treat an unknown placeholder as a broken template: hold the mail and show it in the failures list, or fall back to the original wording.

**11.** After a committee meeting someone edits config.json and misspells a setting name, or makes a typing error in the file.

It does this today: A misspelt name is silently ignored and the old rule carries on. A broken file is reported only in the server's console while old settings stay in force, and the server then refuses to start at its next restart.

It should do this: Reject unknown setting names and show organisers that the latest config edit has not taken effect.

**12.** A walk is called off because of a flooded path and the organiser wants members to know why.

It does this today: Cancelling takes no reason. Any reason sent is ignored, so the email and the log do not say why and members are likely to phone.

It should do this: Accept an optional reason, put it in the cancellation email and record it in the log.

**13.** A trip is moved to another date after the reminder has gone, a reminder for the new date goes out, and then the trip is moved back to the original date.

It does this today: No new reminder is sent, because one was already recorded for the original time. The last reminder members hold shows the wrong date.

It should do this: Send a fresh reminder whenever the date changes after a reminder has gone, including a change back.

**14.** ORGANISER_EMAIL is mistyped the very first time the server is started, then corrected and the server restarted.

It does this today: The organiser account is created only when the database is empty, so the corrected address is not a member. Nobody can log in as an organiser to fix it.

It should do this: If no organiser has ever logged in, apply the corrected ORGANISER_EMAIL at start-up, or provide a documented recovery step.

