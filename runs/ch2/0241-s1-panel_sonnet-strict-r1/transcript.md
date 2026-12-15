# Questions put to the client, and the client's answers

**Q1.** When a going member drops out of a full trip and people are waiting, should the first waiting person automatically get the place and an email, or should they have to confirm it (within some time), or an organiser approve it?

**A.** Automatically. The first person waiting gets the place at once and is emailed. It's fair and it's no work for the organiser.

**Q2.** If an organiser increases a trip's places, should waiting people be promoted automatically in order and emailed?

**A.** Yes. They move up by the normal rules, in order, and each one is emailed.

**Q3.** If an organiser reduces a trip's places below the number already going, should the change be refused, or should the latest sign-ups be moved to the waiting list (with emails)?

**A.** Neither. Nobody is removed. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** How long before a trip should the reminder be sent (e.g. 24 or 48 hours), is that the same for every trip or might organisers set it per trip, and should it go only to people going or also to those waiting?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the last 24 hours. It's one club-wide setting, not per trip: `reminder_days` and `reminder_hour` in `config.json`. It goes only to people with a place, and it tells them how to drop out.

**Q5.** If someone signs up, or a trip is created or rescheduled, when the trip is already inside the reminder window (or the clock jumps past several reminder times), should a reminder be sent immediately (once only) or not at all?

**A.** If someone gets a place after the reminder time has passed, send them the reminder at once, one time. If the clock jumps, each reminder still goes out exactly once. I haven't thought about rescheduling. Your call.

**Q6.** When a trip is cancelled, should everyone going or waiting be emailed, and should further signups be refused?

**A.** Yes, everyone signed up or waiting gets an email. The trip stays in the list marked `"cancelled": true`, because a trip that vanishes makes people phone. I haven't thought about refusing sign-ups after that. Your call.

**Q7.** If an organiser changes a trip's start time or title, should going and waiting members be emailed, and should pending reminders move to the new time?

**A.** I haven't thought about that. Your call.

**Q8.** When an organiser removes a member, should their trip signups and waiting positions be removed (freeing places and promoting waiting people), their sessions and login links stop working immediately, and their personal data be erased, or should a record be kept?

**A.** Switch them off, don't delete them. They can't log in any more. Their places on future trips are freed and passed on, and past trips still show them, because the club wants its trip history.

**Q9.** How long should a login link stay valid and should it be single-use? How long should a session last before the member must log in again, and should these lifetimes be configurable?

**A.** A link works for 7 days and can be used more than once. Staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing. I haven't thought about making those configurable. Your call.

**Q10.** If an email that is not a member asks for a login link, should the server reply 200 with the same response and send nothing (so membership can't be guessed), or report that the address is unknown?

**A.** Same reply, same status and body, and send nothing. Otherwise anyone can find out who's in the club.

**Q11.** Can members sign up for trips that have already started or been cancelled, or drop out after the trip has started? Should these be refused, and is there a cutoff before the start for signing up or dropping out (e.g. a late-dropout rule)?

**A.** Signing up after the start is refused. Dropping out after the start is refused too, with a plain message saying the trip has started, and they stay listed as going. I haven't thought about cancelled trips or a cutoff before the start. Your call.

**Q12.** Should cancelled and past trips appear in GET /trips (e.g. cancelled ones marked as cancelled), or only upcoming active ones? Should the list be filterable or paginated, and should members be able to see which trips they are on?

**A.** Cancelled trips stay in the list, marked `cancelled: true`. Trips are listed soonest first, and past ones are left out unless asked for. On any trip a member sees their own state under `me`. I haven't thought about filtering or paging. Your call.

**Q13.** Can organisers create other organisers (organiser true on POST /members) and demote or remove them, including themselves? Should the last organiser be protected from removal, can an organiser also sign up for trips as a member, and should any roles beyond member and organiser be anticipated?

**A.** I haven't thought about that. Your call.

**Q14.** Can members see who else is going on a trip (names and phones), or only organisers, or only the count of places taken?

**A.** A member who has a place sees the others going as first name and initial, like `{"name": "Mary O."}`. A member without a place sees only how many are going. Phone numbers and full names are for organisers only, so phone numbers don't get around.

**Q15.** Should members see their own status on a trip (going, waiting, waiting position), and should the position update when people ahead drop out?

**A.** Yes. A member sees their own state under `me`: going, waiting with their `position`, offered, or none. They aren't shown how long the waiting list is or who's on it. Organisers see all of it.

**Q16.** If a member signs up twice for the same trip, or drops out of a trip they are not signed up for, should that be a 4xx error or an idempotent 200 returning their current status?

**A.** A 200 with their current state, same as the first time, including waiting position. They click twice, and an error makes them phone.

**Q17.** Should a member who drops out be allowed to sign up again, and if so do they go to the back of the waiting list?

**A.** Yes, they can, and they go to the back.

**Q18.** Should email addresses be case-insensitive and unique across members, and what should happen on a duplicate POST /members?

**A.** Yes. Compare addresses ignoring case and spaces. A second member with the same address is refused with a plain message, because every member has their own address.

**Q19.** Should login requests be rate-limited per email address or per hour (e.g. about 5 per hour) to prevent mail-bombing, and what should happen when the limit is exceeded?

**A.** Three per email address per hour, not five. Requests for addresses that aren't members count too. Past that, no mail is sent, but the reply looks exactly the same.

**Q20.** If the server crashes or restarts, must all trips, signups, waiting lists, sessions, login tokens and pending reminders survive, and must a reminder never be sent twice or missed afterwards?

**A.** Yes. A sign-up that was confirmed must survive the server being killed, because a lost sign-up strands someone. Each reminder goes out exactly once, restart or not.

**Q21.** What validation is needed when creating or editing a trip: minimum or maximum places (e.g. at least 1), and must the start time be in the future?

**A.** I haven't thought about that. Your call.

**Q22.** Can organisers sign a member up for a trip or remove them from one on their behalf?

**A.** Yes, both. Some members phone. The organiser passes `member_id` in the body (and `guest_name` if wanted), and the member is emailed. A member can't do it for someone else.

**Q23.** Should members get a confirmation email when they sign up or join the waiting list, and an email when their waiting position changes?

**A.** I haven't thought about that. Your call.

**Q24.** Should anyone other than the member concerned receive emails, for example organisers being told about signups or dropouts, or is the attendee list enough?

**A.** I haven't thought about that. Your call.

**Q25.** If sending an email fails (e.g. the outbox folder is unwritable), should the signup still succeed and the email be retried later?

**A.** The sign-up still succeeds. It mustn't be lost because the mail is down. The failed mail is kept, and organisers can list failures at `GET /mail/failures`. I haven't thought about retrying. Your call.

**Q26.** Is 200 members and a single server process handling requests one at a time a safe expectation, including peaks such as when a popular trip opens? Could this grow to multiple clubs or higher load, which would affect how data is stored?

**A.** About 200 members is right. How it handles the load is up to you.

**Q27.** Is it fine for the server to bind only to 127.0.0.1, with TLS and the public https://club.example hostname handled by a proxy in front?

**A.** That's up to you.

**Q28.** Should members be able to see or change their own profile data, or only organisers?

**A.** I haven't thought about that. Your call.

**Q29.** How long should data about deleted members, past trips and outbox emails be kept, and should outbox files ever be cleaned up (e.g. keep trips and emails indefinitely except personal details on member deletion)?

**A.** I haven't thought about that. Your call.

**Q30.** Do you expect to add more member or trip fields later (such as meeting point, difficulty, cost or emergency contact), and should the API accept and return unknown extra fields?

**A.** I haven't thought about that. Your call.

**Q31.** Is the waiting-list rule strictly first-come-first-served, or might you later want priority for certain members, limits per member, or a cap on waiting list length?

**A.** First come, first served. That's how it should be, and plain to see. I haven't thought about priorities or caps. Your call.

**Q32.** Might the set of emailed events grow, such as new notification types or other channels like SMS?

**A.** I haven't thought about that. Your call.

**Q33.** Should email text be easily editable by non-developers (templates in files under DATA_DIR), or is keeping it in code fine?

**A.** Yes, editable without touching code, because the secretary will want to reword them. But put them in a `templates/` folder beside `server.py`, one file per kind of mail, not under DATA_DIR.

**Q34.** Should organisers be able to see or export full signup history, or is only the current going and waiting state needed?

**A.** An organiser can take everything out as one JSON file with `GET /export`, and a new server can start from it using `IMPORT_FILE`. The club must be able to leave.

**Q35.** Do you want a log of the server's actions (emails sent, signups, errors) kept under DATA_DIR, and how much history should be retained?

**A.** I haven't thought about that. Your call.

**Q36.** Can an organiser make another member an organiser or demote one (via PATCH /members/{id}), and may an organiser deactivate themselves? Should the last active organiser, including the first one from ORGANISER_EMAIL, be protected from removal or demotion so the club can never be locked out? I plan to allow promoting and to refuse removing or demoting the last active organiser.

**A.** I haven't thought about that. Your call.

**Q37.** When someone on the waiting list is promoted into a place, what should the email say? Should members also get a confirmation email when they sign up or join the waiting list? I plan a short email for each, and the promotion email says clearly 'you now have a place' and how to drop out.

**A.** I haven't thought about the wording or about confirmation emails. Your call.

**Q38.** Q1 says promotion from the waiting list is automatic with no confirmation, yet Q15 mentions an 'offered' state. Should 'offered' ever occur, or can I drop it and use only going, waiting and none?

**A.** Don't drop it. Moving up is automatic until the last 24 hours before a trip. Inside that window a freed place isn't given to anyone: everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before may never see it, and the seat goes empty.

**Q39.** If an organiser changes a trip's time or title, should going and waiting members be emailed? Should the reminder move to the new time, and if a reminder was already sent, should it be sent again for the new time or only once per person per trip? Should reminders for trips that have been cancelled or have already started, including after the server was down for days, be skipped rather than sent late? I plan to email members, move the reminder, send it right away once if the new time has already passed but the trip has not started, and skip it otherwise.

**A.** I haven't thought about that. Your call.

**Q40.** What is 'club time' for the 09:00 reminder: a fixed timezone (e.g. Europe/London with daylight saving) or UTC? Should it be a `timezone` setting in config.json? Where should config.json live (beside server.py?), and if it is missing or invalid should the server fall back to defaults (2 days, 09:00) with a logged warning rather than refusing to start?

**A.** The club's own time zone, set once, used in everything sent and shown, so '9:00' means 9:00. It's `timezone` in `DATA_DIR/config.json`, an IANA name, `Europe/London` if absent, and any key that's left out takes its default. A broken config or an unknown time zone must not fall back quietly: the server prints one plain line and exits with a non-zero status.

**Q41.** When a member is switched off, should their name and phone stay visible to organisers on past trips (as you said history is kept), and be hidden from other members' going lists? Should they be unable to log in and stop receiving email, and may their email be reused by a new member later? I plan to keep their details for organisers only.

**A.** Past trips still show them, because the club wants its trip history, and they can't log in any more. I haven't thought about the rest. Your call.

**Q42.** Should the login email be the only secret, with the login link token a long random value stored hashed on disk? May I limit failed POST /login attempts per client (rolling hour window, count surviving a restart) to slow down guessing? I plan to do all of this.

**A.** How you store the token is up to you. I haven't thought about limiting failed logins. Your call.

**Q43.** Should failed emails be retried automatically (e.g. every 5 minutes until sent), and also be listed at GET /mail/failures for an organiser until sent, or only listed for an organiser to deal with?

**A.** The failed mail is kept and organisers can list it at `GET /mail/failures`. I haven't thought about retrying. Your call.

**Q44.** After a trip is cancelled, should sign-ups be refused with a plain message and dropping out still return 200? Should a trip need at least 1 place (whole number) and a start time in the future when created, with editing places to 0 refused? I plan to do all of this.

**A.** I haven't thought about that. Your call.

**Q45.** When an organiser signs someone up for a full trip, should that person go on the waiting list like anyone else, or should the organiser be able to force a place? I plan the waiting list like anyone else.

**A.** The waiting list, like anyone else. First come, first served.

**Q46.** Does GET /export (every member's email, phone and full signup history) require an organiser session, and should it omit login tokens and session secrets so an imported server makes everyone request a fresh login link? I plan to omit them.

**A.** Yes, `GET /export` is for organisers only. I haven't thought about leaving out the login tokens. Your call.

**Q47.** What is `guest_name` for: does a guest take a place of their own, and should it show in the going list? I plan one place for the member plus a label shown only to organisers; tell me if guests need extra places.

**A.** No, the guest takes a place of their own. A member can bring one named guest per trip, so a booking with `guest_name` counts 2 in `places_taken`. In an organiser's `going` and `waiting` lists the entry carries `guest_name`.

**Q48.** Should members be able to see their own name, email and phone, for example via a read-only GET /me, with only organisers able to change member details?

**A.** I haven't thought about that. Your call.

**Q49.** Storage and housekeeping: is it fine to store data as files under DATA_DIR written atomically (write then rename), with a daily snapshot copy there for the volunteer to back up? Is it fine to keep outbox files, trips and history indefinitely with no automatic cleanup for about 200 members, while silently purging expired login tokens and sessions? May I write a rotated log file (signups, emails, errors, no login tokens) under DATA_DIR/logs, kept about 90 days?

**A.** How you store it is up to you. I haven't thought about cleanup or a log file. Your call.

**Q50.** Startup rules: if IMPORT_FILE is set but DATA_DIR already holds data, should the server refuse to start, ignore the import, or overwrite? If the import file is malformed, should it refuse to start with a clear message? If ORGANISER_EMAIL is not set and no organiser exists yet, should it refuse to start with a clear error?

**A.** A bad `IMPORT_FILE` means refuse to start: print one plain line and exit non-zero. I haven't thought about an import into a `DATA_DIR` that already has data, or about a missing `ORGANISER_EMAIL`. Your call.
