# Questions put to the client, and the client's answers

**Q1.** When a place frees up (someone drops out of a full trip), should the first person on the waiting list be given it automatically and emailed, or offered it and asked to confirm within a time limit? Is that rule likely to change later?

**A.** Give it to the first person waiting automatically and email them. It's fair and it's no work for the organiser. Whether that will change later, I haven't thought about that. Your call.

**Q2.** Is there a cut-off for signing up, dropping out or joining the waiting list (e.g. 24 hours before the start, or at least once the trip has started)? Should automatic waiting-list promotions also stop at that point, leaving a freed place empty or open to whoever claims it? Should the cut-off be per trip or club-wide? And should sign-ups for trips that have started or been cancelled be refused?

**A.** Nobody can sign up once a trip has started. If someone tries to drop out after the start, refuse it with a plain message saying the trip has started, and keep them listed as going. In the last 24 hours a freed place isn't given out automatically: everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before might never see it. That window is club-wide, set as `late_window_hours` in `DATA_DIR/config.json`, not per trip. Refusing sign-ups on cancelled trips I haven't thought about. Your call.

**Q3.** When an organiser reduces a trip's places below the number already going, what should happen to the people who no longer fit? Options include moving the latest sign-ups to the front of the waiting list, removing them, letting the organiser choose, or refusing the change. Might that rule change later?

**A.** Nobody is removed. The trip is over-full, takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself. Whether that rule might change, I haven't thought about that. Your call.

**Q4.** If an organiser increases a trip's places, should people on the waiting list be promoted into the new places automatically, in order, and emailed?

**A.** Yes. They move up by the normal rules and get an email.

**Q5.** How long before a trip should the reminder email go out (e.g. 24 or 48 hours)? Should there be one reminder or several, possibly with different timings per trip? Should it go only to people going, or also to those waiting? And if someone is promoted after the reminder time has passed, should they get a reminder straight away?

**A.** One reminder, two days before at 09:00 club time, only to people who have a place, and it tells them how to drop out. Two days leaves time to fill a freed place before the last-24-hours rule starts. The timing is club-wide, set as `reminder_days` and `reminder_hour` in the config, not per trip. If someone gets a place after the reminder time has passed, send them the reminder straight away, once.

**Q6.** When an organiser changes a trip's date or start time, should everyone going and waiting be emailed? Should the reminder be rescheduled to the new time, including being sent again if one already went out?

**A.** I haven't thought about that. Your call.

**Q7.** When a trip is cancelled, should everyone going and everyone waiting be emailed?

**A.** Yes, everyone signed up or waiting gets an email. The trip stays in the list with `"cancelled": true`, because a trip that vanishes makes people phone.

**Q8.** Which events should email a member: signing up, joining the waiting list, moving position on the waiting list, being promoted, dropping out, trip changed, trip cancelled, being removed from the club? Should members get confirmations of their own actions, or only of changes they didn't make? Should members later be able to opt out of some kinds of email?

**A.** Anyone who gets moved up into a freed place must be emailed. They need to know they're going. Ask me about specifics.

**Q9.** Can regular members see who else is going on a trip (names only, or names and phone numbers), or should the going/waiting lists and contact details be visible only to organisers? Should notification emails ever include other people's personal details, such as the organiser's phone number?

**A.** A member who has a place sees the others going as first name and initial, like `going` as a list of `{"name": "Mary O."}`. Phone numbers and full names are for organisers only. A member without a place sees only how many are going. Phone numbers must not get around. Putting the organiser's phone in emails I haven't thought about. Your call.

**Q10.** Should members be able to see their own status on each trip (going, or their current waiting-list position) at any time, for example in GET /trips/{id} and in the trip list, and not only at the moment they sign up?

**A.** Yes. A member reading a trip with `GET /trips/{id}` sees their own state in `me`: `status` going, waiting, offered or none, with `position` when waiting. They aren't shown how long the waiting list is or who is on it. The trip list I haven't thought about. Your call.

**Q11.** Should GET /trips show past trips and cancelled trips (marked as cancelled), or only upcoming ones?

**A.** Past trips are left out unless asked for, and trips are listed soonest first. Cancelled trips stay in the list, marked `"cancelled": true`.

**Q12.** When an organiser deletes a member, should that member be removed from all upcoming trips and waiting lists, freeing places and promoting people who are waiting? Should the deleted person get an email? Should their sessions and unused login links stop working immediately?

**A.** Don't delete them, switch them off. They can't log in any more, and their places on future trips are freed and passed on to people waiting in the usual way. Past trips still show them, because the club wants its history. The removed member gets no email.

**Q13.** If someone requests a login link for an email address that isn't a member, should the reply look exactly the same as for a member, with no email sent (so nobody can probe who is in the club), or should they be told they're not registered? Should we also limit how often login links can be requested for one address, to stop someone flooding a member's inbox?

**A.** Exactly the same reply either way, and no email for a non-member. Otherwise anyone can find out who is in the club. Yes, limit it as well: at most 3 links per address per hour, counting addresses that aren't members. That stops someone filling a member's inbox.

**Q14.** How long should a login link stay valid, and should it work only once, or more than once (e.g. clicked on a phone and then on a laptop)? How long should a session last before a new link is needed? Should these durations be settings you can change without code edits? Should members be able to log out, including from all devices?

**A.** A link works for 7 days and can be used more than once. Staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing. Making those durations settings, and logging out, I haven't thought about. Your call.

**Q15.** Can organisers make another member an organiser, or remove organiser rights, after setup? Should only the first organiser be able to grant that? Must there always be at least one organiser who can't be removed?

**A.** I haven't thought about that. Your call.

**Q16.** Can any organiser edit or cancel any trip, or should each trip have its own organiser(s) who alone can edit it? Do you foresee other roles, such as a trip leader for their own trips only, or an admin?

**A.** Any organiser can do anything on any trip. Each trip has `contacts`, a list of organisers, set with `PATCH /trips/{id}`. It starts as the organiser who made the trip, and replies to its mail go to them. Other roles I haven't thought about. Your call.

**Q17.** Can organisers also sign up for trips as ordinary walkers, and do they then count against the places?

**A.** I haven't thought about that. Your call.

**Q18.** Can an organiser add a member to a trip, or drop them out, on their behalf (e.g. someone who phoned in)? If so, should that bypass the waiting list?

**A.** Yes, an organiser can sign someone up or drop them out by putting `member_id` in the body, and the member is emailed. Some members phone. Whether that skips the waiting list, I haven't thought about. Your call.

**Q19.** Should members be able to see and update their own name, phone and email, or is that organiser-only? If someone's email address changes, who may change it: the member, organisers, or both? Or is deleting and re-adding the member acceptable?

**A.** I haven't thought about that. Your call.

**Q20.** Must each member have a unique email address, so that adding a member with an existing email is refused? How should two members who share an email (e.g. a couple) be handled? Is a phone number required for every member?

**A.** Every member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same one, so a couple needs two addresses. Whether a phone number is required, I haven't thought about. Your call.

**Q21.** If a member drops out and then signs up again for the same trip, should they go to the back of the queue like anyone else, or get any priority?

**A.** They go to the back, like anyone else.

**Q22.** Should a trip carry more than a title, start time and places? For example: meeting point, description, end time, cost, difficulty, or what to bring, for use in emails. Should organisers be able to add fields without code changes?

**A.** I haven't thought about that. Your call.

**Q23.** Should organisers get any emails? For example, when someone drops out close to the trip or when a trip fills up, or a summary of who's going (with phone numbers) shortly before the trip for use on the day?

**A.** I haven't thought about that. Your call.

**Q24.** Which time zone does the club operate in (e.g. UK time)? Should emails show times in that zone even though the system stores UTC?

**A.** Every time is in the club's own zone, set once as `timezone` in the config, `Europe/London` if it isn't set. That applies in what's sent and what's shown, with mail times as 24-hour HH:MM. Everyone is in one place, so 9:00 must mean 9:00. How you store it is up to you.

**Q25.** If two people try to take the last place at the same moment, is it fine that whoever reaches the server first gets it and the other goes on the waiting list?

**A.** Yes, that's right. Exactly one gets it and the other goes on the waiting list, in the order they arrived. A double-booked seat strands someone.

**Q26.** Is there any limit on how many trips a member can be signed up for or waiting for at once? Should signing up for overlapping trips at the same time be blocked?

**A.** I haven't thought about that. Your call.

**Q27.** Is there a size limit on the waiting list, or can it grow without limit?

**A.** I haven't thought about that. Your call.

**Q28.** When a member is deleted, should their personal details and past trip history be kept for the club's records, or erased entirely for privacy? Might privacy rules change this?

**A.** Keep them. The member is switched off rather than deleted, and past trips still show them, because the club wants its trip history. Whether privacy rules might change that, I haven't thought about. Your call.

**Q29.** How long should past trips and their attendee lists (with phone numbers) be kept and visible to organisers? Do you want history such as who attended, no-shows, or repeated late drop-outs, or is that out of scope?

**A.** I haven't thought about that. Your call.

**Q30.** Should the system keep a log of who did what and when (sign-ups, drop-outs, promotions, trip edits and cancellations, member deletions) that organisers can review to settle disputes?

**A.** Yes, for anything an organiser does on someone else's behalf or to a trip: record who, what and when, and let organisers read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q31.** Can an organiser delete a trip entirely, or only cancel it? Can a trip be edited after it has taken place, or should past trips be locked?

**A.** Cancel only. A cancelled trip stays in the list marked cancelled, because a trip that vanishes makes people phone. Locking past trips I haven't thought about. Your call.

**Q32.** What should the emails sound like: brief and functional, or friendly and using the club's name? What is the club called? What address should emails come from, and should there be a reply-to (e.g. the organiser's)? Should the club name, login link address and email wording be configurable or editable by organisers?

**A.** Plain sentences from a named person, in plain text, with no no-reply address. Replies go to the trip's contacts in `reply_to`, because members reply to emails and a person must get them. The club name goes in the config as `club_name`. The wording lives in one file per kind of mail under `templates/`, so the secretary can change it without touching code. The club's name and the from address I haven't thought about. Your call.

**Q33.** If the server was down when a reminder was due, should it still send the reminder late (and up to how close to the trip start), or skip it? If the clock file is moved backwards (e.g. in testing), should reminders that were already sent be sent again, or only ever once per trip per person?

**A.** Each reminder goes out exactly once per person, through restarts and clock jumps. It isn't skipped and it isn't repeated. How late is too late to send it, I haven't thought about. Your call.

**Q34.** If the server crashes, is it acceptable to lose at most the last change, or must every confirmed sign-up be safely on disk before we reply? Do you need a backup or export feature (e.g. a single file to copy), or will you just copy the DATA_DIR folder yourselves?

**A.** Every confirmed sign-up must survive the server being killed, because a lost sign-up strands someone. And yes, an organiser should be able to take everything out as one JSON file with `GET /export`, and a new server should be able to start from it with `IMPORT_FILE`. The club must be able to leave.

**Q35.** Could members bring a guest who isn't a club member, or sign up more than one person, taking extra places?

**A.** A member may bring one guest per trip. The guest is named with `guest_name` and takes a place, so the booking counts 2 in `places_taken`. Partners come along, but more than one guest would crowd members out.

**Q36.** Should a member who drops out or leaves the waiting list be able to give a reason that organisers can see?

**A.** I haven't thought about that. Your call.

**Q37.** Roughly how many trips run at once and how many people per trip (is a few dozen trips of up to ~50 places right)? Will files under DATA_DIR stay fine for that, or might you later need a proper database?

**A.** I haven't thought about the numbers. Your call. Files or a database is up to you.

**Q38.** Are you likely to switch from outbox files to a real mail server or service later, or to need emails in another language or texts (SMS) as well?

**A.** Yes, the club will move to a mail service later. Make the sender swappable with a `MAIL_SENDER` setting naming a Python module with `send(message)`, writing to the outbox by default. Other languages or texts I haven't thought about. Your call.

**Q39.** Are any of these likely later: restricted trips (e.g. members-only, or a priority period for some members), payments or deposits tied to a place, recurring trips created in one go, or waiting-list orders other than first-come-first-served?

**A.** I haven't thought about that. Your call.

**Q40.** Do you expect the API shape to change over time for the screens builder, so that endpoints should be versioned (e.g. /v1/) from the start?

**A.** That's up to you.

**Q41.** In the last 24 hours, once everyone waiting is emailed about a freed place, does the offer stay open until the trip starts, and if several places free up, does each of the first few to accept get one? Should people who join the waiting list after the place was freed also get the offer? If nobody accepts before the trip starts, should the place just stay empty?

**A.** The offer stays open until the trip starts, so the place isn't simply left empty. If it's still free a set number of hours before the start, the trip's contacts get an email; make that `empty_place_alert_hours` in the config, 6 unless changed. Several places freeing at once, and whether people who join the list later get the offer, I haven't thought about. Your call.

**Q42.** In the last 24 hours, if a waiting member accepts a place someone else already took, should they get a plain message saying it has gone and keep their old position on the waiting list? Once a place is taken, should the others who were offered it be emailed that it has gone?

**A.** Yes, tell them plainly that the place has gone. As soon as the place is taken, everyone else who was sent the offer gets an email saying it has gone. Whether they keep their old position I haven't thought about. Your call.

**Q43.** During the last 24 hours, if a place is free and nobody is waiting, can a new member who signs up take it straight away? If places are free but people are waiting, does a new sign-up still join the back of the waiting list so the people waiting get first chance?

**A.** If a place is free and nobody is waiting, a new sign-up takes it, like any other sign-up. Free places with people still waiting, I haven't thought about. Your call.

**Q44.** If a member with a guest is first in line but only one place is free, should they wait for two places, take one place and leave the guest waiting, or let the next person who fits go ahead?

**A.** Let the next person who fits go ahead. The pair stays first in line and moves up when two places are free, because an empty seat is worse than a skipped turn.

**Q45.** Can a member add, rename or remove their guest after signing up, or only give the guest's name at sign-up? If they bring a guest when only one place is left, or add one to a full trip, should the guest go on the waiting list separately or should the whole booking of two wait together?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full, that's refused with a plain message and the booking stays as it was. A guest never waits alone, so a member and guest always wait together as one booking. Renaming or removing the guest I haven't thought about. Your call.

**Q46.** When an organiser signs someone up by phone for a full trip, should that person go on the waiting list like everyone else, or can the organiser give them a place even if the trip becomes over-full?

**A.** I haven't thought about that. Your call.

**Q47.** Which events should email the member? Should they get a confirmation for things they did themselves (signing up, joining the waiting list, dropping out), or only for things that happen to them (promotion, a place offered, an organiser acting for them, trip changed or cancelled)? Should they be emailed when they move up the waiting list but haven't got a place yet?

**A.** Anyone who gets moved up into a freed place must be emailed, because they need to know they're going. Confirmations for their own actions, and emails for moving up the list without a place, I haven't thought about. Your call.

**Q48.** When an organiser changes a trip's date, start time or title, should everyone going and waiting be emailed? If the reminder has already gone out, should a new one be sent for the new time?

**A.** I haven't thought about that. Your call.

**Q49.** Should the trip contacts or organisers be emailed when someone drops out in the last 24 hours, when a freed place in the last 24 hours goes unclaimed, or when a trip is over-full after places were reduced?

**A.** If a freed place in the last 24 hours is still empty a set number of hours before the start, the trip's contacts are emailed. That's `empty_place_alert_hours` in the config, 6 unless changed. Emailing about late drop-outs or over-full trips I haven't thought about. Your call.

**Q50.** Which organisers can do what? Can any organiser make another member an organiser, remove organiser rights or switch off another organiser (or should that be limited, e.g. to the first organiser, with at least one always kept)? Should every organiser be able to download the full GET /export with everyone's email and phone, and read the whole GET /log?

**A.** Any organiser can do anything on any trip, and that includes `GET /export` and reading `GET /log`. Making or removing organisers, and switching off another organiser, I haven't thought about. Your call.

**Q51.** What should members see of each other? Should others with a place see a guest's name (as first name and initial) or only "Mary O. + guest"? Should switched-off members still appear in past trips' going lists to members or only to organisers? Is it fine for members to see contacts' names and emails in the trip data, or only in emails? And how should one-word names, or two people who would both show as "Mary O.", be shown?

**A.** A member who has a place sees the others going as first name and initial, in `going` as a list of `{"name": "Mary O."}`, and someone with a one-word name is shown whole. Phone numbers and full names are for organisers only. How guests show, switched-off members on past trips, contacts in the trip data and two people who both come out as "Mary O.", I haven't thought about. Your call.

**Q52.** How long should personal data be kept? If a member asks to be forgotten, should an organiser be able to erase their name, email and phone and leave an anonymous entry in past trips? Should attendees' phone numbers be hidden after a set time (say 30 days) after a trip, and how long should the GET /log activity log be kept?

**A.** I haven't thought about that. Your call.

**Q53.** Should members be able to see their own stored details and change their own name and phone? Who can change a member's email address, given it is the login: the member, an organiser, or both?

**A.** I haven't thought about that. Your call.

**Q54.** If the mail service named by MAIL_SENDER (an environment variable, a config.json key, or both?) fails or is unreachable, should the sign-up or other change still succeed with the email retried later? Should organisers be told about mail that still hasn't gone out?

**A.** `MAIL_SENDER` is an environment setting. If sending fails, the sign-up or change still goes through, because it mustn't be lost just because the mail service is down. The failed mail is kept, and organisers can list it at `GET /mail/failures`. Retrying it later I haven't thought about. Your call.

**Q55.** For login links: when someone asks for a 4th link within the hour, should they get the same normal 200 reply with no email so nothing reveals whether the address is a member, and should organisers be told about repeated attempts? Should a new link make older unused links stop working, and should a member be able to log out everywhere at once?

**A.** Yes, the fourth request in the hour gets exactly the same reply and no email, so nothing gives away who's a member. Telling organisers about repeated attempts, cancelling older links when a new one is sent and logging out everywhere, I haven't thought about. Your call.
