# Questions put to the client, and the client's answers

**Q1.** When a trip is full and someone drops out, an organiser raises the places, or a member is removed, should the first waiting person be promoted automatically, in strict order with no gaps even under simultaneous requests, and be emailed? Or should an organiser decide who gets the place?

**A.** Automatic. The first person waiting gets the place and is emailed, with no work for the organiser. Raising the places moves people up by the same rules, with mail, and a removed member's future places are freed and passed on the same way. If two people ask for the last place at once, exactly one gets it and the waiting order is kept with no gaps.

**Q2.** If an organiser lowers a trip's places below the number already going, should the change be refused, or should the most recently signed-up people be moved to the waiting list and emailed?

**A.** Neither. Nobody is removed; the trip is just over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q3.** Can a member sign up only themselves and drop out only their own place? Can an organiser sign a member up or remove one from a trip?

**A.** A member acts only for themselves. An organiser can sign a member up or drop them out on their behalf, passing `member_id` in the body, and the member is emailed. Some members phone.

**Q4.** When a trip is cancelled, should everyone going or waiting be emailed, new signups be refused, and pending reminders be dropped?

**A.** Yes, everyone signed up or waiting is emailed. The trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone. Refusing new sign-ups and dropping reminders I haven't thought about. Your call.

**Q5.** When an organiser changes a trip's title or start time, should both going and waiting members be emailed, and should reminders be rescheduled to the new time?

**A.** I haven't thought about that. Your call.

**Q6.** Should members be refused when they sign up for, or drop out of, a trip that is cancelled or has already started or passed?

**A.** Nobody can sign up once a trip has started. Dropping out after the start is refused with a plain message saying the trip has started, and they still show as going. Money and reservations are the organiser's business. For cancelled trips I haven't thought about it. Your call.

**Q7.** When a member is removed, should they be taken out of all their trips (promoting waiting people into the freed places) and have their sessions and login links stop working immediately? Should their personal data (name, email, phone) be erased completely, or should some past records be kept?

**A.** Switch them off, don't delete them. They can't log in, their places on future trips are freed and passed on to whoever's waiting, and past trips still show them, because the club wants its history. They don't get an email about it.

**Q8.** How long before a trip starts should the reminder go out (e.g. 24 or 48 hours)? Should it go only to people going, not those waiting?

**A.** Two days before, at 09:00 club time, and only to people with a place. It should say how to drop out. Put those in the config as `reminder_days` and `reminder_hour`, because the committee will argue about them.

**Q9.** If the server was down or the clock jumps past the reminder time, should a late reminder still be sent as long as the trip hasn't started? Must a reminder never be sent twice?

**A.** Each reminder is sent exactly once, whatever the restarts or clock jumps. Never twice.

**Q10.** If a member signs up less than the reminder lead time before the trip starts, or the trip's start time is changed, should the reminder be sent immediately, rescheduled, or skipped?

**A.** If they get a place after the reminder time has passed, send them the reminder at once, one time. A changed start time I haven't thought about. Your call.

**Q11.** If the server restarts (crash, deploy, reboot), must everything survive: members, trips, signups, waiting-list order, sessions, unused login tokens and reminders already sent?

**A.** A sign-up that was confirmed must survive the server being killed. A lost sign-up strands someone. Reminders already sent must not go out again either.

**Q12.** Can organisers create other organisers (POST /members with organiser true)? Can an organiser remove or demote themselves or another organiser, and may the last remaining organiser be deleted or demoted?

**A.** I haven't thought about that. Your call.

**Q13.** Should POST /login/request for an unknown or deleted email give the same 200 reply as for a real member and send no email, so outsiders can't discover who belongs?

**A.** Yes. Same status and same body whether or not the address belongs to a member, and no mail for a stranger. Otherwise anyone can find out who's in the club.

**Q14.** How long should a login link stay valid, and should it be single-use? (A default of 15 minutes, single-use, is suggested.)

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q15.** How long should a session last before the member has to log in again, and do you want a logout endpoint? (A default of 30 days is suggested.)

**A.** Ninety days. I haven't thought about a logout. Your call on that.

**Q16.** Should login requests be rate-limited per email address and per client to prevent mail flooding (e.g. 5 per hour per address)?

**A.** At most 3 links per email address per hour, counting addresses that aren't members too. The reply stays the same; it just sends no mail. Per client I haven't thought about. Your call.

**Q17.** Should GET /trips show cancelled and past trips to members, or only upcoming active ones (clearly marked if cancelled)? Should organisers see all trips?

**A.** Soonest first, with past trips left out unless asked for. A cancelled trip stays in the list marked cancelled.

**Q18.** Should members see their own status on each trip (going, waiting, waiting-list position), and the full going/waiting counts?

**A.** They see their own state in `me`: going, waiting with their own `position`, offered, or none. They're not told how long the waiting list is or who's on it. Organisers see all of that.

**Q19.** Should members see the names of who else is going, or only counts? Should phone numbers be visible only to organisers, never to members?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers must not get around.

**Q20.** Should signing up twice for the same trip, or dropping out when not signed up, be a 4xx error or a harmless repeat (same answer, no extra email)?

**A.** A harmless repeat. Return 200 with the current state, the same place or position as before. They click twice, and an error makes them phone.

**Q21.** Should a member who drops out be able to sign up again later, and if so do they go to the back of the waiting list?

**A.** Yes, they can sign up again, but they go to the back.

**Q22.** What are the valid values for a trip's places (is zero allowed, what is the minimum and the maximum cap, e.g. 200)? Should trips with a start time in the past be refused?

**A.** I haven't thought about that. Your call.

**Q23.** Should the server reject other unreasonable input with 4xx replies, such as oversized request bodies or duplicate member emails?

**A.** A second member with the same address is refused. Addresses are compared ignoring case and spaces, so "Ann@x.com" and "ann@x.com" are the same person. Oversized bodies I haven't thought about. Your call.

**Q24.** Should there be a way for a member to see all the trips they are signed up for, and to view or update their own name and phone?

**A.** I haven't thought about that. Your call.

**Q25.** Should emails about a change (promotion, cancellation, time change) go only to the affected member, with no other members' details in the body, and be limited to one email per change per person?

**A.** I haven't thought about that. Your call.

**Q26.** Should failed email sends (e.g. unwritable outbox) be retried or just logged?

**A.** The action still succeeds. A sign-up mustn't be lost because the mail is down. Keep the failed mail and let organisers list it at `GET /mail/failures`. Retrying I haven't thought about. Your call.

**Q27.** Should login and session tokens be stored only as hashes on disk, so reading the data folder doesn't give access?

**A.** I haven't thought about that. Your call.

**Q28.** Should the server accept Authorization only via the header, with no tokens in query strings, and send login links only to the address on file for the member?

**A.** I haven't thought about that. Your call.

**Q29.** Should I keep an audit log of organiser actions (who created, changed or cancelled trips, added or removed members) under DATA_DIR, holding member IDs but not phone numbers?

**A.** Yes. Record what an organiser does for someone else, or to a trip, with who and when, and let organisers read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check. Put email addresses in `by` and `member`.

**Q30.** How long should data about past trips (attendee lists, phone numbers) be kept? (A default of removing the attendee list 90 days after the trip is suggested.)

**A.** Keep them. The club wants its trip history, so past trip lists should stay as they were.

**Q31.** Should I keep a simple log of requests and errors to stdout? Is there any need for backups or a data export, or is the DATA_DIR folder itself enough?

**A.** The club must be able to leave. An organiser can take everything out as one JSON file at `GET /export`, and a new server started with `IMPORT_FILE` pointing at it picks up where it left off. The stdout log is up to you.

**Q32.** The reply to signup says 'offered' is a possible state in `me`: what does 'offered' mean in your club? Is a promoted waiting person given a place automatically, or must they accept an offer within a time limit?

**A.** Normally there's no offer: a freed place goes automatically to the first person waiting, and they're emailed. Inside the last 24 hours (`late_window_hours` in the config) nobody is moved up. Everyone waiting is emailed, and the first to take it with `POST /trips/{id}/accept` gets it. 'Offered' is that state, because someone moved up an hour before may never see the email and the seat goes empty.

**Q33.** When an organiser removes a member, is that email permanently blocked from rejoining, or does it stay reserved so an organiser can reactivate the member with their history kept (my default: reserved, and POST /members with that address is refused with a clear message)? Should the removed member be able to sign up again themselves?

**A.** A removed member is switched off and can't log in, so they can't sign up again by themselves. A second member with the same address is refused, as I said. Reactivating someone I haven't thought about. Your call.

**Q34.** Can organisers create other organisers and remove or demote themselves or each other? My default: yes to creating, and the last active organiser can never be removed or demoted. Is that acceptable?

**A.** I haven't thought about that. Your call.

**Q35.** What time zone is 'club time' for the 09:00 reminder (for example Europe/London), and should it follow daylight saving?

**A.** It's the club's own zone, set once in `DATA_DIR/config.json` as `timezone`, an IANA name, with `Europe/London` if it's absent. It follows the clock on the wall, daylight saving included, because 9:00 has to mean 9:00.

**Q36.** Can a member who is waiting on a trip that starts soon be promoted right up to the start time, and does the 'send reminder at once' rule apply to such a late promotion?

**A.** Inside the last 24 hours nobody is moved up automatically. Everyone waiting is emailed, and the first to accept gets the place. Yes, anyone who gets a place after the reminder time has passed is sent the reminder at once, one time.

**Q37.** When a trip's start time is changed to a new future time, should members who already got a reminder get another one for the new time, or never again?

**A.** I haven't thought about that. Your call.

**Q38.** If the server was down and comes back after a trip has already started, should the missed reminders be skipped? I plan to skip them.

**A.** I haven't thought about that. Your call.

**Q39.** Is there a maximum number of places or a limit on how far ahead a trip can be created, and is a trip with zero places allowed (everyone goes straight to the waiting list)?

**A.** I haven't thought about that. Your call.

**Q40.** May an organiser edit a member's name, phone or email (and organiser flag) after creating them, and may members edit their own name and phone?

**A.** I haven't thought about that. Your call.

**Q41.** Should the member list be viewable by organisers (GET /members), and should members be able to see which trips they are signed up for in one call?

**A.** I haven't thought about that. Your call.

**Q42.** Should an organiser be able to see, for each trip, members who dropped out or were removed (history of who was going), or only the current going and waiting lists?

**A.** I haven't thought about that. Your call.

**Q43.** Should a cancelled trip be un-cancellable by an organiser, or is cancellation final?

**A.** I haven't thought about that. Your call.

**Q44.** GET /export contains every member's email and phone plus session/login data: should it be organiser-only and exclude (or hash) live session and login tokens? Should starting from IMPORT_FILE therefore make everyone log in again via a fresh link (my plan), and should the server refuse to start if IMPORT_FILE is set but DATA_DIR already holds data rather than overwrite it (my plan)?

**A.** Organiser only, yes, at `GET /export`, and it has to hold everything so the club can leave. Whether tokens go in it, making everyone log in again, and refusing to start over existing data I haven't thought about. Your call.

**Q45.** The audit log `GET /log` puts email addresses in `by` and `member` and is readable by organisers: is it fine that it keeps those addresses forever, even for removed members, and that it is included in the export?

**A.** Yes, the log goes in the export. The club takes everything with it when it leaves. How long to keep the addresses in it I haven't thought about. Your call.

**Q46.** Should the first-name-and-initial display for other attendees handle members with a single-word name, and is 'Mary O.' formed from the first and last words of the name?

**A.** Yes. Use the first word of the name and the first letter of the last word, so 'Mary O.'. A one-word name is shown whole.
