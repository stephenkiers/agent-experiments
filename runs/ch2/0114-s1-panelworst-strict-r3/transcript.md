# Questions put to the client, and the client's answers

**Q1.** When a place frees up (a dropout or added places), should the first person waiting get it automatically and be emailed, or be offered it and have to confirm within a time limit?

**A.** They get it automatically and are emailed, no confirming. It's fair and it's no work for the organiser. Same when an organiser adds places: people move up by the normal rules, with an email.

**Q2.** If an organiser reduces places below the number already going, should the change be refused, should the latest sign-ups move to the front of the waiting list, or should everyone keep their place?

**A.** Everyone keeps their place, nobody is removed. The trip is just over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q3.** Can members sign up or drop out after a trip has started, or is there an earlier cut-off before the start for either?

**A.** Nobody can sign up once a trip has started. Dropping out after the start is refused too, with a plain message saying the trip has started, and they still show as going. I haven't thought about an earlier cut-off.

**Q4.** Is there a cut-off close to or after the start when a freed place is no longer filled from the waiting list?

**A.** Yes. In the last 24 hours a freed place isn't handed out automatically, because someone moved up an hour before may never see it. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it. The 24 hours is `late_window_hours` in the config.

**Q5.** Which changes to a trip (date, title, places, cancellation) should email people, and should those on the waiting list be told as well as those going?

**A.** If a trip is cancelled, everyone signed up or waiting gets an email, and the trip stays in the list marked `cancelled: true`. A trip that just vanishes makes people phone. Ask me about specifics.

**Q6.** Which other events should email a member: their own sign-up, joining the waiting list or dropping out, being bumped or removed from a trip, or their account being added or removed?

**A.** Whenever an organiser signs a member up or drops them out on their behalf, the member gets an email. Ask me about specifics.

**Q7.** How long before a trip should the reminder be sent (for example 24 or 48 hours)?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the 24-hour rule starts. Both are settings, `reminder_days` and `reminder_hour`.

**Q8.** Should the reminder go only to people with a place, or to the waiting list too?

**A.** Only people with a place. It should tell them how to drop out.

**Q9.** If someone gets a place after the reminder time has passed (late sign-up or promotion), should they get a reminder immediately or none?

**A.** Send it to them straight away, once.

**Q10.** If a trip's date is changed after reminders have gone out, should a new reminder be sent for the new date?

**A.** I haven't thought about that. Your call.

**Q11.** May ordinary members see who else is going on a trip (names, not phone numbers), or only the number of places taken?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers must not get around.

**Q12.** Can organisers add or remove a particular member on a trip on their behalf (for example someone who phones in), or override the waiting-list order?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, by putting `member_id` in the body, and the member is emailed. Some members phone. Overriding the waiting-list order I haven't thought about. Your call.

**Q13.** Do organisers take places on trips like any other member when they sign up?

**A.** I haven't thought about that. Your call.

**Q14.** When a member drops out and later signs up again, do they go to the back of the queue like anyone new?

**A.** Yes, they go to the back.

**Q15.** When a member is deleted, should they be taken off all upcoming trips (promoting and emailing waiting people), have their login links and sessions stop working at once, and be told?

**A.** They're switched off, not deleted, because the club wants its trip history. They can't log in, their places on future trips are freed and passed on the usual way with emails to whoever moves up, and past trips still show them. They aren't sent an email themselves.

**Q16.** Should members see their own status on each trip (going, or waiting and at what position) in the trip list and detail?

**A.** Yes. A member reading a trip sees their own state under `me`: going, waiting with their own `position`, offered, or none. They don't see how long the waiting list is or who's on it.

**Q17.** Should the trip list include cancelled, started and past trips (marked as such), and if so, how long should they and their attendance records be kept?

**A.** Cancelled trips stay in the list, marked `cancelled: true`. Past trips are left out unless someone asks for them. How long to keep them I haven't thought about. Your call.

**Q18.** How long should an emailed login link stay valid (for example 15 minutes or a day), and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q19.** How long should a member stay logged in before needing a new link (for example 30 days)?

**A.** 90 days.

**Q20.** Can there be several organisers, can any of them make or remove others (including the first), and should removing or demoting the last one be prevented?

**A.** Yes, there are six or so, and any organiser can do anything on any trip. Who can make or remove organisers, and guarding the last one, I haven't thought about. Your call.

**Q21.** Do you need to list members and correct their name, email, phone or organiser role after they are added, or is delete and re-add enough?

**A.** I haven't thought about that. Your call.

**Q22.** Are name and phone required for every member (including the first organiser, who is created from an email only), and should phone numbers be checked and normalised or stored as typed?

**A.** I haven't thought about that. Your call.

**Q23.** When a member is removed, should their record, personal data and trip history be kept or erased, and if the same email is added again, should the old record be revived?

**A.** Kept. A removed member is switched off, not erased, because the club wants its trip history. Whether the same email brings back the old record I haven't thought about. Your call.

**Q24.** Do any members share an email address (couples or families) who must sign up separately, and if not, should emails be unique ignoring capitals and surrounding spaces?

**A.** Every member has their own address. Compare addresses ignoring capitals and spaces, and refuse a second member with the same address.

**Q25.** Do you have an existing member list or bookings to import at the start, and if so, in what format, and does it have duplicates or missing details?

**A.** I haven't thought about that. Your call.

**Q26.** Which time zone should emails show trip times in: UTC or the club's local time (for example Europe/London with summer time)?

**A.** The club's local time, set once, in everything sent and shown, because everyone is in one place and 9:00 must mean 9:00. It's `timezone` in the config, `Europe/London` if it isn't set.

**Q27.** How will outbox files actually be sent once live: will another script pick them up, must it delete or move them, and does it expect fields beyond `to`, `subject`, `body` and `kind`?

**A.** The club will move to a mail service later, so how mail is sent should be swappable by a setting. `MAIL_SENDER` names a Python module with a `send(message)` function, and the default just writes to the outbox. Each mail also carries `reply_to`, a list of addresses, so replies reach a person.

**Q28.** Are there other trip or member details to store and show, such as meeting point, description, price, end date or emergency contact?

**A.** I haven't thought about that. Your call.

**Q29.** Should organisers receive any emails, for example when someone drops out close to the start?

**A.** I haven't thought about that. Your call.

**Q30.** Do you need a history of who signed up, dropped out or was promoted and when, to settle disputes about queue order?

**A.** I haven't thought about that. Your call.

**Q31.** Should the server refuse trips that start in the past or have zero places, including when a trip is edited?

**A.** I haven't thought about that. Your call.

**Q32.** Can a member be on two trips whose dates overlap, or should that be refused?

**A.** I haven't thought about that. Your call.

**Q33.** Should a login request for an unknown email also get a 200 reply with no email sent?

**A.** Yes. The reply is the same whether or not the email belongs to a member, so nobody can find out who's in the club. No member is created and no mail is sent.

**Q34.** If the server is down when a reminder or other timed action falls due, should it be sent late on restart (if the trip hasn't started) or skipped?

**A.** Each reminder goes out exactly once, so on restart it's sent then, not skipped and not doubled.

**Q35.** What machine and operating system will host the live service, so it can be proved to work somewhere other than a developer's laptop?

**A.** I haven't thought about that. Your call.

**Q36.** Which exact Python 3 version will the live server run, and is it a full install with `sqlite3` and time zone data, or a cut-down one you can't add to?

**A.** I haven't thought about that. Your call.

**Q37.** Will `DATA_DIR` survive restarts and redeploys on a local (not network or synced) disk, and will only one copy of the server ever use it at a time?

**A.** I haven't thought about that. Your call.

**Q38.** Since the service only listens on 127.0.0.1, what will provide public access and HTTPS, and will the screens call it from a different web address (needing CORS) or through the same site or their own server?

**A.** I haven't thought about that. Your call.

**Q39.** Is `https://club.example/login?token=...` the real link to send, or must the web address be configurable when you go live?

**A.** I haven't thought about that. Your call.

**Q40.** Who will look after the service once it's running, and do they need a simple way to back up and restore the data after an upgrade or failure?

**A.** An organiser can take everything out as one JSON file with `GET /export`, and a new server can start from that file with `IMPORT_FILE`. The club must be able to leave. Who looks after it I haven't thought about.

**Q41.** While a freed place is on offer in the last 24 hours, is it reserved for those already on the waiting list (including if nobody accepts before the trip starts), or can any member take it with an ordinary signup?

**A.** In the last 24 hours everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. If nobody accepts, the offer stays open until the trip starts. If the place is still empty a set number of hours before the start, the trip's organisers are emailed; that's `empty_place_alert_hours`, 6 unless changed. Whether someone not on the waiting list can take it with an ordinary sign-up I haven't thought about. Your call.

**Q42.** `me` can be `offered`: does that mean everyone on the waiting list is offered an unclaimed late place at once, with the others returning to `waiting` at their old positions once someone accepts it?

**A.** In the last 24 hours, yes, everyone waiting is offered it at once and the first to accept gets it. Someone moved up an hour before may never see it. What state the others are in afterwards I haven't thought about. Your call.

**Q43.** If an organiser changes a trip's title, date or start time, who should be emailed (those going, those waiting, both or nobody), and does everyone keep their places?

**A.** I haven't thought about that. Your call.

**Q44.** When an organiser signs up a member by phone for a full trip, should that member join the back of the waiting list like anyone else, or can the organiser put them straight onto the trip over the limit?

**A.** An organiser can sign a member up on their behalf with `member_id`. Whether that can go over the limit or jump the waiting list I haven't thought about. Your call.

**Q45.** Should members get a confirmation email for things they do themselves (signing up, joining the waiting list, dropping out, accepting an offered place), or only when someone or something else changes their status?

**A.** I haven't thought about that. Your call.

**Q46.** Where does the config (`timezone`, `late_window_hours`, `reminder_days`, `reminder_hour`) live: environment variables, or a file such as `DATA_DIR/config.json`, and with exactly what path and names?

**A.** In a file, `DATA_DIR/config.json`, not in code, because the numbers will be argued about at the next committee meeting. Every key is optional: `club_name`, `timezone` (Europe/London if absent), `reminder_days` (2), `reminder_hour` (9), `late_window_hours` (24), `guest_limit` (1), `empty_place_alert_hours` (6), `claim_hours` (24) and `club_contact`. It's read at start.

**Q47.** For `MAIL_SENDER`, is `send(message)` given a plain dict with `to`, `subject`, `body`, `kind` and `reply_to`, with success meaning it returns and failure meaning it raises, or is a different shape expected?

**A.** `send(message)` gets the same dict that would have been written to the outbox, `reply_to` included. Nothing more than that.

**Q48.** If `send` raises or the mail service is down, should the sign-up or other change still succeed, with the mail saved and retried until it goes (accepting that a crash mid-send could rarely produce a duplicate)?

**A.** Yes, the sign-up or change still succeeds, because it mustn't be lost just because the mail service is down. The failed mail is kept, and organisers can list failures with `GET /mail/failures`. Retrying I haven't thought about. Your call.

**Q49.** Whose addresses should go in `reply_to` so replies reach a person: all current organisers, only the organiser who set up the trip or made the change, or a fixed club address set in the config?

**A.** The trip's contacts. Each trip has `contacts`, a list of organisers, which starts as the organiser who made it and can be changed with `PATCH /trips/{id}`. Replies go to all of them, and if none is left they go to `club_contact` from the config.

**Q50.** What exact shape should `me` have, for example `{"status": "waiting", "position": 2}` with status `going`, `waiting`, `offered` or `none`, and should it appear in the `GET /trips` list as well as on a single trip?

**A.** Yes, `me` is `{"status": "waiting", "position": 2}`, with status `going`, `waiting`, `offered` or `none`, and `position` only when waiting. That's on a single trip. Whether it's in the `GET /trips` list as well I haven't thought about. Your call.

**Q51.** For a member with a place, should `going` be plain strings like `["Mary O."]` or objects like `[{"name": "Mary O."}]`, and should it include the member themselves?

**A.** Objects, like `[{"name": "Mary O."}]`. Whether it includes the member themselves I haven't thought about. Your call.

**Q52.** You want club local time in everything sent and shown, but the contract sends times in UTC: should `starts_at` in API replies stay UTC (ending `Z`), or be local time with an offset?

**A.** Club local time. Every time sent and shown is in the club's zone, because everyone is in one place and 9:00 must mean 9:00.

**Q53.** What must the export preserve besides members, trips and current bookings: waiting-list order, open offers, reminders already sent, a history of changes, or anything else the club would miss?

**A.** Everything. Trips, members, places and the waiting order must come back the same, plus the record of what organisers did and the failed mail. The club must be able to leave.

**Q54.** If `IMPORT_FILE` is set but `DATA_DIR` already holds data (say on an ordinary restart), should the file be ignored, should the server refuse to start, or should it replace or merge the data?

**A.** I haven't thought about that. Your call.

**Q55.** Once a trip is cancelled, is that final (no edits, sign-ups or reminders), or can organisers reinstate it, and if so should the people who were going and waiting come back as they were?

**A.** I haven't thought about that. Your call.
