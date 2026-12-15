# Questions put to the client, and the client's answers

**Q1.** When a place opens up on a full trip, should the first person waiting get it automatically (and be told by email), or be offered it and have to accept within a time limit? If offered, how long do they have, what happens if they don't answer, and do you expect this rule to change later?

**A.** Automatically. The first person waiting gets the place and is emailed. That's fair and it's no work for the organiser, so there's no offer or time limit in the normal case. Whether that rule changes later, I haven't thought about that. Your call.

**Q2.** Who besides organisers should ever see another member's name, phone or email? Can ordinary members see who else is going or waiting (names, or only numbers), and should they see their own status and waiting position? My default is that they see only counts.

**A.** Nobody but organisers sees phone numbers or full names, because phone numbers must not get around. A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list, and a member without a place sees only how many are going. Yes, a member sees their own state in `me` (going, waiting, offered or none), with their own `position` when waiting. They don't see how long the waiting list is or who's on it.

**Q3.** How late can a member drop out: up to the start, or is there an earlier cut-off (the same for every trip or set per trip)? What happens after it: blocked, told to contact an organiser, allowed but flagged, or no rule? Should the lists be frozen once the trip starts?

**A.** Up to the start, with no earlier cut-off. Once the trip has started a drop-out is refused with a plain message saying the trip has started, and they stay listed as going. Nobody joins part-way either. Money and reservations are the organiser's business, not the tool's.

**Q4.** When do sign-ups close: at the trip start time, a set number of hours before, or a date the organiser chooses for each trip?

**A.** At the trip's start time. Nobody can sign up once it has started.

**Q5.** If a place frees up very close to the start (say the night before), should the next waiting person still be moved in automatically? If not, how many hours before should this stop, and does the organiser then handle it by phone?

**A.** No. In the last 24 hours a freed place isn't handed out automatically, because someone moved up an hour before may never see it and the seat goes empty. Instead everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. The 24 hours is `late_window_hours` in the config.

**Q6.** If an organiser changes the number of places, what should happen? When places are added, should waiting people move in automatically in order? When cut below the number already going, should the change be refused, the latest sign-ups moved to the front of the waiting list and told, or everyone keep their place?

**A.** If places are added, the people waiting move up by the normal rules and are emailed. If places are cut below the number going, nobody is removed and the change isn't refused. The trip is just over-full, takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q7.** Can organisers add, remove or move someone on a trip on their behalf (for example, a member who phones up or doesn't use email), and may they go over the limit or jump the waiting list? Or can only members act on their own places?

**A.** Yes. An organiser can sign a member up or drop them out on their behalf, by putting `member_id` in the body, and the member is emailed. Some members phone. A member can't do that for someone else. Going over the limit or jumping the waiting list, I haven't thought about that. Your call.

**Q8.** Can members bring guests, partners or children, or sign up someone else, or is it strictly one place per member?

**A.** One guest per trip. The guest is named with `guest_name` and takes a place, so the booking counts two. Partners come along, but more than one guest crowds members out. Signing up some other member, I haven't thought about that. Your call.

**Q9.** Do any members share an email address, such as couples or families? If so, does each need to sign up separately? Sharing would let one person log in and act as another.

**A.** Every member has their own address, and a second member with the same address is refused. Addresses are compared ignoring case and spaces.

**Q10.** What details must members see on a trip and in its emails beyond title and date (meeting point, description, difficulty, distance, kit list, cost, organiser's phone)? Should organisers type these in when setting up a trip, and what might you add later?

**A.** I haven't thought about that. Your call.

**Q11.** How long before a trip should the reminder go out (for example 24 or 48 hours), is one reminder enough, and will organisers want to change the timing for the club or for individual trips?

**A.** One reminder, two days before, at 09:00 club time. Two days gives time to fill a freed place before the 24-hour rule starts. The club can change it with `reminder_days` and `reminder_hour` in the config. Per trip, I haven't thought about that. Your call.

**Q12.** Who should get the reminder: only people with a place, or also those on the waiting list, for example "you did not get a place, please don't turn up"?

**A.** Only people with a place. It tells them how to drop out.

**Q13.** If someone gets a place, by signing up or from the waiting list, after the reminder has gone out, should they get the reminder straight away?

**A.** Yes, they get it straight away, one time.

**Q14.** Which changes to a trip should email people (date or time, title, number of places, cancellation, moving on or off the waiting list), and should those waiting hear as well as those going?

**A.** A cancelled trip emails everyone signed up or waiting. It stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone. Ask me about specifics.

**Q15.** If a trip's date changes, should everyone keep their place and waiting position or have to confirm they can still come? If reminders have already gone out, should people get a fresh one for the new time?

**A.** I haven't thought about that. Your call.

**Q16.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only when something changes that they didn't do themselves?

**A.** I haven't thought about that. Your call.

**Q17.** Should organisers be emailed about events such as a late drop-out or a waiting person getting a place? If so, which events, and should all organisers hear or only the one who set up the trip?

**A.** I haven't thought about that. Your call.

**Q18.** When a member is removed from the club, should their sessions and unused login links stop working at once, and their upcoming places be freed so the waiting list moves up as usual? Should they get any email?

**A.** They're switched off, not deleted, so they can't log in any more. Their places on future trips are freed and passed on to the people waiting in the usual way. They get no email.

**Q19.** Can every organiser see and change everything, including all trips' phone lists and all members, or only the trips they run? Do you expect other roles soon, such as a walk leader who sees only their own trip's list?

**A.** Any organiser can do anything on any trip. Other roles like a walk leader, I haven't thought about that. Your call.

**Q20.** Who may create, promote, demote or delete organisers? My default is any organiser, which means one compromised inbox gets the whole club. Should only the first organiser (ORGANISER_EMAIL) be able to, and should the system refuse to remove or demote the last organiser or that first one?

**A.** I haven't thought about that. Your call.

**Q21.** Should members join only when an organiser adds them, with no self-registration of any kind?

**A.** Yes. Only people an organiser has added, through `POST /members`, can log in or sign up, because open sign-up invites strangers on to trips.

**Q22.** When a member is removed, should their past trip records, name, email and phone be erased entirely (including queued or past outbox files), or kept for club records, and if so for how long?

**A.** Kept, not erased. They're switched off and past trips still show them, because the club wants its trip history. For how long, I haven't thought about that. Your call.

**Q23.** Are there limits on how many trips a member can be signed up for at once, or on signing up for two trips that overlap?

**A.** I haven't thought about that. Your call.

**Q24.** Is it strictly first come, first served, or should some people get priority, now or later, such as those who missed out last time, new members or trip leaders?

**A.** Strictly first come, first served. That's fair and plain to see. Priority later, I haven't thought about that. Your call.

**Q25.** Do organisers go on trips, and if so do they sign up like anyone else and take one of the places?

**A.** I haven't thought about that. Your call.

**Q26.** How long should an emailed login link stay usable, and should it work only once, given that people often click old links again or their email software opens them first? My default is 15 minutes and single use.

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q27.** How long should a member stay logged in before needing a new link (my default is 30 days)? Should they be able to log out, including ending all sessions if a phone is lost or a link was forwarded?

**A.** Ninety days. Logging out, I haven't thought about that. Your call.

**Q28.** What time zone are your members in, so that emails show the local time they expect rather than UTC?

**A.** Everyone's in one place, so every time is in the club's own zone, set once with `timezone` in the config. It's Europe/London unless it's changed. "9:00" must mean 9:00.

**Q29.** Will you need to record payments (fees, deposits, refunds) or who actually turned up, now or in the next year or two, or is this purely about places?

**A.** I haven't thought about that. Your call.

**Q30.** Should organisers be able to see who dropped out or changed things and when (added or removed members, changed or cancelled trips, promoted organisers)? Will the club want this history kept for disputes, misused accounts, insurance, fairness or reporting?

**A.** Yes. Anything an organiser does for someone else or to a trip is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q31.** Should past and cancelled trips stay visible? Should members see them or only upcoming ones, and should organisers keep past attendee phone numbers indefinitely or have them hidden or deleted after some period?

**A.** Cancelled trips stay in the list marked `cancelled: true`. Past trips are left out unless asked for. Hiding or deleting old phone numbers, I haven't thought about that. Your call.

**Q32.** If an organiser cancels or deletes something by mistake, do you need a way to undo it, or is cancellation final?

**A.** I haven't thought about that. Your call.

**Q33.** If the server is down or restarting when a reminder falls due, should it be sent late on startup (as long as the trip hasn't started) or skipped?

**A.** Each reminder is sent exactly once, restart or not. Don't skip it and don't send it twice.

**Q34.** To stop someone flooding a member's inbox with login links, may I cap requests at a few per address per hour, with the same reply whether or not the address belongs to a member?

**A.** Yes, three links per address per hour. And yes, give the same reply whether or not the address is a member's, otherwise anyone can find out who's in the club.

**Q35.** Do you expect to hold more about members later, such as emergency contacts or medical notes, and who should be allowed to see it?

**A.** I haven't thought about that. Your call.

**Q36.** Is there a backup of the data folder, and if you had to restore yesterday's copy, is it acceptable that some emails might be sent a second time?

**A.** I haven't thought about that. Your call.

**Q37.** Should new members get a welcome email when an organiser adds them, or hear nothing until they first ask to log in?

**A.** I haven't thought about that. Your call.

**Q38.** Will you or another volunteer want to change the wording of emails without a developer, or might you want to contact members by text or messaging app as well?

**A.** Yes. The wording of every email lives in files under `templates/`, one per kind of mail, so the secretary can reword them without touching code. Texts or messaging apps, I haven't thought about that. Your call.

**Q39.** Are regularly repeating trips, such as a weekly walk, something you will want the system to create for you?

**A.** I haven't thought about that. Your call.

**Q40.** Will this only ever be used by your one club, or might other clubs or separate branches use it?

**A.** I haven't thought about that. Your call.

**Q41.** When only one place is free and a member with a guest needs two (first in the waiting list, or booking when one place is left), what should happen: the pair keep their spot while the next single person gets the place, everyone behind waits too, or the member is offered the place alone while the guest waits or drops off?

**A.** The pair keep their spot at the front, and the next single person behind them gets the place. An empty seat is worse than a skipped turn. The pair move up when two places are free.

**Q42.** In the last 24 hours, while a freed place is being offered to people still waiting, can someone who isn't on the waiting list sign up and take it, or is it held for those already waiting until the trip starts?

**A.** I haven't thought about that. Your call.

**Q43.** Which changes to a trip should email people (a new date or time, a new title, a change in the number of places when nobody moves as a result)? For those that do, should the waiting list hear as well as those going, and does everyone keep their place?

**A.** I haven't thought about that. Your call.

**Q44.** Can a member add, remove or rename a guest after booking without losing their own place or spot in the queue, and if there's no room for a newly added guest, what happens to that guest?

**A.** Adding a guest later is just a second `POST /trips/{id}/signup` with `guest_name`. If there's no room, it's refused with a plain message and their booking stays exactly as it was. A guest never waits on their own. Removing or renaming a guest, I haven't thought about that. Your call.

**Q45.** What actually sends the emails saved in `outbox/`, and does it delete or move the files afterwards, or can I count on them staying where I put them?

**A.** Nothing does yet. Writing to the outbox is just the default. The club will move to a mail service later by setting `MAIL_SENDER` to a module with `send(message)`. Whether the files get moved or deleted, I haven't thought about that. Your call.

**Q46.** Who should see a guest's name: organisers only, or also other members who have a place? If members see something, should it be shortened like members' names, just "plus guest", or something else, bearing in mind the guest may be a child?

**A.** Organisers see it: an entry in their `going` and `waiting` lists has `guest_name`. What other members see of a guest, I haven't thought about that. Your call.

**Q47.** The phone list is what you want protected, and a seven-day, reusable link to an organiser's account opens all of it. May organisers' links be stricter (say 15 minutes and single use, with shorter logins) while members keep what you described?

**A.** I haven't thought about that. Your call.

**Q48.** If someone who was switched off (by mistake, or before rejoining later) is added again with the same email address, should their old record be switched back on, and do they get any old future places back? Or should some addresses stay shut out, for example someone you asked to leave?

**A.** I haven't thought about that. Your call.

**Q49.** Can organisers correct a member's email, name or phone after adding them, for example when a mistyped address means the login link never arrives?

**A.** I haven't thought about that. Your call.

**Q50.** After a trip has started, can an organiser still change or cancel it (say it's called off on the morning, or the date was typed wrong), and should that email people?

**A.** I haven't thought about that. Your call.

**Q51.** Do you run, or expect to run, different kinds of trip (say a day walk, a coach outing or a weekend away) that would need their own rules for guests, the 24-hour window or reminders?

**A.** I haven't thought about that. Your call.

**Q52.** If an organiser moves a trip so that it is now less than 24 hours away, or moves it further off while places are free and people are waiting, should the waiting list follow whichever rule fits the new time (first to accept when close, automatic in order when not)?

**A.** Yes. The 24 hours counts from whenever the trip now starts, with `late_window_hours` in the config. Inside that window it's first to accept, and outside it it's automatic in order.

**Q53.** After someone accepts a last-minute place, should the others who were emailed be told it has gone (and that they're still on the waiting list), so nobody turns up expecting it?

**A.** Yes. As soon as the place is taken, everyone else who was sent the offer is emailed that it's gone, so nobody turns up expecting it.

**Q54.** If a member doesn't want other walkers to see them in the `going` list, should there be a way to hide them from everyone but organisers?

**A.** I haven't thought about that. Your call.

**Q55.** If a former member asks for their phone number and email to be erased, should an organiser be able to do that while the trip history keeps their name?

**A.** I haven't thought about that. Your call.
