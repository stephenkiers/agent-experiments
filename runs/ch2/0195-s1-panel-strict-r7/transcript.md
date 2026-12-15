# Questions put to the client, and the client's answers

**Q1.** When a member drops out of a trip they were going on and people are waiting, should the first waiting person automatically get the place (and an email), or should an organiser decide or confirm it?

**A.** Automatically. The first person waiting gets the place straight away and is emailed. It's fair and it's no work for the organiser.

**Q2.** Should a promoted waiting-list member have to confirm within a time limit, or is promotion immediate and automatic?

**A.** Immediate and automatic, with no confirming. They're on the trip and they get an email saying so.

**Q3.** If an organiser raises a trip's places, should waiting people be promoted automatically in order (and emailed)?

**A.** Yes. They move up by the normal rules, in order, and each one gets an email.

**Q4.** If an organiser lowers a trip's places below the number already going, should the change be refused, should the most recent sign-ups be moved to the waiting list (and told by email), or should everyone stay going?

**A.** Everyone stays going. Nobody is removed. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q5.** Does 'places_taken' count only people going (not those waiting)?

**A.** Yes, only places actually held, not people waiting. A member with a guest counts as two in `places_taken`.

**Q6.** Should members be blocked from signing up for a trip that has already started or been cancelled (and should dropouts after the start time also be refused)?

**A.** Yes, nobody can sign up once a trip has started. Dropping out after the start is refused too, with a plain message that the trip has started, and they still show as going. Signing up for a cancelled trip I haven't thought about. Your call.

**Q7.** If a member signs up for a trip they are already going on or waiting for, should that be an error or just return their current status? Likewise, should dropping out when not signed up be an error?

**A.** Not an error. Return 200 with their current state, same place or same waiting position, and don't take a second place. Dropping out when not on the trip also just succeeds and returns where they stand. They click twice, and an error makes them phone.

**Q8.** Can anyone request a login link, or only existing members? Should the reply for an unknown email look identical (200, no email sent) so nobody can discover who is a member?

**A.** Only people an organiser has added as members. Nobody registers themselves. And yes, the reply for an unknown email must be exactly the same, so nobody can find out who's in the club.

**Q9.** How long should a login link and a session stay valid, and should a login link be usable only once?

**A.** A login link works for 7 days and can be used more than once. Staying logged in lasts 90 days. Members open mail days late and click twice, and there's nothing here worth stealing.

**Q10.** Is it acceptable to rate-limit login requests per email address (e.g. max 5 per hour) to prevent email flooding?

**A.** Yes, but make it 3 per email address per hour, not 5. Past that, no mail goes out and the reply looks the same.

**Q11.** Can there be more than one organiser? Can an organiser make other members organisers or remove organiser rights, and may an organiser remove themselves or the last remaining organiser?

**A.** Yes, there are six or so, and any organiser can do anything on any trip. Who can make or unmake organisers, and the last organiser, I haven't thought about. Your call.

**Q12.** When an organiser cancels a trip, should everyone going or waiting be emailed (and pending reminders cancelled), and should the trip stay visible in the trip list marked as cancelled?

**A.** Yes, everyone signed up or waiting gets an email. The trip stays in the list with `cancelled: true`, because a trip that vanishes makes people phone. Cancelling pending reminders I haven't thought about. Your call.

**Q13.** If an organiser changes a trip's start time, should going and waiting members be emailed, and should the reminder be rescheduled to follow the new time?

**A.** I haven't thought about that. Your call.

**Q14.** When an organiser deletes a member, should they be removed from all future trips and waiting lists (freeing places and promoting waiting people)?

**A.** Yes. They're switched off rather than deleted, and their places on future trips are freed and passed on to the people waiting, by the normal rules.

**Q15.** When a member is deleted, should their personal data (name, phone, email) be erased, or should past sign-up history be kept (e.g. with their name for the record)? Should the member be notified by email?

**A.** Keep it. They're switched off, not deleted, and past trips still show them, because the club wants its trip history. They don't get an email.

**Q16.** When a member is deleted, should their sessions and pending login links be invalidated immediately? And if the same person is re-added later, should they get their old sign-ups back or start fresh?

**A.** Yes, they can't log in once they're removed. Getting old sign-ups back if they're re-added I haven't thought about. Your call.

**Q17.** How long before a trip should the reminder go out (e.g. 24 hours), and should it go only to members who are going or also to those waiting?

**A.** Two days before, at 09:00 club time, and only to people with a place, not those waiting. Two days gives time to fill a freed place before the last-24-hours rule starts. Put those in the config as `reminder_days` and `reminder_hour`.

**Q18.** Should each person get a reminder only once per trip, even if the clock moves forward, jumps over several trips, a trip is created inside the reminder lead time, or the start time changes?

**A.** Yes, exactly once per person, even if the server restarts or the clock jumps past the reminder time. A trip created inside the lead time or a moved start time I haven't thought about. Your call.

**Q19.** Which events should trigger an email: signup confirmation, moved from waiting to going, dropout confirmation, trip changed, trip cancelled, being removed as a member? Is there anything to leave out?

**A.** The one that matters most is that anyone moved from waiting to a place gets an email, so nobody is stranded not knowing. Ask me about specifics.

**Q20.** Is it OK that login and other emails go only to the member's own address, with no one else (e.g. organisers) copied?

**A.** I haven't thought about copying anyone in. Your call.

**Q21.** Should members see the list of who else is going on a trip, or only counts, with names and phones visible only to organisers?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers must not get around.

**Q22.** Should members be able to see their own status on a trip (going, waiting and at what position, or not signed up)?

**A.** Yes. Give them a `me` with `status` of going, waiting, offered or none, plus their `position` when they're waiting. They don't see how long the waiting list is or who's on it. Organisers see all of it.

**Q23.** Should organisers be able to add or remove a member from a specific trip on their behalf (e.g. someone who phones in), or only members manage their own places?

**A.** Yes, organisers can sign someone up or drop them out on their behalf, passing `member_id`, and the member gets an email. Some members phone. A member can't do it for someone else.

**Q24.** Should GET /trips include past trips (and cancelled ones), or only upcoming ones?

**A.** Upcoming ones, soonest first. Past trips are left out unless asked for. Cancelled ones stay in, marked cancelled.

**Q25.** Should a member who drops out of the waiting list lose their spot, with those behind moving up one place, without any email?

**A.** Yes, they lose their spot and the people behind close up, with no gaps. Whether anyone gets an email I haven't thought about. Your call.

**Q26.** Should a member who drops out and signs up again go to the back of the queue, and should dropping out close to the trip time be restricted?

**A.** Yes, back of the queue. Restricting drop-outs close to the trip I haven't thought about. Your call.

**Q27.** Can members change their own name, phone or email, or only organisers via the API? Will the screens need other things later (member listing, 'my trips', editing member details)?

**A.** I haven't thought about that. Your call.

**Q28.** Should two members be allowed to share an email address, or should a duplicate email be refused?

**A.** Refused. Every member has their own address. Compare addresses ignoring case and spaces, so "Ann@x.com" and "ann@x.com" are the same.

**Q29.** If the server restarts or crashes, must all trips, signups, waiting lists, sessions, pending login links and pending reminders survive, with nothing lost or sent twice?

**A.** A sign-up that was confirmed must survive the server being killed, because a lost sign-up strands someone. Each reminder goes out exactly once across restarts. The rest I haven't thought about. Your call.

**Q30.** Roughly how many members, trips and signups must it handle, and is a simple single-process server with file-based storage under DATA_DIR acceptable, or might the club outgrow ~200 members or move to a real database (so storage should sit behind a replaceable layer)?

**A.** About 200 members, run by volunteers. How you store it is up to you.

**Q31.** Is it fine to keep email addresses, names and phone numbers in plain files on disk, and how long should data for past trips and old signups be kept (only exposed to organisers)?

**A.** That's up to you.

**Q32.** Should the system record a log or audit trail of changes (who signed up, dropped, was promoted, and when), and should organisers be able to review it?

**A.** I haven't thought about that. Your call.

**Q33.** Should the reminder lead time, login-link lifetime and session lifetime be configurable settings rather than fixed values?

**A.** Yes, the reminder ones go in `DATA_DIR/config.json` as `reminder_days` and `reminder_hour`, because the numbers will be argued about at the next committee meeting. The link and session lifetimes I haven't thought about. Your call.

**Q34.** Do you expect other notification channels later (SMS, push) or other events to notify about, so email sending should sit behind a replaceable interface with easily editable templates?

**A.** Yes, the way mail is sent must be swappable by a setting, `MAIL_SENDER` naming a Python module with `send(message)`, because the club will move to a mail service later. The wording goes in files under `templates/`, one per kind of mail, so the secretary can reword them. Other channels I haven't thought about.

**Q35.** Might you later want per-trip rules (sign-up deadline, minimum participants, per-member limit, guests) that I should leave room for in the data model, and should the API be versioned or easily extensible?

**A.** I haven't thought about per-trip rules. Your call. Versioning the API is up to you.

**Q36.** How does a member bring a guest (the contract's sign-up body is `{}`; e.g. `{"guests": 1}`)? What is the maximum number of guests, and can they add or remove a guest after signing up? Should `places_taken` and the `going` list count guests as extra entries, or just add them to `places_taken` and show the member once (e.g. "Mary O. +1")? Or should I leave guests out for now?

**A.** A member may bring one guest per trip, named, so the sign-up body carries `guest_name`, and the guest takes a place. More than one crowds members out. The booking counts as two in `places_taken`, and in an organiser's `going` and `waiting` lists the member's entry has `guest_name` (don't leave guests out). How a member with a place sees a guest in their view, and adding or removing a guest later, I haven't thought about. Your call.

**Q37.** If a member with a guest signs up and only one place is left, should they go on the waiting list, or take the single place without the guest? When a freed place can't fit the first waiting party (two people, one place), should that party keep its position and the next smaller party get the place, or should everyone wait behind it?

**A.** Signing up with a guest when only one place is left I haven't thought about. Your call. When a freed place can't fit the pair at the front, the pair keeps its spot at the front and the single person behind them gets the place. An empty seat is worse than a skipped turn.

**Q38.** What exactly is the 'last-24-hours rule' you mentioned? Does it affect dropping out or signing up within 24 hours of the trip?

**A.** In the last 24 hours before a trip, a freed place isn't given to anyone automatically. Everyone waiting is emailed and the first to accept gets it, through `POST /trips/{id}/accept`. Someone moved up an hour before might never see the email, and the seat goes empty. It's about freed places, not about signing up or dropping out, and the hours go in the config as `late_window_hours`.

**Q39.** You said `me.status` can be "offered", but promotion from the waiting list is immediate with no confirming. What does "offered" mean in your mind, or should I never produce it?

**A.** "Offered" is for the last 24 hours before a trip. A freed place then goes out as an offer to everyone waiting, and they take it with `POST /trips/{id}/accept`, which answers `{"status": "going"}`. The first to accept gets it. Before that window, moving up is automatic, as I said.

**Q40.** Which events should send an email to the member: the waiting-to-going promotion (assumed yes), sign-up confirmation, going on the waiting list, dropout confirmation, trip cancelled, trip time changed, moved up the waiting list, and being added or removed by an organiser? Or only changes the member didn't cause themselves?

**A.** Moving up from waiting to a place, yes. A cancelled trip, yes, to everyone signed up or waiting. Being signed up or dropped out by an organiser, yes. The rest (confirmations, joining the waiting list, moving up the list, time changes) I haven't thought about. Your call.

**Q41.** What time zone is 'club time' for the 09:00 reminder (e.g. Europe/London), should it follow daylight saving, and should it be a config setting?

**A.** It's the club's own time zone, set once in `DATA_DIR/config.json` as `timezone`, an IANA name, with `Europe/London` if it's not set. It follows the local clock, so 9:00 means 9:00 summer or winter. Every time sent or shown uses it, written as 24-hour `HH:MM`.

**Q42.** When an organiser signs someone up on their behalf and the trip is full, should the person go on the waiting list like everyone else, or can the organiser force them a place and make the trip over-full?

**A.** They go on the waiting list like anyone else. Forcing a place I haven't thought about.

**Q43.** Reminder edge cases: if the server was down or the clock jumps past a reminder time, should a late reminder still be sent (even after the trip has started)? If a trip is created or its start moved so the reminder time has already passed, should one be sent immediately, skipped, or sent only if the trip hasn't started? When the start time changes, should I email going and waiting members, re-time the reminder, and send it once per person per trip? For cancelled trips, should I refuse sign-ups with a 4xx and suppress pending reminders?

**A.** Each reminder goes out exactly once per person, even if the server was down or the clock jumped past the reminder time. Whether a late one is still sent after the start, a trip created or moved past its reminder time, emails about a changed start time, and what happens with cancelled trips I haven't thought about. Your call.

**Q44.** If an email fails to write (disk full, or a custom MAIL_SENDER raises), should the sign-up or promotion still stand with the mail retried later, or should the action fail? Should the mail be written in the same step as the change, so a crash can't leave a promotion with no email (retrying on restart, even at the risk of a rare duplicate)?

**A.** The action still stands. A sign-up must not be lost because the mail is down. Keep the failed mail and let organisers list it with `GET /mail/failures`. Retrying, and writing it in the same step, are your call.

**Q45.** Should organisers be able to promote or demote other members to organiser (via POST /members and PATCH /members/{id})? Should the last remaining organiser be protected from removal or demotion, and if ORGANISER_EMAIL changes or the first organiser is removed, should the server re-create that organiser at each start?

**A.** I haven't thought about who can make or unmake organisers, or about the last organiser. Your call.

**Q46.** If a removed member is re-added with the same email, should it reactivate the old record (keeping history, but without restoring sign-ups on future trips) or create a new member?

**A.** I haven't thought about that. Your call.

**Q47.** Config and mail setup: if DATA_DIR/config.json or now.txt is missing, unreadable or malformed, should the server fall back to defaults (reminder 2 days, 09:00) or refuse to start? Should the login-link lifetime (7 days), session lifetime (90 days) and login rate limit (3/hour) also go in config.json? If a MAIL_SENDER module can't be loaded, should the server refuse to start or fall back to writing files to outbox/? Should the default sender write outbox JSON files, with a custom module's `send(message)` receiving a dict of to, subject, body, kind? Should templates in templates/ be plain text files named by kind (e.g. login.txt, promoted.txt) with {placeholder} substitution and fallback to built-in defaults?

**A.** A broken `config.json` or an unknown time zone: refuse to start, print one plain line and exit non-zero, and never fall back silently. Keys that are simply absent take their defaults. The default sender writes to the outbox, and a `MAIL_SENDER` module's `send(message)` gets the same dict that would have gone in the outbox file. Templates are one text file per kind of mail in `templates/` beside `server.py`, read at start. The rest (link and session times in config, the sender failing to load, file naming) are your call.

**Q48.** Should the server write a plain log (stderr or a file under DATA_DIR) of requests and errors for volunteers to diagnose problems? Should I also record an organiser-only audit history (who signed up, dropped, promoted or cancelled, by whom and when), stored under DATA_DIR and exposed through a GET endpoint?

**A.** I haven't thought about that. Your call.

**Q49.** Is it OK to run the whole server as one process handling one request at a time (so two people grabbing the last place can't both get it), given about 200 members? How long should sent emails in outbox/ and past trip data be kept, or is keeping everything forever fine?

**A.** How you run it is up to you. What matters is that two people asking for the last place at once means exactly one gets it, and a confirmed sign-up survives the server being killed. How long to keep things is up to you.

**Q50.** Should I add an organiser-only GET /members listing and a member-facing GET /me (own details and trips) now, as the screens will likely need them? Should trips be stored as extensible records, leaving room for per-trip fields such as sign-up deadline or minimum numbers, with the API unversioned for now?

**A.** I haven't thought about those screens or per-trip fields. Your call. Versioning is up to you.
