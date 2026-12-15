# Questions put to the client, and the client's answers

**Q1.** When a place opens up (someone drops out of a full trip), should the first person on the waiting list be promoted automatically and emailed, or should an organiser confirm it?

**A.** Automatically, and they're emailed. It's fair and it's no work for the organiser.

**Q2.** If an organiser raises a trip's places, should waiting people be promoted automatically, in order, to fill all the new places (several at once if needed)?

**A.** Yes. They move up by the normal rules, as many as fit, and each one gets an email.

**Q3.** If an organiser lowers a trip's places below the number already going, should the change be refused, or should the latest sign-ups be moved to the waiting list or removed?

**A.** Neither. Nobody is removed or moved. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** Roughly how many people sign up at the same moment when a popular trip opens (e.g. dozens at once)? The system must guarantee no overbooking.

**A.** I haven't thought about the numbers. What matters is that if two people ask for the last place at once, exactly one gets it. A sign-up that's been confirmed must still be there if the server is killed.

**Q5.** Can members sign up for trips that have already started, passed or been cancelled (I assume no), and should signup close at some point before the start?

**A.** Nobody can sign up for a trip that has started. I haven't thought about cancelled trips or closing sign-up earlier. Your call.

**Q6.** Should signing up twice, or dropping out when not signed up, be refused with an error or treated as a harmless repeat success? Can someone who dropped out rejoin, going to the back of the waiting list if the trip is full?

**A.** Treat it as a harmless repeat. Return 200 with their current state, same place and same position, and take no second place. They click twice, and an error makes them phone. Someone who dropped off the waiting list and signs up again goes to the back.

**Q7.** Can anyone request a login link, or only members an organiser has added? Can people sign themselves up as members, or only organisers via POST /members?

**A.** Only members an organiser has added. Nobody registers themselves, and `POST /members` is for organisers only. The club knows its members, and open sign-up invites strangers on to trips.

**Q8.** Should a login request for an unknown email reveal that it is unknown (404), or always answer identically without sending mail, so outsiders cannot discover who is a member?

**A.** Always the same reply, same status and same body, and no mail for an unknown address. Otherwise anyone can find out who's in the club.

**Q9.** How long should login links and sessions stay valid, and can a login link be used only once? (Proposal: single-use, 15 minutes, 30-day sessions ended on member deletion.)

**A.** No. A link works for 7 days and can be used more than once, and staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing.

**Q10.** Should login and email requests be rate-limited to prevent abuse, such as spamming a member's inbox with login emails (proposal: 5 login requests per email per hour)?

**A.** Yes, but 3 links per email address per hour, not 5. Count requests for addresses that aren't members too. The reply stays the same either way. It stops someone filling a member's inbox.

**Q11.** How long before a trip starts should the reminder be sent (e.g. 24 or 48 hours), and should it go only to people who are going, not those waiting?

**A.** Two days before, at 09:00 club time, and only to people with a place. It should say how to drop out. Two days leaves time to fill a freed place before the last 24 hours. Put the numbers in the config as `reminder_days` and `reminder_hour`.

**Q12.** If an organiser moves a trip's start time, should the reminder be rescheduled to the new time?

**A.** I haven't thought about that. Your call.

**Q13.** If the reminder moment has already passed when someone signs up or when a trip is created or moved (e.g. trip starts in 3 hours), should a reminder still be sent right away, or none?

**A.** If someone gets a place after the reminder time has passed, send them the reminder at once, one time.

**Q14.** Should a person promoted from the waiting list after the reminder was already sent get a reminder too, or just the promotion email?

**A.** They get the reminder too, sent straight away, once.

**Q15.** If the clock in now.txt jumps forward past several reminder times at once, or a trip's start has already passed, should we still send reminders for trips that have already started (I assume no)?

**A.** I haven't thought about that. Your call.

**Q16.** Which changes should trigger an email to a member: signup confirmed, put on waiting list, promoted, trip cancelled, trip time changed, places changed, removed from the club, anything else?

**A.** Whoever gets moved up off the waiting list must always be emailed. Ask me about specifics.

**Q17.** When a trip is cancelled or its start time changes, should everyone going or waiting be emailed (I propose yes)?

**A.** For a cancellation, yes: everyone signed up or waiting gets an email. A trip that just vanishes makes people phone. I haven't thought about time changes. Your call.

**Q18.** Should a cancelled trip still appear in GET /trips (marked cancelled) or disappear? Should GET /trips list past trips, or only upcoming ones?

**A.** It stays in the list, marked `"cancelled": true`. Past trips are left out unless someone asks for them, and the list runs soonest first.

**Q19.** When a member is deleted, should they be removed from all their trips (with waiting people promoted) and have their sessions revoked immediately?

**A.** They're switched off rather than deleted, so they can't log in. Their places on future trips are freed and passed on to whoever's waiting. They don't get an email about it.

**Q20.** When a member is deleted, should their personal data (name, phone, email) be erased entirely, or should their past history be kept?

**A.** Keep it. They're switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q21.** Can organisers create, promote or demote other organisers (e.g. POST /members with organiser true), and may the last organiser be deleted or demoted (I propose no)?

**A.** I haven't thought about that. Your call.

**Q22.** Can organisers also sign up for trips as members, and may an organiser sign up or remove other members (I propose organisers cannot act for others)?

**A.** No, organisers can act for others. Some members phone, so an organiser can sign a member up or drop them out with `member_id` in the body, and the member is emailed. A member doing it for someone else is refused. Whether organisers sign up themselves I haven't thought about. Your call.

**Q23.** Should ordinary members see who else is going (names, phones, emails), or only counts? I assume names and contact details are visible to organisers only.

**A.** A member who has a place sees the others going as first name and initial, like `{"name": "Mary O."}` in the `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers must not get around.

**Q24.** Should members see their own status (going / waiting / position) in GET /trips and GET /trips/{id}, and be able to see or change only their own signup?

**A.** Yes. Reading a trip, they get `me` with a `status` of going, waiting, offered or none, plus their `position` if waiting. They aren't shown how long the waiting list is or who's on it. A member can only change their own sign-up.

**Q25.** What limits apply to a trip's places (e.g. at least 1)? Should signups be refused for trips with invalid places such as 0?

**A.** I haven't thought about that. Your call.

**Q26.** When the server restarts or crashes, should it resume exactly where it left off (waiting lists, pending reminders, login tokens), and should a reminder never be sent twice even if it restarts around the reminder time?

**A.** Yes. A confirmed sign-up must survive the server being killed, and each reminder goes out exactly once, even across a restart or a clock jump.

**Q27.** Is it acceptable for emails (login links, reminders) to contain only the trip title and time, with no phone numbers or other members' details (I propose yes)?

**A.** I haven't thought about what goes in them beyond that. Your call, but phone numbers mustn't get around.

**Q28.** Is it fine to store login tokens and session IDs only as hashes on disk, with data files readable only by the server user (I propose yes)?

**A.** That's up to you.

**Q29.** Is it fine for the server to log requests without recording tokens, session IDs, emails or phone numbers (I propose yes)?

**A.** That's up to you.

**Q30.** Is there a need for logs, or a way for organisers to see emails that failed or were never sent?

**A.** Yes for failed mail. If sending fails, the action still goes through, the mail is kept, and organisers can list failures at `GET /mail/failures`. A sign-up mustn't be lost because the mail service is down.

**Q31.** Is it expected that the outbox could grow large over time, or should old entries be cleaned up or archived?

**A.** I haven't thought about that. Your call.

**Q32.** Do you need any backup or export of the data (e.g. a list of members and trips), or is the data folder the only copy and the volunteer will back it up?

**A.** Yes. An organiser can take everything out as one JSON file with `GET /export`. A new server started with `IMPORT_FILE` pointing at that file picks up exactly where it was. The club must be able to leave.

**Q33.** What time zone is "club time" for the 09:00 reminder (e.g. Europe/London with daylight saving, or UTC), and should it be a config value?

**A.** The club's own time zone, set once in `DATA_DIR/config.json` as `timezone`, an IANA name, with `Europe/London` if it's absent. Everyone is in one place, so 9:00 must mean 9:00 there.

**Q34.** What does the member status "offered" (in `me`) mean: is there a case where a freed place is offered to a waiting person who must accept it, or is it never used because promotion from the waiting list is automatic?

**A.** It is used. In the last 24 hours before a trip a freed place isn't given out automatically. Everyone waiting is emailed and the first to take it with `POST /trips/{id}/accept` gets it. Someone moved up an hour before might never see the email, and the seat would go empty.

**Q35.** Which sign-up and drop-out rules apply: should sign-up be refused for cancelled trips (4xx), is there any cut-off before the start or only 'not after it has started', should drop-out after the start be refused, and may an organiser sign someone up or drop them out on a trip that has already started or been cancelled?

**A.** The only cut-off I've settled is that nobody signs up once a trip has started. Dropping out after the start is refused with a plain message that the trip has started, and they still show as going. I haven't thought about cancelled trips or organisers acting after the start. Your call.

**Q36.** Organisers: may they sign themselves up for trips as ordinary members, can they create other organisers via POST /members (organiser true) and promote or demote existing members, and should the last active organiser be protected from being demoted or switched off (including by themselves) so the club cannot lock itself out?

**A.** I haven't thought about any of that. Your call.

**Q37.** Waiting list: when someone ahead drops out, should the people behind get an email about their new position or only the person who gets a place, and should a waiting member's position be visible only to themselves and organisers (not other members)?

**A.** I haven't thought about emailing people whose position changes. Your call. A waiting member sees only their own position; nobody but organisers sees the waiting list or how long it is.

**Q38.** For a cancelled trip: should it send a reminder, accept drop-outs, and should members' places still show as going in the organiser view?

**A.** I haven't thought about that. Your call.

**Q39.** When an organiser changes a trip's start time, should going and waiting members get an email about the change, and should the reminder move to two days before the new time (and be sent again if it was already sent)?

**A.** I haven't thought about that. Your call.

**Q40.** If a member who already received their reminder drops out and signs up again (or is promoted again), should they get another reminder, or only one per member per trip ever?

**A.** I haven't thought about that. Your call.

**Q41.** What should GET /export include: only members, trips, sign-ups, waiting lists and settings, or also login tokens, sessions, rate-limit counts, the mail outbox and which reminders were sent (I propose no tokens or sessions, so everyone logs in again after an import)? And should IMPORT_FILE be ignored if the data folder already has data?

**A.** Everything the club would need to carry on, and that includes the organiser log and the failed mail. Tokens, sessions and what to do if the data folder isn't empty I haven't thought about. Your call.

**Q42.** When a member is switched off, should their existing sessions and unused login links stop working immediately, and if their email is later added again via POST /members, should it reuse the old member record and history, be refused as a duplicate, or create a new member?

**A.** Yes, once they're switched off they can't log in. Adding the same address again is refused, because every member has their own address, compared ignoring case and spaces.

**Q43.** When an email can't be sent and is listed in GET /mail/failures, should the server retry automatically (and for how long), or only keep it listed until an organiser deals with it?

**A.** I've only settled that the failed mail is kept and organisers can list it. I haven't thought about retrying. Your call.

**Q44.** Listing details: how should past trips be requested in GET /trips (e.g. ?include_past=true) and should that be available to all logged-in members, and should the 'going' list be ordered by sign-up time with the sign-up time included in organiser lists?

**A.** Past trips are left out unless someone asks for them. How they ask, and the order of the going list, I haven't thought about. Your call.

**Q45.** What limits should apply to input: for trips a whole number of places of at least 1, a non-empty title and a start time in the future on creation, plus a maximum request body size and length limits on name, title and phone (I propose 64 KB body and 200 characters per field)? Is that acceptable?

**A.** I haven't thought about that. Your call.

**Q46.** Who may see personal data: should organisers get a full member list (GET /members) with switched-off status, and may it, GET /mail/failures and GET /export show full emails and phone numbers to organisers only, with a member's email never shown to other members or in trip responses?

**A.** Full names and phone numbers are for organisers only, because phone numbers must not get around. Other members see first name and initial at most. Whether there's a member list for organisers I haven't thought about. Your call.

**Q47.** Login and auth responses: should login-request rate limiting also apply per client IP (e.g. 20 per hour) besides the 3 per address, should a rate-limited request still get the same 200 with no mail sent, and is it acceptable that no valid session gives 401 and a member calling an organiser-only endpoint gets 403, even though this shows outsiders which endpoints exist?

**A.** A rate-limited request gets the same reply as any other and no mail goes out. A per-address limit is all I've decided, so a per-IP limit is your call. The 401 and 403 statuses are up to you, as long as every refusal carries a plain `message`.
