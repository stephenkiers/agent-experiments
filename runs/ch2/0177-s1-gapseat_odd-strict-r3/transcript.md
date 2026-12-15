# Questions put to the client, and the client's answers

**Q1.** When a place frees up (a member drops out or is removed), should the first person on the waiting list be promoted automatically, strictly in waiting-list order, and emailed straight away? Or should an organiser approve it, or should there be an offer/confirm step with a deadline?

**A.** Automatically, no approval step. The first person waiting gets the place and is emailed. It's fair, and it's no work for the organiser.

**Q2.** If an organiser increases a trip's places, should waiting members be promoted automatically, in order, to fill the new places?

**A.** Yes. They move up by the normal rules and get an email, just as if someone had dropped out.

**Q3.** If an organiser reduces a trip's places below the number already going, should everyone going be kept (trip is over-full), should the most recent sign-ups be moved to the waiting list with emails, or should the change be refused?

**A.** Keep everyone. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** When should the reminder be sent: a fixed number of hours before the start (e.g. 24 or 48), or at a fixed local time such as 18:00 the evening before? Should it go only to members with a place (not the waiting list)? Might the club want several reminders or different lead times per trip?

**A.** One reminder, 2 days before, at 09:00 club time, and only to people with a place. It should say how to drop out. Two days leaves time to fill a freed place before the last 24 hours. Put the numbers in the config as `reminder_days` and `reminder_hour`. I haven't thought about different lead times per trip, so that's your call.

**Q5.** If someone signs up or is promoted less than the reminder lead time before the trip, or the server was down or the clock jumped past a due reminder, should the reminder still be sent (immediately or late)? Should a reminder ever be sent for a trip that has already started?

**A.** If someone gets a place after the reminder time has passed, send them the reminder at once, one time. After a restart or a clock jump, each reminder still goes exactly once. I haven't thought about trips that have already started. Your call.

**Q6.** If the server restarts or crashes, must all members, trips, sign-ups, waiting lists, sessions and pending reminders survive intact, with no reminder ever sent twice?

**A.** Yes. A sign-up that was confirmed must survive the server being killed, because a lost sign-up strands someone. Each reminder goes exactly once, even across a restart.

**Q7.** How long should a login link stay valid, should it be single-use, and how long should a session last before the member must log in again?

**A.** A link works for 7 days and can be used more than once. Staying logged in lasts 90 days. Members open mail days late and click twice, and there's nothing here worth stealing.

**Q8.** When someone requests a login link with an email that is not a member, should the server reply 200 with the same response and send nothing, so membership can't be guessed? Or should it tell them, or tell an organiser, so they can be added?

**A.** The reply is the same status and body whether or not the address belongs to a member, and nothing is sent to a stranger. Otherwise anyone could find out who is in the club.

**Q9.** Can anyone register themselves, or can members only be created by organisers via POST /members?

**A.** Nobody registers themselves. Only people an organiser has added with `POST /members` can log in or sign up. The club knows its members, and open sign-up invites strangers.

**Q10.** Who may see members' phone numbers, emails and the going/waiting lists? Should ordinary members see only title, time, places and places_taken (and perhaps attendee names), with full lists and contact details visible only to organisers and never put into emails to other members?

**A.** Phone numbers and full names are for organisers only. A member with a place sees the others going as first name and initial, like `going` as a list of `{"name": "Mary O."}`. A member without a place sees only how many are going. Phone numbers must not get around.

**Q11.** Should a member see their own status on a trip (going, waiting with position, or not signed up), and should GET /trips and GET /trips/{id} include it for the requesting member?

**A.** Yes. A member reading a trip sees their own state in `me`: `{"status": "going" | "waiting" | "offered" | "none"}`, with `position` when waiting. They aren't shown how long the waiting list is or who is on it.

**Q12.** Should sign-up or drop-out be refused (4xx) or treated as harmless success in these cases: trip already started, past or cancelled; signing up twice; dropping out when not signed up? Can a member drop out from the waiting list?

**A.** Signing up for a trip that has started is refused. Dropping out after the start is also refused, with a plain message that the trip has started, and they stay listed as going. Signing up twice, or dropping out when not on the trip, succeeds and returns the current state, because they click twice and an error makes them phone. Yes, a member can drop out from the waiting list. I haven't thought about cancelled trips. Your call.

**Q13.** If a member drops out and signs up again, should they rejoin at the back of the waiting list or the end of the going list? Must waiting-list order be unaffected by retries or double-clicks, and is first-come-first-served by arrival at the server fine when two people go for the last place?

**A.** They go to the back. A repeat click returns the same state and position and takes no second place. Two people going for the last place is fine on arrival order: exactly one gets it, and the waiting order follows arrival with no gaps or repeats.

**Q14.** When an organiser cancels a trip, should everyone going or waiting be emailed, should the trip stay visible in the list marked cancelled, and should sign-ups be refused afterwards?

**A.** Everyone signed up or waiting is emailed, and the trip stays in the list with `"cancelled": true`. A trip that vanishes makes people phone. I haven't thought about refusing sign-ups afterwards. Your call.

**Q15.** If an organiser changes a trip's start time, should reminders be rescheduled and going and waiting members be emailed? Should an edit to a time already in the past be refused?

**A.** I haven't thought about that. Your call.

**Q16.** Can organisers create other organisers (POST /members with organiser true, or promote/demote later), and can an organiser delete themselves or the last remaining organiser (I'd suggest blocking the last)?

**A.** I haven't thought about that. Your call.

**Q17.** When an organiser deletes a member, should their places be released (promoting waiting people), their sessions and login links stop working immediately, and any queued reminders for them be dropped?

**A.** A removed member is switched off, so they can't log in. Their places on future trips are freed and passed on by the normal rules. They get no mail.

**Q18.** When a member is deleted, should their personal data be erased or kept for history?

**A.** Keep it. They're switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q19.** Should organisers be able to add or remove a member from a specific trip on their behalf (e.g. phone sign-ups)? If so, which emails should be sent? Should members otherwise be able to sign up or drop out only for themselves?

**A.** Yes, because some members phone. An organiser's sign-up or drop-out carries `member_id` (and `guest_name` if wanted), and the member is emailed. A member trying to do the same for someone else is refused.

**Q20.** Should GET /trips list past and cancelled trips or only upcoming ones, and in what order?

**A.** Soonest first. Past trips are left out unless asked for.

**Q21.** Which events should trigger an email (sign-up confirmation, promotion, drop-out confirmation, trip changed, trip cancelled, removed from trip or club)? Any to leave out, and should members be able to choose which they receive?

**A.** Mail is plain text, and replies go to a real person, never a no-reply address. Each mail file carries `reply_to`. Ask me about specifics.

**Q22.** Should the system limit login requests (e.g. a few per hour per email and per client address) so it can't be used to spam members?

**A.** Yes. At most 3 login links per email address per hour, counting addresses that aren't members too. The reply stays the same either way. It stops someone filling a member's inbox.

**Q23.** Should the same email be refused as a duplicate member, and is email matching case-insensitive?

**A.** Yes. Every member has their own address, so a second member with the same address is refused. Addresses are compared ignoring case and spaces.

**Q24.** Should members be blocked from signing up for two trips that overlap in time?

**A.** I haven't thought about that. Your call.

**Q25.** Should a late drop-out (e.g. within 24 hours of the trip) be treated differently, such as flagged to organisers?

**A.** In the last 24 hours a freed place isn't given automatically. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before might never see it, and the seat would go empty. The hours come from `late_window_hours` in the config.

**Q26.** Should there be limits on the maximum number of places, title length, request body size, or how many trips a member can be signed up for at once?

**A.** I haven't thought about that. Your call.

**Q27.** Should a member be able to log out or revoke their sessions, and should a new login invalidate older sessions?

**A.** I haven't thought about that. Your call.

**Q28.** Should members be able to update their own details (name, phone, email)? If they change their email, must the new address be verified by a link first? Might more member fields (emergency contact, dietary needs) be added later?

**A.** I haven't thought about that. Your call.

**Q29.** Which time zone do members think in, and should emails show trip times in the club's local time rather than UTC, including across daylight saving changes?

**A.** Every time is in the club's own time zone, set once as `timezone` in the config, `Europe/London` if absent. That goes for everything sent and shown, written as 24-hour `HH:MM`. Everyone is in one place, so 9:00 must mean 9:00.

**Q30.** Is about 200 members and a few dozen trips the permanent scale, so that file-based storage with all data in memory is fine, or might the club grow to need a database later?

**A.** That's up to you.

**Q31.** How long should personal data (past trips' attendee lists, outbox emails, logs) be kept, and should old outbox files and logs be cleaned up or rotated so the disk doesn't fill?

**A.** I haven't thought about that. Your call.

**Q32.** What should the server log (requests, errors, emails sent) and where (stdout or DATA_DIR)? Is it acceptable to log no emails, phones or tokens, and to store login tokens and sessions only as hashes on disk?

**A.** That's up to you.

**Q33.** Is it fine that the server listens only on 127.0.0.1 over plain HTTP, with someone else putting HTTPS in front of it?

**A.** That's up to you.

**Q34.** How will data be backed up, should the server make its own snapshots under DATA_DIR, and who at the club will have access to DATA_DIR and backups?

**A.** An organiser can take everything out as one JSON file with `GET /export`, and a new server started with `IMPORT_FILE` pointing at it picks up where it left off. The club must be able to leave. I haven't thought about who holds the backups.

**Q35.** When real email sending replaces the outbox files (SMTP or a provider), should the server retry failed sends and queue or spread out mass emails to respect provider rate limits? Might SMS or push notifications come later?

**A.** If sending fails, the action still succeeds. The failed mail is kept, and organisers can list failures with `GET /mail/failures`. A sign-up must not be lost because the mail service is down. I haven't thought about retries, rate limits or SMS. Your call.

**Q36.** Is https://club.example/login?token=... the real address the front-end will use, should it be configurable, and will the screens be served from a different origin so that CORS must be allowed?

**A.** I haven't thought about that. Your call.

**Q37.** How should organisers find out about bounced emails caused by a mistyped address, given the server can't see bounces?

**A.** I haven't thought about that. Your call.

**Q38.** Should the server keep an audit trail of who added, removed, cancelled or changed what and when, readable by organisers, and for how long? Should attendee lists be exportable (e.g. CSV) for organisers on the day, and may that data leave the system?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, readable at `GET /log`. When a member says "I never dropped out", someone has to be able to check. I haven't thought about how long to keep it, or about CSV lists. Your call.

**Q39.** Should there be a maintenance or read-only mode, or organiser announcements to all members or a trip's attendees? Might the club later want per-trip rules (price, guest places, minimum numbers, sign-up deadlines, drop-out cut-offs), extra endpoints (my trips, list members, history), or API versioning?

**A.** I haven't thought about that. Your call.

**Q40.** How should the server behave if now.txt is malformed or the clock moves backwards: ignore it and use the last good time, fall back to real time, or refuse to run?

**A.** I haven't thought about that. Your call.

**Q41.** In the late window (the last `late_window_hours` before the start), when a place frees up, should every waiting member see `me.status` "offered" (seeing only that an offer exists to them, not who else was emailed), and may only waiting members accept, or can any member sign up directly? Does the offer stay open until the trip starts, with the first to accept winning one place per freed place? If someone accepts after the place is gone, should they get a refusal saying it has gone and keep their waiting-list position?

**A.** Yes, everyone waiting is emailed and sees `me` with status "offered". They take it with `POST /trips/{id}/accept`, and the first to accept gets it. They're never shown who else is waiting. The offer stays open until the trip starts. Anyone who accepts after the place has gone is told plainly that it has gone. I haven't thought about whether a non-waiting member can sign up directly then, or about their waiting position afterwards. Your call.

**Q42.** Should the late-window rule (offer to everyone waiting, first to accept gets it) apply to every way a place can free up, meaning member drop-outs, removed members, and organisers raising the number of places, or only to member drop-outs?

**A.** Every way. A freed place is a freed place, whether someone dropped out, was removed, or the organiser added places. Inside the late window it's first to accept.

**Q43.** Can an organiser sign a member up when the trip is full, so it goes over-full on purpose, or should organiser sign-ups also go to the waiting list?

**A.** I haven't thought about that. Your call.

**Q44.** When an organiser signs someone up with `guest_name`, does the guest take a place of their own and count in `places_taken`, is it still tied to the given `member_id` (with the email going to that member), and can one member bring several guests?

**A.** The guest takes a place of their own and counts in `places_taken`, so the booking counts 2. They stay tied to that `member_id`, and the member gets the email. It's one guest per member per trip, because more than one crowds members out.

**Q45.** Which events should send email? Proposed list: sign-up confirmation, waiting-list confirmation, promotion, late-window offer, drop-out confirmation, trip cancelled, trip time or title changed, removed from a trip by an organiser, and the reminder. All plain text, one `kind` word each, and members cannot opt out. Should any be added or dropped?

**A.** Mail is plain text, and replies go to a real person, never a no-reply address. Each mail file carries `reply_to`. I haven't thought about opting out. Ask me about specifics.

**Q46.** What address should `reply_to` carry on every email: one club-wide address from a config key, or the address of the organiser who made the change?

**A.** Neither. Replies go to the trip's contacts, so `reply_to` is a list. Each trip has `contacts`, a list of organisers that starts as the organiser who made it and can be changed with `PATCH /trips/{id}`. If no contacts are left, replies go to `club_contact` from the config.

**Q47.** Where should the config (`timezone`, `reminder_days`, `reminder_hour`, `late_window_hours`, plus the login link base URL such as https://club.example/login) live: `config.json` in DATA_DIR, a path in an environment variable, or environment variables only? Should changes be picked up live or need a restart, and should a change to `reminder_days` or `reminder_hour` apply to unsent reminders for existing trips or only to trips created afterwards?

**A.** In `config.json` in `DATA_DIR`, read at start, so a change needs a restart. The numbers will be argued about at the next committee meeting, so they must stay out of the code. I haven't thought about the login link address, or whether a changed reminder setting applies to existing trips. Your call.

**Q48.** Should GET /export and GET /log (which hold names, phones and emails) be readable only by organisers, and should the export leave out login token and session hashes (so people log in again after an import and a stolen backup can't be used to log in), containing only members, trips, sign-ups, waiting lists, the log and mail failures?

**A.** Yes, organisers only for both `GET /export` and `GET /log`. The export has to be everything, including the log and the failed mail, so the club can leave. I haven't thought about leaving out login sessions. Your call.

**Q49.** Is it acceptable for an organiser to make another member an organiser (POST /members with organiser true), and should I block deleting or demoting the last remaining organiser?

**A.** I haven't thought about that. Your call.

**Q50.** When an organiser signs someone up or drops them out for a member, should the audit log and email say which organiser did it (e.g. 'signed up by an organiser')? Can an organiser's `guest_name` guests ever appear to ordinary members by full name?

**A.** Yes, the log records who did it and when, with `by` as the organiser's address. I haven't thought about what the email says about it. Full names are for organisers only. A member with a place sees first name and initial.

**Q51.** May a member see their own full details (name, phone, email) and edit their name and phone, with email changes allowed only by an organiser so nobody can redirect login links to another address?

**A.** I haven't thought about that. Your call.

**Q52.** Is it fine that login tokens and sessions are stored only as hashes, logs never contain emails, phones or tokens, data files and the outbox are readable only by the server's own user (e.g. mode 0600/0700), sessions end via a log-out call (POST /logout), and removing a member or demoting an organiser immediately revokes their sessions and unused login links?

**A.** How it's stored and logged is up to you. A removed member is switched off and can't log in. I haven't thought about log-out or demoting organisers. Your call.

**Q53.** Should I cap request body size (say 64 KB), title length, and places (say 1 to 500), rejecting anything larger with a 4xx, rate-limit repeated failed token attempts per client, and leave CORS off by default (allowing only an origin set in config)?

**A.** I haven't thought about that. Your call.

**Q54.** Should an organiser viewing GET /mail/failures be able to read the full mail body (which can contain login links), or only the recipient, subject and kind with login-link bodies hidden?

**A.** I haven't thought about that. Your call.

**Q55.** If IMPORT_FILE is given to a server that already has data under DATA_DIR, should it refuse rather than overwrite, and reject a malformed file? After an upgrade, may a newer server migrate the data files on first start, or must old files always load unchanged (and may the `now.txt` clock, config and data format drift apart)?

**A.** A malformed `IMPORT_FILE` means it refuses to start, printing one plain line and exiting non-zero. It never falls back silently. The import is meant for a server with an empty `DATA_DIR`. I haven't thought about one that already has data, or about upgrades. Your call.
