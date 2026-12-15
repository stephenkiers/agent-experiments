# Questions put to the client, and the client's answers

**Q1.** When a place opens up (a member drops out of a full trip, or an organiser raises the number of places), should the first waiting person be promoted automatically and emailed, or should the place be offered to them to accept (or approved by an organiser)?

**A.** It goes automatically to the first person waiting, and they get an email. It's fair and it's no work for the organiser. The same applies when an organiser raises the places: people move up by the normal rules, with mail.

**Q2.** If an organiser lowers a trip's places below the number already going, should existing members keep their place (trip temporarily over capacity), should the most recent sign-ups be moved to the waiting list (and emailed), or should the change be refused?

**A.** Nobody is removed. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q3.** Can someone who is not already a member join by themselves, or only people an organiser has added via POST /members (no self-registration)?

**A.** Only people an organiser has added can log in or sign up, so `POST /members` is for organisers only. Nobody registers themselves, because open sign-up invites strangers on to trips.

**Q4.** How long should a login link stay valid and should it be single-use? How long should a session last before the member must log in again?

**A.** Seven days, and it can be used more than once. Staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing.

**Q5.** If someone requests a login link for an email that is not a member, should the call still return 200 with the same reply and send nothing (so outsiders cannot discover who is a member), or return an error?

**A.** Same reply whether or not the address belongs to a member, same status and same body, and nothing is sent to a stranger. Otherwise anyone could find out who's in the club.

**Q6.** Can organisers make other members organisers (organiser: true on POST /members), can there be several organisers, can an organiser remove themselves or another organiser, and should the last remaining organiser be protected from removal?

**A.** Yes, there are about six of us, and any organiser can do anything on any trip. Making others organisers, removing organisers and protecting the last one I haven't thought about. Your call.

**Q7.** When an organiser deletes a member, should their places on trips be released (promoting waiting people), should they be removed from all trip and waiting lists, should their sessions and login links stop working immediately, should they be emailed, and should their personal data and history be erased or kept?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on to people waiting in the usual way, and past trips still show them. They don't get an email. The club wants its trip history.

**Q8.** When a trip is cancelled, should everyone going and waiting be emailed, and should signing up or dropping out then be refused?

**A.** Yes, everyone signed up or waiting gets an email. The trip stays in the list with `cancelled: true`, because a trip that vanishes makes people phone. Refusing sign-ups or drop-outs afterwards I haven't thought about. Your call.

**Q9.** If an organiser changes a trip's start time or title, should going and waiting members be emailed about the change, and should the reminder move to the new time automatically?

**A.** I haven't thought about that. Your call.

**Q10.** How long before a trip should the reminder be sent (e.g. 24 hours, 2 days), and should it go only to people who are going or to waiting people too?

**A.** One reminder, two days before, at 09:00 club time, only to people with a place, and it tells them how to drop out. Two days gives time to fill a freed place before the last-24-hours rule starts. Those numbers are `reminder_days` and `reminder_hour` in the config.

**Q11.** Should members be refused when signing up for a trip that has already started or been cancelled? Should dropping out after the start be refused too?

**A.** Yes, nobody can sign up once a trip has started. For cancelled trips I haven't thought about it. Your call. Dropping out after the start is refused too, with a plain message saying the trip has started, and they still show as going. Money and reservations are the trip organiser's business.

**Q12.** If a member signs up twice for the same trip, or drops out when not signed up, should it be refused with an error or treated as harmless (return the current status)?

**A.** Harmless. It succeeds with a 200 and returns the current state, the same place or the same waiting position, and nothing extra is taken. They click twice, and an error makes them phone.

**Q13.** Should GET /trips show members all trips including past and cancelled ones (cancelled marked as such), or only upcoming active trips?

**A.** Soonest first, with past trips left out unless asked for. Cancelled trips stay in the list, marked cancelled.

**Q14.** If the server stops and restarts (crash, deploy, reboot), must trips, sign-ups, waiting lists, sessions, pending emails and sent-reminder records all survive, and must a reminder never be sent twice even if the restart happens around the reminder time?

**A.** A confirmed sign-up must survive the server being killed, because a lost sign-up strands someone. Each reminder goes out exactly once, restart or not. The rest I haven't thought about. Your call.

**Q15.** If the server was down or the clock jumped past a reminder time, should the missed reminders still be sent, and what should happen if the trip has already started?

**A.** Each reminder is still sent, exactly once. What happens if the trip has already started I haven't thought about. Your call.

**Q16.** If someone signs up so close to the start that the reminder time has already passed, should they still get a reminder?

**A.** Yes, they get the reminder straight away, once.

**Q17.** Can members see who else is going (names only), or can only organisers see attendee lists as the contract implies? Can members see other members' names, phone numbers or emails anywhere?

**A.** A member who has a place sees the others going as first name and initial, like `{"name": "Mary O."}` in the `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers must not get around.

**Q18.** Should members see their own status (going/waiting and position) on a trip, e.g. via a 'my_status' field, and be able to list the trips they are signed up for or waiting on (e.g. a minimal GET /me)?

**A.** Yes. Call it `me`, with `status` as going, waiting, offered or none, plus `position` when waiting. They aren't shown how long the list is or who's on it. A list of their own trips I haven't thought about. Your call.

**Q19.** Should members who drop out and later sign up again go to the back of the waiting list?

**A.** Yes, they go to the back.

**Q20.** When someone ahead on the waiting list leaves, should those behind simply move up silently, or be emailed their new position (versus only being told when they get a place)?

**A.** I haven't thought about that. Your call.

**Q21.** Should the emails we send (changes, reminders) ever contain other members' personal details, or only trip title, time and the recipient's own status?

**A.** I haven't thought about that. Your call.

**Q22.** Should login requests be rate-limited (e.g. 5 per hour per email) to prevent inbox spamming and token guessing?

**A.** Yes, at most three links per address per hour, counting addresses that aren't members too. The reply stays the same either way. It stops someone filling a member's inbox.

**Q23.** Is it acceptable to keep all data, including emails and phone numbers, in plain files under DATA_DIR with owner-only permissions, given there is no database or encryption in the standard library?

**A.** That's up to you.

**Q24.** Should organisers be able to sign members up for, or remove them from, a trip on their behalf, or is that out of scope for now? Can organisers also sign up for trips as ordinary members?

**A.** Yes. Some members phone, so an organiser can sign them up or drop them out by sending `member_id` in the body, and the member gets an email. Organisers signing up as ordinary members I haven't thought about. Your call.

**Q25.** Is a waiting list size limit needed or should it be unlimited, and are there limits on places (e.g. at least 1)?

**A.** I haven't thought about that. Your call.

**Q26.** If a member with a place drops out very close to the trip (within a day or two), should that be allowed normally, or restricted or flagged to organisers?

**A.** They can drop out. In the last 24 hours the freed place isn't handed on automatically, though. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before may never see the email, and the seat goes empty.

**Q27.** Should members be able to update their own name and phone, or is that done only by organisers for now? Should members be able to delete their own account?

**A.** I haven't thought about that. Your call.

**Q28.** Which rules are likely to vary by trip or over time and should be configurable (reminder lead time, waiting-list policy, sign-up cut-off, max waiting list size), and what should the defaults be?

**A.** The numbers go in `DATA_DIR/config.json`, not in code: `club_name`, `timezone` (Europe/London), `reminder_days` (2), `reminder_hour` (9), `late_window_hours` (24) and `guest_limit` (1). They'll be argued about at the next committee meeting.

**Q29.** Should old data (outbox files, expired tokens, past trips, logs) be cleaned up or kept forever, and is there any retention expectation?

**A.** I haven't thought about that. Your call.

**Q30.** Should the server log requests and errors to stdout/stderr, and do you need any monitoring beyond GET /health?

**A.** I haven't thought about that. Your call.

**Q31.** Is email the only notification channel you expect, or might SMS/push be added later (so notifications should sit behind a pluggable channel)?

**A.** Email's all I'm expecting. What will change is how mail is sent, because the club will move to a mail service later, so make that swappable with a `MAIL_SENDER` setting naming a module with `send(message)`.

**Q32.** Should email wording be easy for non-developers to edit (e.g. template files under DATA_DIR) rather than fixed in code?

**A.** Yes, the secretary will want to reword them. Put one file per kind of mail in a `templates/` folder beside `server.py`, not under DATA_DIR.

**Q33.** Will the login method possibly change later (passwords, SSO)?

**A.** Yes. The national association plans one login for all clubs. So `AUTH=header` should trust the `X-Member-Email` header and send no links.

**Q34.** Will member data grow beyond email, name and phone (e.g. emergency contact, membership expiry), so the member record should be easily extensible?

**A.** I haven't thought about that. Your call.

**Q35.** Will trips gain more fields later (location, price, difficulty, description), and should the API accept and store unknown fields now?

**A.** I haven't thought about that. Your call.

**Q36.** Is the 200-member, single-process scale a firm limit, or should storage be easy to swap for a database later?

**A.** That's up to you.

**Q37.** Should the API be versioned (e.g. a /v1 prefix) for front-end developers, or do you want the contract paths as-is?

**A.** That's up to you.

**Q38.** What is `guest_limit` (default 1) for? Can a member bring guests on a trip, do guests take places, how would a member sign up with guests (e.g. `{"guests": n}`), drop one out, or appear in the lists, and do we store guests' names or phones or just a count? If it isn't needed, should I ignore it for now?

**A.** Don't ignore it. A member can bring one guest per trip, because partners come along and more would crowd members out. The guest is named in the sign-up with `guest_name`, takes a place (the booking counts 2 in `places_taken`), and shows with `guest_name` in an organiser's `going` and `waiting` lists. We store the name; phones and dropping just the guest I haven't thought about, so that's your call.

**Q39.** In the last 24 hours, when a freed place is offered to everyone waiting and the first to `POST /trips/{id}/accept` gets it: if the trip is full again or two people accept at nearly the same time, does the first win and the second get a plain 4xx refusal (e.g. 409 'already taken')? Should the organiser be told a place is unfilled, which email does a person get when offered or promoted, and does the offer stay open until the trip starts (closing then) or expire sooner?

**A.** The first to accept wins and gets 200 `{"status": "going"}`. Anyone after that is told plainly that the place has gone; the exact code is your call. As soon as it's taken, everyone else who was offered it gets an email saying it's gone. The offer stays open until the trip starts. If the place is still empty `empty_place_alert_hours` before the start (6 unless changed), the organisers get an email. Which email someone gets when offered or moved up I haven't thought about. Your call.

**Q40.** In the last 24 hours, if a place is free (offered but not yet taken) or the trip is full and a new member signs up, should they get the place straight away, or wait behind the people already offered it? Should they join the waiting list as eligible to accept immediately?

**A.** I haven't thought about that. Your call.

**Q41.** Should the last-24-hours rule (freed places offered to all waiting, first to accept wins) also apply when an organiser raises places or removes or switches off a member, or only to member drop-outs? Otherwise should the place go automatically to the first waiting person?

**A.** It applies to any place freed in the last 24 hours, whatever freed it: everyone waiting is emailed and the first to accept gets it. Before that window, the place goes automatically to the first waiting person who fits, with an email.

**Q42.** If an organiser adds a member whose email belongs to a switched-off member (e.g. a mistake, or they rejoin the club), should that reactivate the old record with its trip history, be refused as a duplicate so an organiser must decide, or should there be a separate re-enable action? Is it fine that switched-off members stay in the data forever and their email stays reserved?

**A.** Every member has their own address, compared ignoring case and spaces, so adding someone with that address is refused and an organiser decides. A separate re-enable action I haven't thought about, so that's your call. Switched-off members staying in the data is fine, because the club wants its trip history.

**Q43.** With `AUTH=header`, the server would trust `X-Member-Email` from anyone who can reach it. Is it OK to accept that header only when a shared secret (e.g. a `TRUSTED_PROXY_SECRET` env var) is also sent by the association's login proxy, and refuse it otherwise? Should the header alone authenticate each request (unknown or disabled email gets 401) instead of bearer sessions, with the /login endpoints disabled?

**A.** With `AUTH=header` the caller is whoever's address is in `X-Member-Email`, no links are sent, and `POST /login/request` is refused. A shared secret and the exact status for an unknown or switched-off address I haven't thought about. Your call.

**Q44.** How should reminders behave in edge cases? (a) When an organiser changes a trip's start time, move the reminder to the new time, and send again only if none was sent yet (at most one per person per trip)? If the new time is sooner than the reminder time or already past, send straight away or skip? (b) If the server is down and comes back after the trip started, skip missed reminders? (c) On daylight-saving days when 09:00 Europe/London doesn't exist or happens twice, send at the first 09:00 that occurs?

**A.** I haven't thought about any of those three. Your call. The one thing that holds is that each reminder is sent exactly once.

**Q45.** If an email can't be written or delivered (disk full, MAIL_SENDER raises an error, an address bounces), or the server is killed between saving a change and writing the email, should the sign-up or change still succeed with the email queued and retried (for how long, and who is alerted)? Is a lost or duplicated change email acceptable, or must each be sent exactly once like reminders? Should organisers be able to see failed or undeliverable mail?

**A.** The sign-up or change still succeeds, because it mustn't be lost just because the mail service is down. The failed mail is kept, and organisers can list failures with `GET /mail/failures`. Retrying, alerts, and lost or duplicated change emails I haven't thought about. Your call.

**Q46.** For mail: should MAIL_SENDER's `send(message)` receive a dict with to/subject/body/kind, with the outbox JSON file written by default when it is unset? Is simple `{placeholder}` substitution ({name}, {trip_title}, {starts_at}, {club_name}) enough for templates, with starts_at in club local time, one template file per kind, and the kind name used as the outbox `kind`?

**A.** Yes. `send(message)` gets the same dict that would have been written to the outbox, and the outbox is the default when `MAIL_SENDER` isn't set. Templates are one file per kind of mail in `templates/`. Times are written in club time as 24-hour `HH:MM`. Placeholder style and the `kind` name are up to you.

**Q47.** For config.json: should changes to reminder_days, reminder_hour, late_window_hours and guest_limit take effect without a restart, and should a changed value re-time reminders already scheduled? If the file is missing or has a bad value (e.g. an unknown timezone), should the server start with defaults and log a warning, or refuse to start with a clear error?

**A.** `config.json` is read at start, so a change needs a restart. Every key is optional and has its default. If the file is broken or the time zone is unknown, the server refuses to start: it prints one plain line and exits non-zero. It never falls back silently. Re-timing reminders that are already scheduled I haven't thought about. Your call.

**Q48.** If a former (switched-off) member asks the club to erase their personal data, should organisers be able to blank their name, phone and email while keeping their place in the trip history as 'former member'?

**A.** I haven't thought about that. Your call.

**Q49.** If two organisers edit the same trip at the same moment (e.g. one lowers places while another cancels), is last-write-wins fine, with every change processed one at a time so sign-ups and waiting lists never end up muddled?

**A.** Two organisers editing at once I haven't thought about, so that's your call. What must hold is that a trip never has more bookings than places, and the waiting order follows arrival with no gaps or repeats.

**Q50.** Should I accept, store and return unknown extra fields on trips and members, so the front-end team can add things like location or description without a server change?

**A.** I haven't thought about that. Your call.

**Q51.** For operations: should the server log requests, errors and emails sent to stdout, and may I also keep a daily-rotated or size-limited log under DATA_DIR/logs? Should outbox files, expired tokens and sessions be kept forever or cleaned up after a set time (e.g. outbox files older than 90 days)? Should the data folder be safe to copy while the server runs (atomic writes), and do you want any built-in backup or export, or will you copy DATA_DIR yourself?

**A.** Logging and clean-up I haven't thought about. Your call. How you write the files is up to you, as long as a confirmed sign-up survives the server being killed. I do want an export: an organiser can take everything out as one file with `GET /export`, and a new server started with `IMPORT_FILE` loads it. The club must be able to leave.

**Q52.** Should the API stay at the contract paths exactly, with any new endpoints I add (accept, GET /me, member list) following the same unversioned style? Should storage sit behind a small interface (a store module) so it can later be swapped for a database, even though it is JSON files for now?

**A.** That's up to you, both the paths and the storage.
