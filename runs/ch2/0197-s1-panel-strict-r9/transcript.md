# Questions put to the client, and the client's answers

**Q1.** When someone drops out of a full trip, should the first person on the waiting list be promoted automatically and emailed, or should an organiser decide? Should promotions stop once the trip has started?

**A.** Automatically. The first person waiting gets the place and is emailed, which is fair and is no work for the organiser. Once the trip has started nobody gets on it.

**Q2.** If an organiser lowers a trip's places below the number already going, what should happen: refuse the change, keep everyone, or move the most recent sign-ups to the waiting list (and notify them)?

**A.** Keep everyone. Nobody is removed. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q3.** If an organiser raises a trip's places, should waiting people be promoted automatically in order and emailed?

**A.** Yes. They move up by the normal rules, in order, and each one is emailed.

**Q4.** When a trip is cancelled, should everyone going or waiting be emailed, should reminders stop, and should the trip stay visible in GET /trips marked as cancelled?

**A.** Everyone going or waiting is emailed, and the trip stays in the list with `cancelled: true`. A trip that vanishes makes people phone. On reminders, I haven't thought about that. Your call.

**Q5.** Should members be refused when signing up for, or dropping out of, a trip that has already started or been cancelled?

**A.** Yes, once it has started. Nobody signs up for a trip that has started. Dropping out after the start is refused too, with a plain message saying the trip has started, and they still show as going. For a cancelled trip, I haven't thought about that. Your call.

**Q6.** If a member signs up for a trip they are already going to or waiting for, should that be an error or just return their current status?

**A.** Not an error. Return 200 with their current state, the same as the first time, including whether they're waiting and their position. They click twice, and an error makes them phone.

**Q7.** How long should a login link stay valid, and should it be single-use? Should the lifetime be configurable?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing. Whether that's configurable, I haven't thought about that. Your call.

**Q8.** How long should a session last before the member must request a new login link?

**A.** Ninety days.

**Q9.** Should POST /login/request give the same 200 reply whether or not the email belongs to a member (sending nothing to unknown addresses), so outsiders can't discover who is in the club?

**A.** Yes. Give the same reply either way and send nothing to strangers. Otherwise anyone can find out who's in the club.

**Q10.** When an organiser deletes a member, should their trip places be released (promoting and emailing waiting people), should their sessions and login links stop working immediately, and should they be unable to log in afterwards?

**A.** They're switched off rather than deleted, so they can't log in any more. Their places on future trips are freed and passed on to whoever is waiting by the normal rules.

**Q11.** When a member is deleted, should their personal data be erased or anonymised (including outbox mail), or just deactivated, and should past trip history be kept?

**A.** Just switch them off. Past trips still show them, because the club wants its trip history. On erasing or anonymising their data, I haven't thought about that. Your call.

**Q12.** Can an organiser create other organisers (POST /members with organiser true) or demote them? Can an organiser delete another organiser or themselves, and must the club always keep at least one organiser (including the one from ORGANISER_EMAIL)?

**A.** I haven't thought about that. Your call.

**Q13.** How long before a trip should the reminder go out (e.g. 24 hours), should it go only to people going and not those waiting, and should the lead time be a configurable setting?

**A.** One reminder, two days before, at 09:00 club time, and only to people with a place. It should say how to drop out. Two days leaves time to fill a freed place before the last day. Yes, make it a setting in config.json: `reminder_days` and `reminder_hour`.

**Q14.** If someone signs up (or is promoted from the waiting list) after the reminder time has already passed, should they still get a reminder, or just the confirmation email?

**A.** Send them the reminder straight away, once.

**Q15.** Which events should trigger an email to a member: signup confirmation, moving to the waiting list, promotion from the waiting list, losing a place, trip cancelled, trip time changed, removal from a trip by an organiser, dropping out? Any to leave out?

**A.** The one that matters most is this: whoever is moved up from the waiting list gets an email. Ask me about specifics.

**Q16.** If an organiser changes a trip's start time, should going and waiting members be emailed, and should the reminder be rescheduled (including when it moves after a reminder was already sent)?

**A.** I haven't thought about that. Your call.

**Q17.** If the server restarts or the clock jumps past several reminder times, should reminders already sent never be re-sent, and should reminders missed while down be sent on startup or skipped?

**A.** Each reminder goes out exactly once, never twice. A reminder missed while the server was down still goes out once.

**Q18.** Should members see who else is going on a trip (names only), or only counts, with names and phones visible to organisers only? Should members ever see other members' emails?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.", in a `going` list of `{"name": ...}`. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, and members never see other members' emails. Phone numbers must not get around.

**Q19.** Should a member's own status on a trip (going, waiting with position, not signed up) be included in GET /trips and GET /trips/{id}, and do you want a 'my trips' list?

**A.** Yes. When a member reads a trip they see their own state in `me`, with `status` going, waiting, offered or none, plus `position` when they're waiting. They aren't shown how long the waiting list is or who's on it. On a 'my trips' list, I haven't thought about that. Your call.

**Q20.** Should GET /trips list past and cancelled trips, or only upcoming active ones for members?

**A.** Soonest first, with past trips left out unless asked for. Cancelled trips stay in the list, marked cancelled.

**Q21.** Should an organiser be able to sign a member up for a trip or remove them on the member's behalf (e.g. someone without email who phones in), or only members manage their own place?

**A.** Yes. An organiser can sign a member up or drop them out by passing `member_id`, and the member is emailed. Some members phone. A member can't do that for someone else.

**Q22.** Should an organiser be allowed to set places to 0, create a trip with a start time in the past, or set a very large number of places? Should places be required to be a whole number of 1 or more, with a maximum?

**A.** I haven't thought about that. Your call.

**Q23.** Can a member sign up for two trips that overlap in time, or should that be refused?

**A.** I haven't thought about that. Your call.

**Q24.** Should login requests be rate-limited per email address and per client to prevent mail flooding (e.g. about 5 per email per hour)?

**A.** At most 3 login links per email address per hour. Requests for addresses that aren't members count too. That stops someone filling a member's inbox. Per client, I haven't thought about that. Your call.

**Q25.** Are email addresses case-insensitive and required to be unique across members?

**A.** Yes. Compare addresses ignoring case and spaces. Every member has their own address, so a second member with the same one is refused.

**Q26.** Should organisers be told when a trip fills up or when someone drops out of a full trip?

**A.** I haven't thought about that. Your call.

**Q27.** If someone drops out very close to the trip (say within a day), should anything different happen, such as warning organisers or refusing?

**A.** Yes. In the last 24 hours a freed place isn't given out automatically. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before may never see the mail, and the seat goes empty. Dropping out isn't refused.

**Q28.** Is it acceptable to cap scale at roughly 200 members and a few dozen trips, storing data as JSON files under DATA_DIR behind a replaceable storage layer, or is a real database or hand-editing of data likely?

**A.** That's up to you.

**Q29.** Should data files under DATA_DIR be restricted to the server's own user (mode 0600/0700), and should login tokens and sessions be stored hashed?

**A.** That's up to you.

**Q30.** Should emails to members reveal only that member's own trip details and never other members' information?

**A.** I haven't thought about that. Your call.

**Q31.** Do you want an audit log of organiser actions (member added or removed, trip changed or cancelled), e.g. an append-only file under DATA_DIR?

**A.** Yes. Record anything an organiser does for someone else or to a trip, with who did it and when, and let organisers read it with `GET /log`. When a member says "I never dropped out", someone has to be able to check. Where it's stored is up to you.

**Q32.** Which trip rules are most likely to change later (waiting-list promotion order, sign-up deadlines, per-member limits, guests/plus-ones, cancellation cut-off), so they can be isolated behind one policy point?

**A.** The numbers. Keep the club's values in `DATA_DIR/config.json`, not in code, because they'll be argued about at the next committee meeting. Ask me about specifics.

**Q33.** Which notification events and channels do you expect to add later (e.g. SMS, other reminder lead times, per-member preferences), or is email-only fine for now?

**A.** Email only is fine for now. How mail is sent must be swappable by a setting, though: `MAIL_SENDER` names a Python module with `send(message)`. The club will move to a mail service later.

**Q34.** Will there be more roles than member and organiser later (e.g. trip leaders managing only their own trips), so permissions should be a separate check?

**A.** Any organiser can do anything on any trip. Beyond that, I haven't thought about that. Your call.

**Q35.** Which member fields might be added later (e.g. emergency contact, membership expiry), so the member record can stay extensible?

**A.** I haven't thought about that. Your call.

**Q36.** Should the email wording be editable by you (templates in a file under DATA_DIR), or is fixed text in the code fine?

**A.** Editable, yes, but in a `templates/` folder beside `server.py`, not under DATA_DIR, with one file per kind of mail. The secretary will want to reword them without touching code.

**Q37.** Will the front-end team need API versioning, pagination or filters on GET /trips, or can the API stay unversioned and unpaginated for now?

**A.** That's up to you.

**Q38.** In the last 24 hours before a trip, when a place is freed and everyone waiting is emailed with an offer: is it first-come across everyone waiting (several people can hold the offer at once)? How long does the offer stay open (until the trip starts, or a shorter limit, and should that limit be configurable)? What happens to the other offers and the 'offered' status once someone accepts or the trip starts? If nobody accepts, does the place simply stay empty or should organisers be told?

**A.** Yes, it's first come across everyone waiting. All of them are emailed, and the first to accept with `POST /trips/{id}/accept` gets the place. If nobody accepts, the offer stays open until the trip starts. If the place is still empty a set number of hours before the start, the organisers are emailed; call that setting `empty_place_alert_hours`, 6 unless changed. Once someone takes it, everyone else who was offered is emailed that it has gone. Anyone who tries to accept after that is told plainly the place has gone, but the winner accepting twice is fine. What happens to the offered status when the trip starts, I haven't thought about that. Your call.

**Q39.** How exactly does the last-24-hours rule apply? Are people already waiting moved to 'offered' when the window opens or only when a place is freed? Does it also apply when an organiser raises the places, or when a trip is created inside the window or its start is moved into it? Should a member see a plain message or deadline on their trip (me.status = offered) so they know they can accept?

**A.** People are offered a place only when one is freed, not when the window opens. The window starts exactly 24 hours before the start, and the hours come from `late_window_hours` in the config. A member who has been offered a place sees `me.status` as `offered`. On raised places, trips created inside the window, starts moved into it, or showing a deadline, I haven't thought about that. Your call.

**Q40.** What time zone is 'club time' for the 09:00 reminder and the 24-hour cut-off (e.g. Europe/London, following daylight saving), and should it be a setting?

**A.** The club's own time zone, set once as `timezone` in `config.json`, an IANA name, `Europe/London` if absent. Everyone is in one place, so "9:00" has to mean 9:00 on their clocks.

**Q41.** Capacity and validation: may an organiser sign a member up for a full trip over capacity, or must they go on the waiting list? If an organiser lowers places below the number going, should later drop-outs leave the place empty (no promotion) until the trip is under the limit? Is it acceptable to refuse places below 1 or above 500, non-whole numbers, and start times in the past?

**A.** On an organiser signing someone up over capacity, I haven't thought about that. Your call. If places are cut below the number going, a drop-out moves nobody up until the trip is below the new limit. Nobody is thrown off. On the limits for places and past start times, I haven't thought about that. Your call.

**Q42.** Waiting list rules: may a waiting member drop out, with those behind moving up silently without emails? If a member drops out and signs up again, do they go to the back of the list (or get a free place)? Should overlapping trips be allowed (we don't know trip lengths), and do you want a per-member limit on trips or other rules like order of waiting kept configurable?

**A.** On a waiting member dropping out and whether the others are emailed, I haven't thought about that. Your call. A member who drops out and signs up again goes to the back. On overlapping trips, per-member limits and making the order configurable, I haven't thought about that either. Your call.

**Q43.** Cancelled trips: should sign-up be refused with a plain message, drop-out still be allowed, pending reminders be dropped, and people waiting with open offers be told the offer is void? Should members see cancelled trips, and if so only ones that haven't started yet?

**A.** Members still see a cancelled trip. It stays in the list marked `cancelled: true`, and past trips are left out unless asked for, as with any trip. A trip that vanishes makes people phone. On refusing sign-ups, drop-outs, reminders and open offers for a cancelled trip, I haven't thought about that. Your call.

**Q44.** When an organiser changes a trip's start time or places, should everyone going and waiting be emailed (at least for time changes, even if nothing else changes for them)? Should the reminder move to the new time and be sent again if it had already gone out (i.e. 'exactly once' per start time)?

**A.** I haven't thought about that. Your call.

**Q45.** Organiser roles: can organisers create other organisers and demote or delete them? Can anyone remove or demote themselves or the first organiser, and must the last active organiser always remain? If ORGANISER_EMAIL changes on a later start, does the old organiser stay an organiser (additive) or lose the status?

**A.** I haven't thought about that. Your call.

**Q46.** Deleted (switched-off) members: should their email stay reserved, or can an organiser re-adding the same address reactivate the old member with their history, or create a new member? Should their name, phone, and outbox mail be kept for history or blanked after some time? Is it fine that deleting a member immediately kills their login links and sessions?

**A.** Yes, switching a member off means they can't log in any more, straight away. Their past trips still show them, because the club wants its history. On reusing their address, and on blanking their details later, I haven't thought about that. Your call.

**Q47.** What should members and organisers see? Members: names in the 'going' list as first name and initial (and for a single name?), full places/places_taken numbers or only whether a trip is full, and past trips (e.g. GET /trips?include_past=true). Organisers: should going/waiting lists include member email as well as id, name and phone? Should members get a plain-words reason when refused, a 'my trips' list (GET /me/trips), and should organisers get emails when a trip fills or someone drops out?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.". A one-word name is shown whole. A member without a place sees only how many are going. Past trips are left out unless asked for; what you call that is up to you. Organisers see full names and phone numbers; on emails in those lists, I haven't thought about that. Every refusal carries a plain sentence in `message`. On a 'my trips' list and on mailing organisers when a trip fills or someone drops out, I haven't thought about that. Your call.

**Q48.** If an email can't be written to the outbox or the MAIL_SENDER raises an error, should the signup or promotion still stand with the mail retried later, or should the action fail? If the server crashes mid-action (e.g. a drop-out and promotion), is it acceptable for the promotion email to be delayed until restart, provided no place is lost and no email is sent twice? Can old outbox files be pruned after some period?

**A.** The sign-up or move-up still stands. A sign-up must not be lost because the mail is down. The failed mail is kept, and organisers can list failures with `GET /mail/failures`. On retrying, on a delayed mail after a crash, and on pruning the outbox, I haven't thought about that. Your call.

**Q49.** Is config.json read once at startup or re-read when values are needed (like now.txt), so committee changes apply without a restart? What keys belong in it beyond reminder_days and reminder_hour (e.g. 24-hour window, offer lifetime, login link and session lifetimes, login rate limit, max places, base URL for login links), and what should happen if the file is missing, malformed or has invalid values (refuse to start with a clear error, or fall back to defaults)?

**A.** It's read once at start. The keys are `club_name`, `timezone`, `reminder_days`, `reminder_hour`, `late_window_hours`, `guest_limit`, `empty_place_alert_hours`, `claim_hours` and `club_contact`, all optional with their defaults. If the file is broken or the time zone is unknown, the server refuses to start with one plain line and a non-zero exit. It must never fall back silently. On adding other keys, I haven't thought about that. Your call.

**Q50.** Audit log (GET /log): should it cover member self-service actions and system actions (e.g. automatic promotions) as well as organiser actions? Should it show member ids and names only, or also emails and phone numbers? Should it be filterable by trip, member or date, and kept forever?

**A.** It covers what an organiser does for someone else or to a trip. Each entry has `at`, `by`, `action`, `member` and `trip_id`, with `by` and `member` as email addresses. When a member says "I never dropped out", someone has to be able to check. On self-service and automatic actions, filters and how long it's kept, I haven't thought about that. Your call.

**Q51.** Operational and security details: is it acceptable that a forwarded login link works for 7 days and that the login email contains only the link (no expiry text)? Should expired sessions and tokens be cleaned up automatically? Is handling requests one at a time (single lock) fine for simultaneous sign-ups for the last place? If a JSON file under DATA_DIR is malformed, should the server refuse to start or skip and log, and do you want backups? If now.txt goes backwards or is unreadable, keep the last good time or fall back to the system clock? Where should request and error logs go (stdout/stderr or a file under DATA_DIR)?

**A.** Yes, a link working for 7 days is fine; nothing here is worth stealing. On expiry text, I haven't thought about that. Whatever the locking, two people asking for the last place at once must end with exactly one of them getting it. A confirmed sign-up must survive the server being killed. On bad data files, backups and the clock file, I haven't thought about that. Your call. Cleanup and where logs go are up to you.

**Q52.** Extensibility: should email templates use named placeholders (e.g. {name}, {trip_title}, {starts_at}) with a fallback to built-in text if a template is missing or has an unknown placeholder? What should MAIL_SENDER's send(message) receive (e.g. to, subject, body, kind), and should outbox files still be written when a custom sender is configured? Should members accept extra fields without code changes, and should storage be swappable by a setting or is a clean internal interface enough?

**A.** On placeholders and fallbacks in the templates, I haven't thought about that. Your call. `send(message)` gets the dict that would have been written to the outbox. With a custom sender, the outbox stays empty. On extra member fields, I haven't thought about that. Your call. How storage is built is up to you.
