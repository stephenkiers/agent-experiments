# Questions put to the client, and the client's answers

**Q1.** When a place frees up (drop-out, removal or extra places), should the first person waiting be moved to 'going' automatically and emailed, or offered the place with a time limit to accept (and if so, how long, including overnight or when the trip is very soon)?

**A.** Normally the first person waiting is moved on to the trip automatically and emailed. That's fair and it's no work for the organiser. In the last 24 hours it's different: nobody is moved, everyone waiting is emailed, and the first to accept gets it with `POST /trips/{id}/accept`. Someone moved up an hour before may never see the email, and then the seat goes empty. The 24 hours is `late_window_hours` in the config.

**Q2.** Is there a cut-off (at the start time or some time before) after which sign-ups, drop-outs, waiting-list promotion or trip edits stop, and what should happen if someone needs to pull out after it?

**A.** The cut-off is the start time, and nobody can sign up after it. If someone wants to drop out after the start, it's refused with a plain message saying the trip has started, and they still show as going. Money and reservations are the trip organiser's business, not the tool's.

**Q3.** If an organiser reduces the places below the number already going, should the change be refused, should everyone keep their place (showing the trip as over-full), or should the latest sign-ups be moved to the front of the waiting list and told?

**A.** Everyone keeps their place. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. A drop-out moves nobody up until the trip is below the new number. The tool doesn't throw anyone off a trip by itself.

**Q4.** Can organisers add or remove a member on a trip on their behalf (for example someone who phones in or doesn't turn up), including putting them ahead of the waiting list or over the limit?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, and the member is emailed. Some members phone. The organiser's call carries `member_id`. Putting someone ahead of the waiting list or over the limit I haven't thought about. Your call.

**Q5.** Who can see other people's names and phone numbers: only organisers, the trip leader, or also ordinary members (or should members see only the counts and their own status)?

**A.** Phone numbers and full names are for organisers only. A member with a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers must not get around.

**Q6.** What do members and organisers need to know about a trip beyond title, start time and places (meeting point, description, difficulty, length, cost, leader, notes), and should it appear in emails?

**A.** I haven't thought about that. Your call.

**Q7.** Do any trips involve a payment or deposit that affects whether a place is confirmed or whether someone can drop out?

**A.** I haven't thought about that. Your call.

**Q8.** Can members bring a guest or sign up someone else, such as a partner, child or friend, taking more than one place?

**A.** A member can bring one guest per trip. The guest is named and takes a place. Partners come along, but more than one crowds members out. Put it in `guest_name` on the sign-up, and a booking with a guest counts 2 in `places_taken`.

**Q9.** Do any members share an email address (such as couples or families), and if so how should they be told apart at login and sign-up? Otherwise, should addresses be unique and case-insensitive, with duplicates refused?

**A.** Every member has their own address. Addresses are compared ignoring case and spaces, and a second member with the same address is refused.

**Q10.** When a trip is cancelled or changed (date, time, title, number of places or anything else), which changes should send an email, and should it go to those going, those waiting or all members?

**A.** A cancelled trip stays in the list marked `cancelled: true`, and everyone signed up or waiting is emailed. A trip that vanishes makes people phone. I haven't thought about other changes. Your call.

**Q11.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only for changes made by others or the system, and is a change in waiting-list position worth an email?

**A.** I haven't thought about that. Your call.

**Q12.** How long before a trip should the reminder go out, and should people on the waiting list get anything?

**A.** There's one reminder, 2 days before at 09:00 club time, and it says how to drop out. It goes only to people with a place, so the waiting list gets nothing. Two days gives time to fill a freed place before the 24-hour rule starts. Those are `reminder_days` and `reminder_hour` in the config.

**Q13.** If someone gets a place (or a trip is created or moved) after the reminder time has passed, should they get a reminder straight away or none?

**A.** Send them the reminder straight away, one time.

**Q14.** If a trip's date or time is moved after reminders have gone out, should a new reminder be sent for the new time?

**A.** I haven't thought about that. Your call.

**Q15.** If a trip moves to a new date, should people keep their places automatically or be asked to confirm again?

**A.** I haven't thought about that. Your call.

**Q16.** If a place frees up very shortly before a trip, such as the night before, should waiting people still be moved onto it when they may not see the email in time?

**A.** No. In the last 24 hours nobody is moved. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up the night before may never see it, and the seat goes empty.

**Q17.** Should organisers be emailed about anything, such as a drop-out (always or only close to the trip), a promotion from the waiting list or a trip filling up?

**A.** I haven't thought about that. Your call.

**Q18.** When a member leaves the club, should they be dropped from upcoming trips (with waiting people promoted), should their past trip records keep their name, and should their personal details be kept (for how long) or erased?

**A.** They're switched off, not deleted. Their places on future trips are freed and passed on to people waiting, and past trips still show them. The club wants its trip history. How long to keep personal details I haven't thought about.

**Q19.** When a member is removed, should they be emailed about it, and should their logins and login links stop working at once?

**A.** No email to them. They can't log in any more.

**Q20.** Do organisers go on trips and sign up like any other member, taking up one of the places?

**A.** I haven't thought about that. Your call.

**Q21.** Are all organisers equal, able to edit and cancel any trip, manage members, and grant or remove the organiser role (including from the first organiser or themselves, as long as one remains)?

**A.** Yes, any organiser can do anything on any trip. Granting or removing the organiser role I haven't thought about. Your call.

**Q22.** Who can correct a member's name, phone or email: only organisers, or the member too?

**A.** I haven't thought about that. Your call.

**Q23.** What time zone are your trips in, so emails show the local time members expect rather than UTC?

**A.** Every time is in the club's own time zone, set once, in what's shown and what's sent. Everyone's in one place, so "9:00" must mean 9:00. It's `timezone` in the config, and it's `Europe/London` if not set.

**Q24.** How long should an emailed login link stay valid and should it work only once, bearing in mind members may open it hours later, click it twice or have email scanners that click links?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q25.** How long should a member stay logged in before needing a new link?

**A.** 90 days.

**Q26.** If an unknown email address asks to log in, should it get the same 'check your email' reply as everyone else (sending nothing), so outsiders can't tell who is a member?

**A.** Yes, the same reply whether or not the address belongs to a member. Nothing is sent to an unknown address. Otherwise anyone can find out who's in the club.

**Q27.** Do you have a member list to import for the existing 200 members, or is it enough for organisers to add them one at a time?

**A.** I haven't thought about that. Your call.

**Q28.** Can a member be on two trips that overlap or fall on the same day (or should they be warned or blocked), and is there any limit on how many trips or waiting lists one person can be on?

**A.** I haven't thought about that. Your call.

**Q29.** If someone drops out and signs up again, even by mistake, do they join the back of the queue like anyone else or get their old place back?

**A.** They go to the back like anyone else.

**Q30.** Can anyone sign up from the moment a trip is created, or is there a date when sign-up opens or closes?

**A.** Sign-up closes when the trip starts. An opening date I haven't thought about. Your call.

**Q31.** Is cancelling a trip permanent, or might organisers need to reinstate one with the same sign-ups (for example if cancelled by mistake)?

**A.** I haven't thought about that. Your call.

**Q32.** Should past and cancelled trips still appear in the trip list (with cancelled ones marked), or only upcoming ones, with old ones available separately?

**A.** Trips are listed soonest first, and past trips are left out unless asked for. Cancelled ones stay in the list, marked `cancelled: true`, so nobody thinks a trip vanished.

**Q33.** Should a member be able to see all their own trips and waiting-list positions without opening each trip?

**A.** I haven't thought about that. Your call.

**Q34.** Do organisers need to send their own message to everyone on a trip, such as a change of meeting point?

**A.** I haven't thought about that. Your call.

**Q35.** Do organisers need to record who turned up, or restrict people who repeatedly sign up and don't show?

**A.** I haven't thought about that. Your call.

**Q36.** Are any of a member's name, email or phone optional, and should phone numbers be free text or checked against a format?

**A.** I haven't thought about that. Your call.

**Q37.** Can a removed member be added again with the same email, and if so as a fresh member with no old sign-ups?

**A.** I haven't thought about that. Your call.

**Q38.** May organisers create or move a trip to a time in the past, and must a trip have at least one place?

**A.** I haven't thought about that. Your call.

**Q39.** If only one place is free and the first booking waiting is a member with a guest (needs two), should we skip to the next person who fits, hold the place until a second frees up (so everyone behind waits too), or offer the member the place without their guest?

**A.** Skip to the next person who fits. The single gets the place and the pair stays first in line for when two are free. An empty seat is worse than a skipped turn.

**Q40.** In the last 24 hours, if a place is free while people are still waiting, can a member who isn't on the waiting list take it with an ordinary sign-up, or is it reserved for those waiting?

**A.** I haven't thought about that. Your call.

**Q41.** Can a member who is already signed up or waiting add, rename or remove their guest without losing their own place or queue position, and if they add a guest when the trip is full, what should happen?

**A.** Adding a guest when the trip is full is refused with a plain message, and their booking stays as it was. A guest never waits alone. Adding one later is just a second `POST /trips/{id}/signup` with `guest_name`. Renaming or removing a guest I haven't thought about. Your call.

**Q42.** If someone is moved up from the waiting list automatically shortly before the 24-hour mark (say at 25 hours), they may not see the email in time: are you happy that they hold the place and show as going?

**A.** Yes. Before the last 24 hours the first person waiting is moved up automatically and emailed, and they hold the place. The reminder two days out still gives them a chance to drop out in time.

**Q43.** In the last 24 hours, can a new person still join the waiting list for a full trip, and should they be told about a place that is already free and unclaimed?

**A.** Yes, a sign-up on a full trip joins the waiting list and is told their position. Whether they're told about a place already on offer I haven't thought about. Your call.

**Q44.** When a member drops out in the last 24 hours, or after the reminder, does an organiser or walk leader need to be told so they aren't left waiting for them at the meeting point?

**A.** I haven't thought about that. Your call.

**Q45.** Does whoever leads a walk on the day always have organiser access, or do they need another way to get the names and phone numbers of those going?

**A.** I haven't thought about that. Your call.

**Q46.** Should members who are going see other people's guests, and if so how (first name and initial like "Mary O.", just "+1", or not at all)? Do organisers also need a guest's phone number for safety on the day?

**A.** I haven't thought about that. Your call.

**Q47.** The reminder has to say how to drop out: is there a web address for a trip on the screens being built, or should the email also name a person to contact?

**A.** A web address I haven't thought about. Your call. Replies to the email go to the trip's contacts by name, in `reply_to`, so a member can always just reply.

**Q48.** If the server is off when a reminder or waiting-list move is due, should it catch up when it restarts, as long as the trip hasn't started, even if the reminder is then late?

**A.** Each reminder is sent exactly once, whatever happens with restarts or the clock. So yes, catch up and send it once, even if it's late.

**Q49.** After a trip has started, should organisers still be able to remove someone or a guest (say, a no-show) to correct the record, or is the list frozen for them too?

**A.** I haven't thought about that. Your call.

**Q50.** Should organisers be allowed to move a trip's start later after it has already started, or edit a cancelled or past trip (reopening sign-ups), or should that be refused?

**A.** I haven't thought about that. Your call.

**Q51.** If a member who has left asks for their personal details to be erased, is it acceptable for past trips to show them only as a former member?

**A.** I haven't thought about that. Your call.

**Q52.** Who changes the settings (timezone, late window, reminder days and hour), and where should they live: what file name, location (for example `DATA_DIR/config.json`), format, key names and value types, and is a restart to apply changes acceptable?

**A.** They live in `DATA_DIR/config.json`, not in code, because the numbers will be argued about at the next committee meeting. All keys are optional: `club_name`, `timezone` (an IANA name, `Europe/London` if absent), `reminder_days` (2), `reminder_hour` (9), `late_window_hours` (24), `guest_limit` (1), `empty_place_alert_hours` (6), `claim_hours` (24) and `club_contact` (an address). It's read at start, so a restart to apply changes is fine.

**Q53.** Which Python 3 version and operating system will this run on? It decides whether the standard library's `zoneinfo` and TOML reading are available.

**A.** That's up to you.
