# Questions put to the client, and the client's answers

**Q1.** When a place frees up and there is a waiting list, should the first person waiting get the place automatically (and be emailed), or be offered it and have to confirm within a time limit? Do you expect this rule to change later?

**A.** Automatically. The first person waiting gets the place and is emailed, because it's fair and it's no work for the organiser. Whether that changes later, I haven't thought about that. Your call.

**Q2.** If an organiser reduces a trip's places below the number already going, should the change be refused, or should people lose their places (latest sign-ups first?), and should they go to the top of the waiting list or be removed? If places are increased, should waiting people be moved up automatically in order?

**A.** If the places are cut below the number going, nobody is removed. The trip is just over-full, takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself. If places are raised with people waiting, yes, they move up by the normal rules and get an email.

**Q3.** Until when may members sign up or drop out: right up to the start time, or is there a cut-off (e.g. 24 hours before) after which they must contact an organiser? Should sign-ups be refused for trips that have started, are in the past, or are cancelled?

**A.** Sign-ups are allowed right up to the start, and nobody can sign up once a trip has started or is past. I haven't thought about an earlier cut-off or about cancelled trips. Your call.

**Q4.** If a waiting person would be moved up very close to the trip start (e.g. the night before), should that still happen automatically, or should promotion stop at some point (e.g. within 24 hours of the start)?

**A.** No, in the last 24 hours a freed place isn't given out automatically. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before might never see it, and the seat goes empty.

**Q5.** How long before a trip should the reminder email go out, should there be one reminder or several, should people on the waiting list get it too, and might the lead time differ between trips?

**A.** One reminder, 2 days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days leaves time to fill a freed place before the 24-hour rule starts. The days and hour are club-wide in the config as `reminder_days` and `reminder_hour`, not per trip.

**Q6.** When an organiser changes a trip's start time (or title or places), should everyone going and waiting be emailed, should their places be kept, and should a new reminder be scheduled even if one was already sent?

**A.** I haven't thought about that. Your call.

**Q7.** When a trip is cancelled, should everyone going and waiting get an email?

**A.** Yes, everyone going or waiting gets an email. A trip that just vanishes makes people phone.

**Q8.** Which events should email a member: sign-up confirmed, put on waiting list, moved up from waiting list, dropped out, removed from a trip, trip details changed, trip cancelled, removed from the club? Should members get confirmations for actions they did themselves, and should they be able to opt out of some kinds now or later?

**A.** The one that matters most is that anyone who gets a place off the waiting list is emailed, so nobody misses a seat. Ask me about specifics.

**Q9.** Should waiting members be told their position when it changes, or only when they get a place? If a waiting member drops out, should they just be removed quietly, and should anyone be emailed?

**A.** I haven't thought about that. Your call.

**Q10.** Should organisers get any emails, e.g. when someone joins, drops out late, or a trip fills up, or do they just check the trip themselves?

**A.** I haven't thought about that. Your call.

**Q11.** Can an organiser add or remove a specific member on a trip on their behalf (e.g. someone who phoned in), and may that bypass the waiting list?

**A.** Yes, an organiser can sign a member up or drop them out for them, by passing `member_id`, and the member is emailed. Some members phone. Whether that bypasses the waiting list, I haven't thought about that. Your call.

**Q12.** Are organisers also members who can sign up for trips themselves, using the same calls as members?

**A.** I haven't thought about that. Your call.

**Q13.** Can any organiser see and manage every trip, or only the trips they created? Do you expect more roles later, such as a trip leader who manages only their own trips?

**A.** Any organiser can do anything on any trip. We're six volunteers and need to cover for each other. More roles later, I haven't thought about that.

**Q14.** Can an organiser make other members organisers, or remove organiser rights, including the first one set by ORGANISER_EMAIL? Should removing yourself or the last remaining organiser be refused so the club is never locked out?

**A.** I haven't thought about that. Your call.

**Q15.** When a member is removed from the club, should their upcoming places and waiting spots be freed with the waiting list moved up and emailed as usual? Should the removed member be emailed, should their sessions and login links stop working immediately, and should already-scheduled emails to them (like reminders) be cancelled?

**A.** Yes. Their future places are freed and passed on by the usual rules, with the usual emails. They're switched off so they can't log in, and the removed member gets no mail.

**Q16.** Should a removed member's personal details and past trip history be kept for records or deleted entirely, and how long should past trip and attendance data be kept before deletion?

**A.** Kept. They're switched off, not deleted, and past trips still show them, because the club wants its trip history. How long to keep things, I haven't thought about that.

**Q17.** Should ordinary members see the names of who else is going or waiting, or is that list for organisers only? Should phone numbers ever be visible to anyone other than organisers?

**A.** A member with a place sees the others going as first name and initial, like "Mary O." in the `going` list. A member without a place only sees how many are going, and nobody but organisers sees the waiting list. Phone numbers and full names are for organisers only, because phone numbers mustn't get around.

**Q18.** Should the trip list show each member their own status (going / waiting with position / not signed up), and should there be one call listing their own upcoming trips and waiting-list positions?

**A.** Yes, a member reading a trip sees their own state under `me`: going, waiting with their own `position`, offered, or none. That's how they see where they stand. A single call for all their trips, I haven't thought about that.

**Q19.** Should cancelled trips (marked as cancelled) and past trips appear in GET /trips, in what order, and might you later want filters (upcoming only, by date, by organiser)?

**A.** Cancelled trips stay in the list marked cancelled. Trips are listed soonest first, and past ones are left out unless asked for. Filters later, I haven't thought about that.

**Q20.** If someone who isn't a member requests a login link, should we reply with exactly the same 200 response and send nothing, so nobody can probe who belongs to the club?

**A.** Yes, exactly the same reply and nothing sent. Otherwise anyone can find out who's in the club.

**Q21.** How long should a login link stay valid, should it work only once (consider clicking on a phone then a laptop), and should requesting a new link cancel earlier unused ones?

**A.** Seven days, and it works more than once. Members open mail days late and click twice, and nothing here is worth stealing. Cancelling earlier links, I haven't thought about that.

**Q22.** How long should a logged-in session last before a new link is needed, and should there be a way to log out?

**A.** 90 days. Logging out, I haven't thought about that. Your call.

**Q23.** Should there be a limit on how often login links can be requested for one address (e.g. a few per hour) to stop someone flooding a member's inbox?

**A.** Yes, at most 3 links per address per hour. That stops someone filling a member's inbox.

**Q24.** Can members see the data held about them and change their own name, phone or email, or is that organiser-only?

**A.** I haven't thought about that. Your call.

**Q25.** Should email addresses be case-insensitive and unique, so Jane@Example.com and jane@example.com are the same member and two members can't share one?

**A.** Yes. Compare addresses ignoring case and spaces, and refuse a second member with the same address. Every member has their own.

**Q26.** If a member already going or waiting signs up again, should that be an error or just return their current status? If a member drops out and signs up again, do they go to the back of the queue like anyone else?

**A.** Not an error. It just succeeds and returns their current state, because they click twice and an error makes them phone. If someone waiting drops out and signs up again, they go to the back.

**Q27.** Is there a limit on how many trips one member can be signed up for or waiting on at the same time, and might you add one later?

**A.** I haven't thought about that. Your call.

**Q28.** Can an organiser delete a trip entirely or only cancel it, and can a cancelled trip be reinstated (with people getting their places back)?

**A.** Cancel only. The trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone. Reinstating, I haven't thought about that.

**Q29.** Can an organiser change the details of a trip that has already started or passed, or should those be locked?

**A.** I haven't thought about that. Your call.

**Q30.** Do trips need other details now or later (description, meeting point, difficulty, distance, cost, organiser contact), so the trip record can grow without breaking things?

**A.** I haven't thought about that. Your call.

**Q31.** What should emails contain: the member's name, trip title and start time, club name, sign-off, a way to drop out from the email, other attendees' names or only the recipient's own status? Will organisers need to edit the wording without a developer, or want other languages later?

**A.** What goes in them, I haven't thought about. The wording must be changeable without a developer. Keep it in a `templates/` folder, one file per kind of mail, because the secretary will want to reword them. Other languages, I haven't thought about that.

**Q32.** What time zone should times in emails be shown in (e.g. UK time), given data is stored in UTC, and could trips happen in different time zones?

**A.** The club's own time zone, set once as `timezone` in the config, Europe/London if not set. Everyone's in one place, so "9:00" must mean 9:00.

**Q33.** Can a trip have zero places (waiting-list-only interest) or must it have at least 1? Is phone number required when adding a member? Should the server reject oversized requests (e.g. over 64 KB) and odd input like very long names?

**A.** I haven't thought about that. Your call.

**Q34.** If two members try to take the last place at the same moment, is it fine that whoever the server handles first gets it and the other goes on the waiting list?

**A.** Yes. Exactly one gets it and the other goes on the waiting list in order. A confirmed sign-up also has to survive the server being killed, because a double-booked seat or a lost sign-up strands someone.

**Q35.** If the server was down when a reminder was due and comes back after the trip has started, should it still send the late reminder or skip it?

**A.** I haven't thought about that. Your call.

**Q36.** Do you need an audit log of who signed up, dropped out, or created, changed or cancelled trips and removed members (e.g. for settling disputes), now or later, and who may see it?

**A.** Yes, now. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q37.** Is it fine for the login link to point at https://club.example, or will the real address differ and need to be configurable?

**A.** I haven't thought about that. Your call.

**Q38.** Is copying the DATA_DIR folder while the server is stopped enough for backup and restore, and do you expect the club to grow well beyond 200 members or run many trips at once, so storage may need to move to a real database?

**A.** Not quite. An organiser needs to take everything out as one JSON file with `GET /export`, and a new server must be able to start from it with `IMPORT_FILE`. The club must be able to leave.

**Q39.** What extra member details might be added later (emergency contact, membership expiry, medical notes), and do any need special privacy handling?

**A.** I haven't thought about that. Your call.

**Q40.** Which of these future changes are likely, so we can design for them: guests or multiple places per sign-up, payment affecting whether a sign-up counts as going, recurring trips from a template, waiting-list priority rules instead of strict first-come first-served, SMS or other notification channels, sending real email through a mail provider instead of the outbox, and versioned API endpoints (e.g. /v1/)?

**A.** Guests aren't later, they're now: one named guest per trip, sent as `guest_name`, taking a place. Real email through a provider is likely, so make the sender swappable by a `MAIL_SENDER` setting. The rest I haven't thought about.

**Q41.** How do guests work? Is it at most one guest per member per trip, so a member and their guest need two places? Can a guest be added or removed after the member has signed up, and can a member drop just their guest and keep their own place, with the freed place passed on as usual? If a member with a guest drops out, does the guest's place go too? If only one place is left, does the member take it while the guest waits, or do both go on the waiting list together? If a member waiting with a guest is offered only one freed place, do they take it alone, wait for two, or get skipped? Is the one-guest limit likely to rise later, for example two guests or family bookings?

**A.** One named guest per member per trip, sent as `guest_name`, and the pair takes two places (it counts 2 in `places_taken`). A guest never holds a place or waits on their own, so if the member drops out the guest goes too, and if only one place is left the two wait together. A guest can be added later by signing up again with `guest_name`. Dropping just the guest I haven't thought about, your call. If a member waiting with a guest is first in line and only one place frees, the next single person behind them gets it and the pair stays first. If only pairs are waiting, the place is offered to them one at a time in order, each with `claim_hours` (24 unless changed) to take it, and they can take it without the guest. The limit is `guest_limit` in the config, so the committee can change the number.

**Q42.** In the last 24 hours before a trip, when a place frees up and everyone waiting is emailed: does the offer stay open until the trip starts, and should the others be emailed once someone accepts? Can someone not on the waiting list take the place with a normal sign-up, or do waiting people get first chance? If nobody accepts, does the seat stay empty, and should organisers be emailed so they can fill it by phone? If a second place frees while an offer is open, should waiting members be emailed again, with accepters taking places in order until they run out? If a waiting member with a guest accepts but only one place is free, should they get just their own place, or should the accept be refused? If a trip's start is moved to within 24 hours, should this rule apply straight away? Might the window or the 'first to accept' rule vary per trip later?

**A.** The offer stays open until the trip starts. As soon as someone takes it, everyone else who was offered it is emailed that it's gone, and a later accept is told plainly that the place has gone. If the place is still empty `empty_place_alert_hours` before the start (6 unless changed), the trip's contacts are emailed so they can fill it. The window is club-wide as `late_window_hours` in the config. Normal sign-ups taking the place, a second place freeing, a pair accepting one place in this window, a start moved inside 24 hours, and per-trip windows: I haven't thought about those. Your call.

**Q43.** When an organiser signs a member up on their behalf (for example someone who phoned) and the trip is full, should the member join the waiting list like everyone else, or may the organiser give them a place directly, even making the trip over-full?

**A.** I haven't thought about that. Your call.

**Q44.** Can members drop out after a trip has started, for example to show they didn't turn up, or is the trip's list frozen from the start time?

**A.** No. Once the trip has started, dropping out is refused with a plain message saying the trip has started, and the record still shows them as going. Nobody joins part-way either.

**Q45.** Start-time changes, reminders and cancellations: if an organiser moves a trip's start time, should everyone going and waiting be emailed, and should a fresh reminder be sent for the new time even if one already went out? If a trip is created or moved so its reminder time has passed but the trip hasn't started, should the reminder go out at once or be skipped? If the server was down when a reminder or other timed email was due, should it be sent on restart while the trip hasn't started, and skipped once it has? Should a cancelled trip skip its reminder and close any open 24-hour offers? Can a cancelled trip be reinstated, and if so, do people get their old places and waiting positions back, and are they emailed?

**A.** If the server restarts or the clock jumps past the reminder time, each reminder still goes out exactly once. Emailing people about a moved start time, a fresh reminder after a move, a reminder time that has already passed when a trip is created or moved, timed mail after the trip has started, cancelled trips and their reminders or open offers, and reinstating a cancelled trip: I haven't thought about those. Your call.

**Q46.** Should organisers be emailed when someone drops out in the last days before a trip, when a trip becomes full or over-full, or when a last-24-hour offer gets no takers, or will they just check the trip? If emailed, should it go to all organisers or only the one who created the trip?

**A.** If a last-24-hour offer gets no takers and the place is still empty `empty_place_alert_hours` before the start (6 unless changed), the trip's contacts are emailed. Those are the trip's `contacts`, not every organiser. Emails about drop-outs or a trip filling up I haven't thought about. Your call.

**Q47.** Which emails should members get? Should they get a confirmation for their own actions (signing up, joining the waiting list, dropping out), or only when something happens to them that they didn't do? Should waiting members be emailed when their position changes, or only when they get or are offered a place? When a last-24-hour offer goes to everyone waiting, is it fine that each email reveals others are waiting (but not who), and should it say how many?

**A.** Confirmations for their own actions and emails when their position changes: I haven't thought about those, your call. A member isn't shown how long the waiting list is, so the offer email shouldn't say how many are waiting.

**Q48.** Should members with places see guests' names in the going list (e.g. 'Guest of Mary O.') or only that a place is taken, and should organisers see the guest's full name next to the member who brought them?

**A.** Organisers see the guest's name, as `guest_name` on the member's entry in their `going` and `waiting` lists. What members with a place see for guests I haven't thought about. Your call.

**Q49.** Should a member's own sign-ups and drop-outs also be recorded, with time, in the audit log at `GET /log`, so an 'I never dropped out' dispute can be checked when they did it themselves? Should members be able to read the log entries about themselves, or is the log strictly for organisers?

**A.** The log is for organisers only, at `GET /log`. Recording members' own sign-ups and drop-outs too I haven't thought about. Your call.

**Q50.** Roles and profiles: are organisers also ordinary members who can sign themselves up and take places? Can an organiser make another member an organiser or remove organiser rights, and should the server refuse to remove the last organiser? Can members change their own name and phone number, with email changes organiser-only? Is a trip leader role (managing only their own trips) likely later, so I should record who created or leads each trip now? Are extra trip details (meeting point, description, distance) or a non-first-come waiting-list order (e.g. priority for those who missed the last trip) likely within a year, and should organisers be able to send arbitrary extra trip fields?

**A.** Each trip has `contacts`, a list of organisers set with `PATCH /trips/{id}`. It starts as the organiser who made the trip and replies go to all of them, so who leads a trip is already recorded. Organisers signing themselves up, granting or removing organiser rights, members editing their own details, extra trip details, priority ordering and extra trip fields: I haven't thought about those. Your call.

**Q51.** Removed members and data retention: should organisers be able to restore a removed member with their history, and if one is added again with the same email, should the old record be switched back on or the organiser warned? Should a removed member's email stay reserved? Should their phone number be wiped (straight away or after some time) while keeping their name in trip history? How long should the audit log, cancelled trips and past attendance be kept: forever, or a set number of years?

**A.** I haven't thought about that. Your call.

**Q52.** Login and sessions: should requesting a new login link cancel earlier unused ones? Should there be a log-out that ends the current session, plus a way (for the member or an organiser) to end all of a member's sessions, e.g. after a lost phone? Should losing organiser rights take effect on existing sessions immediately? Should the 3-links-per-hour limit be a rolling 60 minutes, with a refused 4th request still getting the same 200 reply so membership can't be probed, and should there also be an overall limit per source? Should the login email say who it's for and what to do if it wasn't requested?

**A.** A refused fourth request gets exactly the same reply and sends no mail, and requests for addresses that aren't members count towards the limit too. Cancelling earlier links, logging out, ending all sessions, how a lost organiser role affects existing sessions, rolling versus fixed hours, a per-source limit and what the login email says: I haven't thought about those. Your call.

**Q53.** Export and import: should `GET /export` be available to every organiser or only some, and should each export be logged, given it contains every phone number? Should it include the audit log and pending reminders, and should it leave out live sessions and login links (so a leaked file can't be used to log in, at the cost of everyone logging in again after a move)? If `IMPORT_FILE` is set but `DATA_DIR` already holds data, should the server refuse to start, overwrite it, or ignore the import?

**A.** Any organiser can use `GET /export`. It includes everything, including the organiser log and the failed mail. A bad `IMPORT_FILE` stops the server starting with a plain message. Logging exports, pending reminders, sessions and links, and an import into a `DATA_DIR` that already has data: I haven't thought about those. Your call.

**Q54.** Configuration and templates: should club-wide settings live in a `config.json` in `DATA_DIR`, environment variables, or both, and which should the secretary be able to change without a developer (reminder days/hour, timezone, the 24-hour window, link lifetime of 7 days, session length of 90 days, links-per-hour limit, login link address, club name)? Are placeholder templates like `Hello {first_name}, you have a place on {trip_title}` with the subject on the first line easy enough? If a template breaks, should the gap be left blank or should the server fall back to built-in wording and log a warning? Should templates only be able to show the recipient's own details and trip details, never other members' names or phones? Which mail provider is most likely first: plain SMTP or a service such as Mailgun or SendGrid?

**A.** The club's values live in `DATA_DIR/config.json`, not in code: `club_name`, `timezone`, `reminder_days`, `reminder_hour`, `late_window_hours`, `guest_limit`, `empty_place_alert_hours`, `claim_hours` and `club_contact`. The numbers will be argued about at the next committee meeting. The other settings, how templates are written, broken templates, what templates may show and which mail provider comes first: I haven't thought about those. Your call.

**Q55.** If sending an email fails (outbox not writable, or later the mail provider is down), should the sign-up or change still go through with the email retried later, or should the action be refused?

**A.** The action still goes through. A sign-up mustn't be lost because the mail is down. The failed mail is kept and organisers can list it at `GET /mail/failures`. Retrying later I haven't thought about. Your call.
