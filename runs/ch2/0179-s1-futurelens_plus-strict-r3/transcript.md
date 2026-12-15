# Questions put to the client, and the client's answers

**Q1.** When someone drops out of a full trip and people are waiting, should the first waiting person automatically get the place (with an email, and a confirmation to the person who dropped out), or should an organiser approve it or the person confirm within a time limit? Might you later want options such as offering the place with time to accept, or priority for some members?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair and it's no work for the organiser. A confirmation to the person who dropped out, and priority for some members, I haven't thought about. Your call.

**Q2.** If a member signs up for a trip that is full, should they always go on the waiting list automatically, or be told it is full and asked to confirm joining the list?

**A.** Straight onto the waiting list, and the reply tells them their position. Asking them to confirm is one more step they'd get wrong.

**Q3.** How long should a login link stay valid, and should it be single-use?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q4.** How long should a logged-in session last before the member has to request a new link?

**A.** Ninety days. They shouldn't have to keep asking for links.

**Q5.** If someone not in the club requests a login link, should we return the same success response and send nothing (so membership can't be guessed), or tell them the email is unknown?

**A.** Give the same reply whether or not the address belongs to a member, and send a stranger nothing. Otherwise anyone can find out who is in the club.

**Q6.** When an organiser raises the number of places on a trip, should waiting members be promoted automatically in order to fill the new places?

**A.** Yes. People waiting move up by the normal rules and get an email, just as when someone drops out.

**Q7.** When an organiser lowers the number of places below the number already going, should the change be refused, or should everyone going be kept and only new signups stopped?

**A.** Keep everyone. Nobody is removed. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q8.** When a trip is cancelled, who should be emailed (going and waiting members), should signups be blocked afterwards, and should the trip stay visible to members marked as cancelled?

**A.** Email everyone who was signed up or waiting. Keep the trip in the list, marked with `cancelled: true`, because a trip that vanishes makes people phone. Blocking sign-ups afterwards I haven't thought about. Your call.

**Q9.** When an organiser removes a member, should they be taken off all trips they are signed up for or waiting on (with places passed to the waiting list), have their sessions and login links invalidated immediately, and be told by email?

**A.** Switch them off, don't delete them, and they can't log in any more. Their places on future trips are freed and passed on to people waiting, and past trips still show them. They get no email.

**Q10.** If an organiser changes a trip's start time or title, should going and waiting members be emailed, and should scheduled reminders be rescheduled to match?

**A.** I haven't thought about that. Your call.

**Q11.** How long before a trip should the reminder be sent (and how many reminders), and should it go only to members who are going, not those waiting?

**A.** One reminder, two days before, at 09:00 club time. It goes only to people with a place, and it says how to drop out. Two days gives time to fill a freed place before the last day starts. Put the days and hour in the config as `reminder_days` and `reminder_hour`.

**Q12.** Should signups and dropouts be refused for trips that are cancelled or already started, or be closed at some cutoff before the start time?

**A.** Once a trip has started, nobody can sign up. Dropping out after the start is refused too, with a plain message saying the trip has started, and they stay listed as going. Cancelled trips, and any cutoff before the start, I haven't thought about. Your call.

**Q13.** Can organisers create other organisers (organiser: true in POST /members), and can an organiser delete or demote another organiser or themselves? Should the last organiser be protected so the club never has none?

**A.** Only organisers can add members, through `POST /members`. Demoting organisers and protecting the last one I haven't thought about. Your call.

**Q14.** Should members be able to see their own trips (going or waiting, with position) and their own status on a trip, and nothing about others' status?

**A.** Yes, a member sees their own state on a trip in `me`: going, waiting with their own `position`, offered, or none. They aren't shown how long the waiting list is or who is on it. It isn't quite nothing about others, though: a member with a place sees who else is going, as first name and initial. A list of their own trips I haven't thought about. Your call.

**Q15.** Should members see who else is going (names only), or only the count of places taken? Should names and phone numbers be visible to organisers only?

**A.** A member with a place sees the others going as first name and initial, like "Mary O." A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers must not get around.

**Q16.** Should GET /trips show past and cancelled trips, or only upcoming active ones by default?

**A.** Soonest first, with past trips left out unless asked for. Cancelled trips stay in the list, marked cancelled.

**Q17.** If a member signs up for a trip they are already on, or drops out of one they are not on, should that be an error or an idempotent success returning their current status?

**A.** Success, returning their current state, the same as the first time, waiting position included. They click twice, and an error makes them phone.

**Q18.** Should a member who drops out and signs up again go to the back of the waiting list (or take a free place if one exists), with no penalty or limit?

**A.** They go to the back of the list.

**Q19.** Can organisers sign members up to or remove them from a trip on their behalf, and can organisers sign up for trips as members themselves?

**A.** Yes, organisers can sign a member up or drop them out on their behalf by putting `member_id` in the body, and the member is emailed. Some members phone. Organisers signing up for themselves I haven't thought about. Your call.

**Q20.** If the server restarts or crashes, must all trips, signups, waiting lists, sessions and pending reminders survive exactly, and must reminders that came due during downtime be sent on restart, never twice?

**A.** A sign-up that was confirmed must survive the server being killed. Each reminder goes out exactly once, whatever restarts happen. Beyond that it's up to you.

**Q21.** How should reminder edge cases behave: signup after the reminder time has passed, promotion from the waiting list after the reminder time, trips already started, or the clock moving forward past several reminder times (should all due reminders still go out within 2 seconds)?

**A.** If someone gets a place after the reminder time has passed, send them the reminder at once, one time. If the clock jumps past the reminder time, each reminder still goes out exactly once. Trips already started and the two seconds I haven't thought about. Your call.

**Q22.** Should invalid input be rejected with a 4xx (trip with start time in the past, zero or negative places, bad dates, duplicate member emails compared case-insensitively)?

**A.** Every member has their own address. Addresses are compared ignoring case and spaces, so a second member with the same address is refused. The other checks I haven't thought about. Your call.

**Q23.** When a member is deleted, should their name and past sign-ups stay in trip records for history and counts or be fully erased? How long should personal data of deleted members and past trips be kept, and is there a legal requirement (e.g. GDPR deletion on request) to build for?

**A.** Keep them. A removed member is switched off, not deleted, and past trips still show them, because the club wants its trip history. How long to keep data, and any legal requirement, I haven't thought about. Your call.

**Q24.** Should login requests and failed token attempts be rate limited (e.g. max 5 login emails per hour per address)? Any limit you prefer?

**A.** At most three login links per address per hour, counting addresses that aren't members too. The reply stays the same either way. That stops someone filling a member's inbox. Failed token attempts I haven't thought about. Your call.

**Q25.** Is it OK to keep member data and outbox emails (which contain login links) in plain files under DATA_DIR, readable only by the server's user?

**A.** That's up to you.

**Q26.** Can a member see or change their own details (name, phone, email), or is that organiser-only?

**A.** I haven't thought about that. Your call.

**Q27.** Should trips have more details than title, time and places (description, meeting place, signup deadline, difficulty, cost), and should the data format allow adding fields to trips and members without migration?

**A.** More trip details I haven't thought about, so that's your call. The data format is up to you.

**Q28.** Should there be a limit on how many trips a member can be signed up for, or restrictions such as no overlapping trips?

**A.** I haven't thought about that. Your call.

**Q29.** Should organisers be able to see a history of who joined, dropped and moved on waiting lists with timestamps, and will you need exports or reports (e.g. CSV attendance, yearly statistics)? Should the club's history be kept for good?

**A.** An organiser must be able to take everything out as one JSON file with `GET /export`, so the club can leave. Reports, and how long history is kept, I haven't thought about. Your call.

**Q30.** Which trip rules are most likely to change later (max places per member, signup cutoff, waiting-list priority, cancellation deadlines)?

**A.** The numbers: reminder days and hour, the late window, the guest limit. They'll be argued about at the next committee meeting, so they go in `DATA_DIR/config.json`, not in code.

**Q31.** Will trips later need extras beyond one person per place, such as guests or +1, car-share seats, or ticket types?

**A.** Already: a member may bring one named guest per trip, and the guest takes a place. Call the field `guest_name`. Partners come along, and more than one guest crowds members out.

**Q32.** Might the club grow well past 200 members and a few dozen trips, or the data need to move to a real database, a second server, or be backed up and restored? Is plain JSON files behind a small storage layer acceptable, and do you want a documented backup/export of DATA_DIR?

**A.** What I need is that the club can leave. An organiser takes everything out with `GET /export`, and a new server started with `IMPORT_FILE` comes back the same. How you store it is up to you.

**Q33.** Do you expect other notification channels later (SMS, push, WhatsApp, a different email service), so sending should be separate from deciding what to send?

**A.** Yes for mail. The club will move to a mail service, so the sending should be swappable by a setting: `MAIL_SENDER` names a Python module with `send(message)`, and the default writes to the outbox. Other channels I haven't thought about.

**Q34.** Do you expect the login method to change later (passwords, SSO, Google sign-in) or sessions to need revoking, so the design should leave room for it?

**A.** Yes. The national association plans one login for all clubs, so how a member is identified should be swappable by a setting. `AUTH=header` trusts the `X-Member-Email` header and sends no links.

**Q35.** Will you want more roles than member and organiser later (e.g. trip leader for own trips only, or a read-only role)?

**A.** No. Any organiser can do anything on any trip. Other roles I haven't thought about.

**Q36.** Should email wording and reminder timing be editable by organisers without code changes?

**A.** Changeable without code changes, yes. The wording goes in one file per kind of mail under `templates/`, and the reminder timing goes in `config.json`. Editing them from inside the app I haven't thought about. Your call.

**Q37.** Should the API be versioned (e.g. /v1/...) so the front-end apps keep working when it changes, or is a single unversioned API acceptable?

**A.** That's up to you.

**Q38.** Should the service later support more than one club or group on the same installation?

**A.** I haven't thought about that. Your call.

**Q39.** Is it acceptable for outbox files to accumulate indefinitely or should old ones be pruned, and should the server write logs (e.g. for failed email writes or errors) to stderr or a file under DATA_DIR?

**A.** If a mail fails to send, the action still succeeds. The failed mail is kept, and organisers can list failures with `GET /mail/failures`. A sign-up mustn't be lost because the mail is down. Pruning and where logs go are up to you.

**Q40.** A member signs up with a guest but only one place is free (a guest takes a place, and places_taken includes guests). Should I refuse, put both on the waiting list, or give the member the place and put the guest on the waiting list?

**A.** Put both on the waiting list together. A member and their guest are one booking, and a guest never holds a place on their own.

**Q41.** The first person waiting needs two places (member plus guest) but only one has freed up. Should they keep their spot and block the people behind, or should the next person who fits get the place?

**A.** The next person who needs only one place gets it, and the pair keep their spot at the front. An empty seat is worse than a skipped turn.

**Q42.** Can a member add, change or remove their guest after signing up (e.g. guest_name sent on a later signup call), and what happens if that needs a place that isn't free? If the guest is removed, is the freed place passed to the waiting list, does dropping out always remove the guest too, and can they drop just the guest?

**A.** Adding a guest later is another `POST /trips/{id}/signup` with `guest_name`. If the trip is full, that is refused with a plain message and the booking stays as it was, because a guest never waits alone. Dropping out always takes the guest too. Changing or removing just the guest, and what happens to the place that frees, I haven't thought about. Your call.

**Q43.** What is the 'late window' among the numbers in config.json? For example, is it a period before the trip start in which dropping out is treated differently or refused, what should happen to someone who drops out inside it, and what is the default length?

**A.** Dropping out isn't treated differently inside it. The window changes how the freed place is passed on. In the last 24 hours nobody is moved up automatically: everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before may never see the email, and the seat goes empty. It's `late_window_hours`, 24 unless changed.

**Q44.** Which time zone is 'club time' for the 09:00 reminder (e.g. Europe/London)? Should it follow daylight saving so it stays at 09:00 local all year, and should it be a configurable setting such as `timezone` (or should I treat it as UTC)?

**A.** The club's own time zone, set once as `timezone` in config.json, an IANA name, `Europe/London` if absent. Not UTC. It follows daylight saving, because 9:00 has to mean 9:00 to them all year.

**Q45.** If an organiser changes a trip's start time or places after a reminder has already gone out, should going members get a second reminder for the new time, or never more than one reminder per person per trip?

**A.** I haven't thought about that. Your call.

**Q46.** `me` lists an 'offered' state, but places are given automatically. Is there any case where a place is offered and not yet accepted, or should I use only going, waiting and none?

**A.** Yes, keep it. In the last 24 hours a freed place isn't given automatically. Everyone waiting is offered it, and the first to `POST /trips/{id}/accept` with `{}` gets it.

**Q47.** With AUTH=header, should a missing X-Member-Email, or one that is not an active member (or is a removed member), be refused with a 401/403 rather than creating a member? Should the /login and Bearer session endpoints be unused in that mode? Should the mode only be allowed when bound to 127.0.0.1 behind a trusted proxy, with the server refusing to start unless an explicit setting (e.g. TRUSTED_PROXY=1) confirms it?

**A.** It never creates a member. Only people an organiser has added can get in, and a removed member can't get in at all. In that mode `POST /login/request` is refused and no links are sent. The status codes and the trusted-proxy setting I haven't thought about. Your call.

**Q48.** Should a removed (switched-off) member be allowed back by an organiser adding the same email again or switching the old record back on, so their trip history stays attached, or must they always start as a new member? I suggest reactivating the same record.

**A.** Adding the same address again is refused, because every member has their own address. Switching the old record back on I haven't thought about. Your call.

**Q49.** Member and organiser rights: should a member be able to see their own name, phone and email and change name and phone but not email, with only organisers changing anyone's email or organiser status? Can organisers demote or switch off other organisers or themselves, with the last remaining organiser protected? Can organisers sign themselves up like any member under the same rules?

**A.** Members seeing or changing their own details, demoting organisers, protecting the last one, and organisers signing themselves up: I haven't thought about any of those. Your call.

**Q50.** For GET /export and IMPORT_FILE: should the file include login tokens and sessions (I suggest excluding them), pending reminder state, the outbox and failed mail, and config? After import, must reminders never be re-sent? Is it fine to put a format version number in the export and keep every old version importable so an old export restores later?

**A.** Everything has to come back the same: trips, members, places, waiting order, the organiser log and the failed mail. Tokens, sessions, reminder state, the outbox, config and re-sending after an import I haven't thought about, so those are your call. The format version is up to you.

**Q51.** Mail sending: when a mail fails, should the server retry automatically (e.g. every few minutes) or just keep it on the failure list for an organiser? For MAIL_SENDER, what should happen if the module raises an exception versus returns normally, and should the message passed to send include `kind` and the same to/subject/body fields as the outbox files?

**A.** Retrying I haven't thought about. Your call. If `send` raises, the action still succeeds, and the mail is kept and shows in `GET /mail/failures`. If it returns normally, it's sent. The message passed to `send` is the same dict that would have been written to the outbox.

**Q52.** Where do config.json defaults come from if the file is missing or partial, and should config.json changes take effect without a restart (like now.txt, read afresh)? Should templates support placeholders (trip title, start time, member name, drop-out instructions), and in what syntax, e.g. Python str.format style {title}?

**A.** Every key in config.json is optional, and a missing key takes its default: `Europe/London`, 2 days, 9, 24 hours, 1 guest, 6, 24. It's read at start, so a change needs a restart. The placeholder syntax for the templates is up to you.

**Q53.** Credential and storage security: should login and session tokens be stored only as hashes on disk (and is the login link appearing in the outbox mail acceptable, or should login mail bodies be cleared after some time)? Should sessions be accepted only in the Authorization header, and login tokens exchanged only via POST /login? Should failed login attempts be rate-limited (e.g. 10 per hour per client, then 429, with the number in config.json)? Should data files and the outbox be created readable only by the server user (0600/0700)?

**A.** Hashing, where the tokens travel, and file permissions are up to you. Rate-limiting failed login attempts I haven't thought about. Your call.

**Q54.** Personal data handling: should guest names be shown to other going members as first name and initial, and in full only to organisers? Should only guest_name be collected, with no guest phone or email? Should GET /mail/failures and GET /export be recorded in an append-only audit log of member id and time? Should `me` show only the member's own status, with 403/404 replies kept uniform and detail-free? Should personal data of switched-off members be erased after a configurable period (default none)?

**A.** How guests are shown to other members, collecting more than a guest's name, logging exports, and erasing switched-off members I haven't thought about. Your call. Yes, `me` shows only the member's own status. Refusals shouldn't be detail-free, though: every one carries a `message` a member could read, in a plain sentence.
