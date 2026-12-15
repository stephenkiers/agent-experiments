# Questions put to the client, and the client's answers

**Q1.** When a place frees up, should the first person on the waiting list be given it automatically (and emailed), or should they be offered it and have to accept?

**A.** Given automatically to the first person waiting, and they're emailed. It's fair, and it's no work for the organiser.

**Q2.** How long before a trip should the reminder email go out (for example 24 hours before the start, or a fixed time the day before)?

**A.** Two days before, at 09:00 club time. Two days leaves time to fill a freed place before the last 24 hours. Put the days and hour in the config as `reminder_days` and `reminder_hour`.

**Q3.** Who should get the reminder: only people with a place, or people still on the waiting list too?

**A.** Only people with a place. It should also tell them how to drop out.

**Q4.** Is there a cut-off before a trip after which the waiting list should stop moving people up automatically, because it is too late for them to get ready?

**A.** Yes. In the last 24 hours a freed place isn't handed out automatically. Everyone waiting is emailed, and the first to accept gets it with `POST /trips/{id}/accept`. Someone moved up an hour before may never see the email, and the seat goes empty. Make the hours a setting, `late_window_hours`.

**Q5.** Can members sign up right until the trip starts, or should sign-up close earlier?

**A.** Right until it starts. Nobody can sign up once it has started.

**Q6.** Can members drop out right until the trip starts, or is there a deadline after which they must contact the organiser?

**A.** Yes, they can drop out right up to the start. I don't want an earlier deadline.

**Q7.** If an organiser reduces the number of places below the number already going, what should happen: refuse the change, keep everyone and just let no one new in, or move the latest sign-ups to the waiting list?

**A.** Keep everyone and let no one new in. The trip is over-full, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q8.** If people are moved from going back to the waiting list, should they go to the front of it, ahead of those already waiting?

**A.** Nobody gets moved back to the waiting list. Everyone already going stays going.

**Q9.** If an organiser increases the number of places, should people on the waiting list be moved up straight away and emailed?

**A.** Yes. They move up by the normal rules, with an email.

**Q10.** When a trip's start time changes, should everyone going and everyone waiting be emailed?

**A.** I haven't thought about that. Your call.

**Q11.** If a trip is moved to a new date after the reminder has already gone out, should a new reminder be sent for the new date?

**A.** I haven't thought about that. Your call.

**Q12.** When a trip is cancelled, should both the people going and the people waiting be emailed?

**A.** Yes, everyone signed up or waiting is emailed. A trip that just vanishes makes people phone.

**Q13.** Should a cancelled trip still appear in the trip list marked as cancelled, or disappear from it?

**A.** It stays in the list marked cancelled, with `"cancelled": true`. If it disappears, people phone.

**Q14.** Can a cancelled trip ever be brought back, or is cancelling final?

**A.** I haven't thought about that. Your call.

**Q15.** When a member is removed from the club, should they automatically lose their places on upcoming trips, with those places going to the waiting list?

**A.** Yes. Their places on future trips are freed and passed on to the people waiting. The seats must go to others.

**Q16.** When a member is removed, should their personal details (name, phone, email) be erased completely, or kept for past trip records?

**A.** Kept. They're switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q17.** Should a removed member be logged out immediately, and should they get an email telling them they were removed?

**A.** Yes, they can't log in any more. They don't get an email.

**Q18.** May ordinary members see who else is going on a trip, or should names and phone numbers be visible to organisers only?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.". Full names and phone numbers are for organisers only. A member without a place sees only how many are going. Phone numbers must not get around.

**Q19.** Should an ordinary member looking at a trip see their own status (going, or their position on the waiting list)?

**A.** Yes. They see their own state: going, waiting with their position, offered, or none. Put it under `me` with a `status` and a `position` when they're waiting. They don't see how long the waiting list is or who's on it.

**Q20.** How long should a login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open email days late and click twice, and nothing here is worth stealing.

**Q21.** How long should someone stay logged in before they need a new link?

**A.** Ninety days.

**Q22.** If someone asks for a login link with an email address that is not a member's, should the reply look the same as normal (so nobody can find out who is a member), with no email sent?

**A.** Yes, exactly the same reply, and no email sent. Otherwise anyone can find out who's in the club.

**Q23.** Should members get a confirmation email when they themselves sign up, join the waiting list or drop out, or only when something changes that they did not do themselves?

**A.** I haven't thought about that. Your call.

**Q24.** Can organisers also sign up for trips themselves like any other member, taking up a place?

**A.** I haven't thought about that. Your call.

**Q25.** Can any organiser change or cancel any trip and remove any member, or only the trips they created?

**A.** Any organiser can do anything on any trip. Each trip has its own list of contacts, called `contacts` and set with `PATCH /trips/{id}`, but that's for replies, not permissions.

**Q26.** Do organisers need to be able to add a member to a trip or take someone off it on their behalf, for example when someone phones in?

**A.** Yes, some members phone in. The organiser sends the `member_id` in the sign-up or drop-out, and the member is emailed.

**Q27.** Should organisers get an email when something happens on a trip, such as someone dropping out late?

**A.** I haven't thought about that. Your call.

**Q28.** If someone drops out and then signs up again, should they go to the back of the waiting list like anyone new?

**A.** Yes, they go to the back like anyone else.

**Q29.** If someone signs up for a trip that starts sooner than the reminder time, or is moved up from the waiting list that late, should they still get a reminder straight away or is the confirmation enough?

**A.** Yes. If they get a place after the reminder time has passed, they get the reminder at once, one time.

**Q30.** Should members be prevented from signing up for two trips that take place at the same time or on the same day?

**A.** I haven't thought about that. Your call.

**Q31.** Should the trip list show past trips as well as upcoming ones?

**A.** Upcoming only, soonest first. Past trips are left out unless someone asks for them.

**Q32.** Should an organiser be able to change a trip (title, time, places) after it has started, or should it be locked?

**A.** I haven't thought about that. Your call.

**Q33.** Should people be emailed when only the title of a trip changes?

**A.** I haven't thought about that. Your call.

**Q34.** Which time zone should dates and times in the emails be shown in (for example UK time)?

**A.** The club's own time zone, set once in `timezone` in the config, with `Europe/London` if it isn't set. Everyone is in one place, so "9:00" must mean 9:00. Write times as 24-hour `HH:MM`.

**Q35.** Must the club always have at least one organiser, so that removing the last one is refused?

**A.** I haven't thought about that. Your call.

**Q36.** Should a new member get a welcome email when an organiser adds them?

**A.** I haven't thought about that. Your call.

**Q37.** If an organiser adds someone with an email address that already belongs to a member, should that be refused?

**A.** Yes, refuse it. Every member has their own address, and addresses are compared ignoring case and spaces.

**Q38.** Do members or organisers need to be able to correct a member's name, phone or email, or make an existing member an organiser, in this first version?

**A.** I haven't thought about that. Your call.

**Q39.** Is there a limit on how many trips or waiting lists one member can be on at once?

**A.** I haven't thought about that. Your call.

**Q40.** Is there any particular wording, club name or contact address that should appear in the emails?

**A.** The wording of every email goes in its own file under `templates/`, so it can be changed without touching code. The secretary will want to reword them. Ask me about specifics.

**Q41.** In the last 24 hours, if a freed place has been offered to everyone waiting and nobody has accepted yet, can a member who wasn't on the waiting list sign up and take it straight away, or must they join the waiting list and accept it like the others?

**A.** I haven't thought about that. Your call.

**Q42.** What exactly goes in a trip's `contacts` list: members (by `member_id`), or free-form names, emails and phone numbers that may belong to non-members?

**A.** Organisers, by their member id. `contacts` is a list of organiser member ids. It starts as the organiser who made the trip and can be changed with `PATCH /trips/{id}`.

**Q43.** Where should a trip's contacts appear: in every email about that trip as the people to reply to, on the trip page for all members, or both? Should their phone numbers be shown, or only name and email?

**A.** In every email about the trip, replies go to all the contacts, listed in `reply_to`. Phone numbers are for organisers only, so don't show them to members. I haven't thought about whether contacts appear on the trip page. Your call.

**Q44.** If a trip has no contacts set, who should its emails tell people to contact: the organiser who created the trip, or one general club address (if so, which)?

**A.** The club contact address in the config, `club_contact`. Whoever sets up the config fills it in.

**Q45.** When an organiser signs up a member who phones in and the trip is full, should that member join the back of the waiting list as normal, or may the organiser put them on the trip over the limit?

**A.** They join the back of the waiting list like anyone else and are told their position.

**Q46.** In the last 24 hours, may an organiser accept a freed place on behalf of a waiting member who phones in?

**A.** I haven't thought about that. Your call.

**Q47.** When someone accepts a freed place in the last 24 hours, should the others who were offered it be emailed that it has gone, or is it enough that they are told so if they try to accept?

**A.** Yes. As soon as the place is taken, everyone else who was offered it gets an email saying it has gone. Anyone who tries to accept after that is told plainly that the place has gone.

**Q48.** If an organiser adds places to a trip during its last 24 hours, should the new places be offered to everyone waiting to accept, like a freed place, or given automatically in waiting-list order?

**A.** The waiting list moves up by the normal rules. Inside the last 24 hours that means the new places are offered to everyone waiting, and the first to accept gets one.

**Q49.** If a removed member rejoins and an organiser adds them again with the same email address, should their old record be switched back on with its trip history, or should they start as a new member?

**A.** I haven't thought about that. Your call.

**Q50.** When the trip starts, should people still on the waiting list get an email saying they didn't get a place, and if so, when should it go out?

**A.** I haven't thought about that. Your call.

**Q51.** Who may look at past trips: any member, only those who went, or only organisers? And should members see the others who went, as first name and initial?

**A.** I haven't thought about that. Your call.

**Q52.** Do organisers need to see a history of each trip, showing who signed up, dropped out or was moved up, when, and whether an organiser did it for them?

**A.** Yes, for what organisers do. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q53.** What club name and sign-off should the emails use (for example "Anytown Walking Club", signed "The Secretary")?

**A.** The club name goes in the config as `club_name`. The wording, including the sign-off, is up to the secretary, who will edit it in the template files.

**Q54.** Besides the trip title, start time and how to drop out, is there anything the reminder email must say, such as what to bring or who to ring on the day?

**A.** I haven't thought about that. Your call.

**Q55.** Who will change the settings such as `reminder_days`, `late_window_hours` and `timezone`: a technical person editing a config file and restarting the server, or organisers who need to change them while it is running?

**A.** Someone edits `DATA_DIR/config.json` and restarts the server. It's read at start. The numbers will be argued about at the next committee meeting, so they mustn't be in the code.
