# Questions put to the client, and the client's answers

**Q1.** When a place frees up because a going member drops out of a full trip and people are waiting, should the first waiting person automatically get the place and an email, or should an organiser decide? Should the waiting person be able to decline?

**A.** The first person waiting gets it automatically and is emailed. Fair, and no work for the organiser. If they don't want it, they drop out like anyone else.

**Q2.** When an organiser raises a trip's places while people are waiting, should waiting members be promoted automatically in order and emailed?

**A.** Yes. They move up by the normal rules, in order, and each gets an email.

**Q3.** When an organiser lowers a trip's places below the number already going, what should happen: refuse the change, let everyone keep their place, or move the most recent sign-ups to the waiting list (with emails)? Who gets bumped?

**A.** Nobody is removed or bumped. Everyone keeps their place. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** When a member is removed (DELETE /members/{id}), should they be taken off all trips' going and waiting lists (promoting and emailing waiting people), and should they be emailed? Should past trips and records be kept or erased, and should their sessions and login links be revoked?

**A.** Switch them off, don't delete them. They can't log in any more, and their places on future trips are freed and passed on to whoever's waiting in the usual way. Past trips still show them, because the club wants its history. The removed member gets no email.

**Q5.** How long should a login link stay valid, and can it be used only once? How long should a session last, and should organisers be able to revoke sessions?

**A.** A link works for seven days and can be used more than once, and staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing. On organisers revoking sessions, I haven't thought about that. Your call.

**Q6.** For a login request with an email that isn't a member, should we silently return 200 and send nothing (so membership can't be guessed), or return an error?

**A.** Give exactly the same reply whether or not the address belongs to a member, so returning 200 and sending nothing is right. Otherwise anyone can find out who's in the club.

**Q7.** When an organiser cancels a trip, should everyone going or waiting get a cancellation email? Should later sign-ups, dropouts and reminders for it be refused or skipped, and should cancelling an already-cancelled trip be a harmless 200?

**A.** Yes, everyone signed up or waiting gets an email. The trip stays in the list with `cancelled: true` rather than vanishing, because a trip that vanishes makes people phone. On refusing later sign-ups or reminders, or repeat cancels, I haven't thought about that. Your call.

**Q8.** How long before a trip should the reminder go out (e.g. 24 hours), and who gets it: only those going, or also those waiting?

**A.** One reminder, two days before, at 09:00 club time, and only to people with a place. It should say how to drop out. Two days gives time to fill a freed place before the last 24 hours. The days and hour are `reminder_days` and `reminder_hour` in the config.

**Q9.** Should members be able to see who else is going (names only), or only the count? Should phone numbers and the full going/waiting lists be organiser-only? Should organisers see the lists for past trips too?

**A.** A member who has a place sees the others going as first name and initial, as a `going` list like `{"name": "Mary O."}`. Phone numbers and full names are for organisers only. A member without a place sees only how many are going. On organisers seeing past trips, I haven't thought about that. Your call.

**Q10.** Should members be refused signing up for trips that have already started or been cancelled? Is there a cutoff (e.g. a set time before the start) after which sign-up or dropout is refused, and what happens to requests after it?

**A.** Yes, nobody can sign up once a trip has started. There's no earlier cutoff. For cancelled trips, I haven't thought about that. Your call.

**Q11.** Should GET /trips include past and cancelled trips (with a status field), or only upcoming active ones?

**A.** Soonest first, and past trips are left out unless asked for. Cancelled ones stay in, marked cancelled.

**Q12.** Can organisers create other organisers (POST /members with organiser: true)? Can an organiser be removed, including themselves or the last organiser? Should organisers later be able to promote or demote members?

**A.** Only an organiser can add members, through `POST /members`. On making or removing organisers, I haven't thought about that. Your call.

**Q13.** Can an organiser also sign up for trips like a member?

**A.** I haven't thought about that. Your call.

**Q14.** If the server was down or the clock jumped past a reminder time, or a trip is created so that its reminder time is already past, should the reminder still be sent late exactly once (never twice, even after a restart), or skipped?

**A.** Send it late, exactly once, never twice, even across a restart or a clock jump. On a trip created after its reminder time, I haven't thought about that. Your call.

**Q15.** If an organiser changes a trip's start time, should a fresh reminder be scheduled for the new time even if one was already sent? Should going and waiting members be emailed about changes to start time or title?

**A.** I haven't thought about that. Your call.

**Q16.** If a member signs up for a trip they are already going to or waiting for (a double-submit or retry), should the call return their current status unchanged rather than an error or a second place? What should dropping out do for someone who isn't signed up?

**A.** Yes. It succeeds with a 200 and returns their current state, with the same place or the same waiting position. No error and no second place. Dropping out when they're not on the trip also just succeeds and returns where they stand. They click twice, and an error makes them phone.

**Q17.** Should a member who drops out and signs up again go to the back of the waiting list (or take a free place if there is one)? Is there any penalty for late dropouts close to the trip date?

**A.** They go to the back of the waiting list. If there's a free place, they get it like any sign-up. On penalties for late drop-outs, I haven't thought about that. Your call.

**Q18.** If a waiting member drops out, should the positions behind them shift up, and should anyone be emailed?

**A.** Yes, positions close up, with no gaps. On emailing anyone, I haven't thought about that. Your call.

**Q19.** Should members get confirmation emails for their own actions (signing up, joining the waiting list, dropping out)?

**A.** I haven't thought about that. Your call.

**Q20.** If a member requests several login links, should earlier unused links stay valid or be invalidated by the newest? Should login requests be rate limited per email, and what status should be returned when the limit is exceeded?

**A.** Yes, at most three login links per address per hour, and that counts addresses that aren't members too. Past the limit, no mail is sent, but the reply is exactly the same as usual. On whether older links stay valid, I haven't thought about that. Your call.

**Q21.** Should an organiser be able to add or remove a specific member to or from a trip on their behalf (e.g. someone without email access)? The contract doesn't list it, but it could be added.

**A.** Yes. Some members phone. The organiser's sign-up or drop-out call carries `member_id`, and the member is emailed. A member can't do that for someone else.

**Q22.** Can members edit their own name, phone or email, or only organisers? Is there a required phone number format?

**A.** I haven't thought about that. Your call.

**Q23.** Must member emails be unique, ignoring case and surrounding spaces? Should creating a member with an existing email (including a deleted one) be refused with 409?

**A.** Yes. Every member has their own address, compared ignoring case and spaces, and a second member with the same address is refused. The exact status code and the switched-off case are your call.

**Q24.** What are the valid limits for places (minimum and maximum; is 0 allowed) and for title? Must starts_at be in the future on create or change? Should all invalid input (malformed JSON or dates, non-integer places, missing title) get a 4xx JSON error and change nothing?

**A.** On the limits and the start-time rule, I haven't thought about that. Your call. Whatever gets refused, the reply needs a `message` in a full plain sentence a member could read, because the screens will show it as it is.

**Q25.** Should a missing, invalid or expired session get 401 and a non-organiser calling organiser endpoints get 403?

**A.** I haven't thought about that. Your call.

**Q26.** Is there a limit on how many future trips one member can be going to or waiting for, or any rule against overlapping trips?

**A.** I haven't thought about that. Your call.

**Q27.** Must all data (trips, members, sign-ups, waiting order, sessions, login tokens, pending reminders) survive a restart or crash intact? The plan is to persist everything under DATA_DIR, writing atomically after each change.

**A.** Yes. A sign-up that was confirmed must survive the server being killed, because a lost sign-up strands someone. How you store it is up to you.

**Q28.** If an email (promotion or other notification) can't be written, should the state change still stand with the email retried later, or should the whole operation roll back?

**A.** The action still stands. A sign-up must not be lost because mail is down. Keep the failed mail, and let organisers list the failures with `GET /mail/failures`.

**Q29.** Will another system pick up the outbox files and send them, and if so how does it mark them done? May old outbox files be cleaned up after some time or kept forever?

**A.** How mail is sent should be swappable by a setting, `MAIL_SENDER`, which names a Python module with `send(message)`. The default writes to the outbox, because the club will move to a mail service later. On cleaning up old files, I haven't thought about that. Your call.

**Q30.** Is the base URL in login links (https://club.example) fixed, or should it be configurable by an environment variable for different deployments?

**A.** I haven't thought about that. Your call.

**Q31.** Do you need an audit record of who did what (e.g. organiser changed places, cancelled a trip, removed a member), and for how long, or is only current state needed?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check. On how long to keep it, I haven't thought about that.

**Q32.** Are there privacy or data-retention rules to follow (e.g. deleting old trips, outbox emails or phone numbers after some period)?

**A.** I haven't thought about that. Your call.

**Q33.** Is a single running process enough (no multiple instances)? Should the server log to stdout only, or do you need log files or rotation?

**A.** That's up to you.

**Q34.** Do you expect new trip fields or notification types soon (e.g. cost, meeting point, SMS), so the storage format should be extensible and versioned?

**A.** That's up to you.

**Q35.** Do you want a simple backup or export of all data (e.g. copying DATA_DIR is enough), or any admin tool for it?

**A.** An organiser should be able to take everything out as one JSON file with `GET /export`, and a new server started with `IMPORT_FILE` should come up from it. The club must be able to leave.

**Q36.** Which time zone is 'club time' for the 09:00 reminder (for example Europe/London), and should it follow daylight saving?

**A.** The club's own time zone, set once as `timezone` in the config, with `Europe/London` if it's not set. It's a local time, so 9:00 means 9:00 on the clock in winter and summer alike, because everyone is in one place.

**Q37.** Can organisers sign up for trips as members themselves and take a place? When an organiser signs a member up for a trip that is already full, does the member go on the waiting list, or can the organiser force a place over the limit? Can organisers sign members up or drop them out of a trip that has already started?

**A.** Organisers signing up for themselves: I haven't thought about that. Your call. When an organiser signs someone up for a full trip, the member goes on the waiting list like any sign-up. Forcing a place over the limit I haven't thought about. Once a trip has started, nobody is signed up and nobody drops out, so it's refused with a plain message and the record still shows them as going.

**Q38.** When a trip is cancelled, should sign-ups, drop-outs and changes be refused with a plain-sentence 4xx message, and should a repeat cancel be a harmless 200?

**A.** I haven't thought about that. Your call.

**Q39.** If an organiser changes a trip's title or start time, should everyone going or waiting be emailed with what changed, and should a new reminder be scheduled for the new start time even if one was already sent?

**A.** I haven't thought about that. Your call.

**Q40.** If a trip is created or moved so that its reminder time (two days before, 09:00) has already passed, should the reminder be sent immediately once, or skipped? What if the trip has already started?

**A.** I haven't thought about that. Your call.

**Q41.** Should members get a confirmation email for their own sign-up, waiting-list join or drop-out, or only emails for things they did not do themselves (promotion, cancellation, organiser action)? Should a waiting member whose position moves up but who gets no place be emailed?

**A.** I haven't thought about either of those. Your call.

**Q42.** Can organisers make other members organisers or remove organiser rights, and may the last remaining organiser be removed (including themselves), or is the first organiser from ORGANISER_EMAIL the only one for now?

**A.** I haven't thought about that. Your call.

**Q43.** What should each role see on a trip? Should organisers always see the full going and waiting lists with phone numbers, including for past and cancelled trips? Should members see going names for past trips they attended? Should a member not on a trip see only the count, and should a waiting member see their own position but no names?

**A.** Organisers see all of it: full names, phone numbers, and the going and waiting lists. A member without a place sees only how many are going. A waiting member sees their own position in `me`, with `status` and `position`, but not how long the list is or who's on it. On past and cancelled trips, for organisers or members, I haven't thought about that. Your call.

**Q44.** If a member who was removed or switched off later rejoins with the same email, should their old record and history be reactivated, or should the email stay blocked or be refused as a duplicate?

**A.** I haven't thought about that. Your call.

**Q45.** Should members be able to see and edit their own name, phone and email, or is that organiser-only? Should organisers be able to list all members with names, emails and phones, and should members be unable to see that list?

**A.** Full names and phone numbers are for organisers only, so members don't get to see the member list. That's so phone numbers don't get around. On members editing their own details, I haven't thought about that. Your call.

**Q46.** Should an older login link stay valid when a member requests a new one, or should the newest invalidate earlier ones? When a member is switched off, should their login links and sessions stop working immediately, and should they be told nothing?

**A.** Whether older links stay valid I haven't thought about. Your call. A switched-off member can't log in any more, and they get no email about it.

**Q47.** What validation rules apply to trips? Should a trip be refused if its start time is in the past when created or changed? Is a number of places from 1 to 500 acceptable, or is there another maximum? Is there any rule against one member being signed up for overlapping trips?

**A.** I haven't thought about any of those. Your call.

**Q48.** Where should configuration live? Which base URL should login links use, and should it be an environment variable (e.g. BASE_URL)? Where do `reminder_days` and `reminder_hour` live (a config file in the repository, a file under DATA_DIR, or environment variables), and what are the file or variable names?

**A.** The club's values live in `DATA_DIR/config.json`, not in code, and `reminder_days` and `reminder_hour` go in there. That's because the numbers will be argued about at the next committee meeting. On the base URL for links, I haven't thought about that. Your call.

**Q49.** If the server is started with IMPORT_FILE but DATA_DIR already holds data, should it refuse to start, ignore the import, or overwrite the existing data?

**A.** I haven't thought about that. Your call.

**Q50.** How long should the audit log and old outbox/failed mail files be kept, and is it fine to keep them indefinitely?

**A.** I haven't thought about that. Your call.
