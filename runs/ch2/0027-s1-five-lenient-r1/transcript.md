# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically (and be emailed), or be offered it and have to accept within a time limit (and if so, how long before it passes to the next person)?

**A.** Automatically: the first person waiting gets the place and is emailed. It's fair and it's no work for the organiser. In the last 24 hours it's different: everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before might never see the email, and the seat would go empty.

**Q2.** Is there a cut-off for dropping out (e.g. 48 hours before the start), and if so, what happens to someone who needs to pull out after it?

**A.** I haven't thought about that. Your call.

**Q3.** When do sign-up and moving up from the waiting list close: at the trip's start time, or a set time before it?

**A.** At the trip's start time. Nobody can sign up once it has started.

**Q4.** If an organiser reduces the places below the number already going, should the change be refused, should the latest sign-ups move to the front of the waiting list, or should everyone keep their place?

**A.** Everyone keeps their place. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q5.** Can organisers add or remove a particular member on a trip themselves (for example, someone who phones in), and if so, can they go over the limit?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by passing `member_id`, and the member is emailed. Some members phone. Whether that can go over the limit I haven't thought about. Your call.

**Q6.** Which changes to a trip should be emailed (date/time, title, number of places, cancellation), and should people on the waiting list get them as well as those going?

**A.** A cancellation goes to everyone signed up or waiting, and the trip stays in the list marked `cancelled: true`. A trip that vanishes makes people phone. The other changes I haven't thought about. Your call.

**Q7.** How long before a trip should the reminder be sent, and should it be the same for every trip?

**A.** Two days before, at 09:00 club time. It's one club-wide setting, `reminder_days` and `reminder_hour` in the config, so it's the same for every trip. Two days leaves time to fill a freed place before the last 24 hours start.

**Q8.** Should people on the waiting list get any reminder, or only those with a place?

**A.** Only those with a place. The reminder is one email, and it says how to drop out.

**Q9.** If someone signs up or gets a place after the reminder time has passed, should they get a reminder straight away?

**A.** Yes. Send it to them straight away, just the once.

**Q10.** If a trip's date or time changes after the reminder has been sent, should a new reminder go out for the new time?

**A.** I haven't thought about that. Your call.

**Q11.** If a trip's date is moved, should everyone keep their place?

**A.** I haven't thought about that. Your call.

**Q12.** If an organiser increases the number of places, should waiting members be moved up automatically in order?

**A.** Yes. They move up by the normal rules, and each one gets an email.

**Q13.** Is the waiting list strictly first come, first served, or can organisers reorder it?

**A.** First come, first served. That's the fair part, and members can see where they stand. Whether organisers can reorder it I haven't thought about. Your call.

**Q14.** If someone drops out and then signs up again, do they go to the back of the queue?

**A.** Yes, back of the queue.

**Q15.** What should ordinary members see about who else is going or waiting: only the numbers, or names too (never phone numbers)?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in the `going` list. A member without a place sees only how many are going. Nobody but organisers sees anything about who's waiting or how many, and phone numbers and full names are for organisers only, because phone numbers mustn't get around.

**Q16.** Should ordinary members see their own status on each trip, including their waiting-list position?

**A.** Yes. Put it under `me` with a `status`: going, waiting, offered or none. When they're waiting, add their `position`. That's how they see where they stand.

**Q17.** Can members bring guests or sign up someone else (such as a partner without email), and do those people take up places?

**A.** One guest per trip, named with `guest_name`, and the guest takes a place. Partners come along, but more than one guest crowds members out.

**Q18.** Is there a limit on how many trips a member can be signed up or waiting for, or any rule about trips that overlap or fall on the same day?

**A.** I haven't thought about that. Your call.

**Q19.** Do organisers go on trips themselves, and if so, do they sign up and take up places like any other member?

**A.** I haven't thought about that. Your call.

**Q20.** When a member is removed from the club, should they be dropped from all upcoming trips (with the waiting list moving up), and should they or the organisers be emailed about it?

**A.** Yes. Their places on future trips are freed and passed on by the usual rules, so the waiting list moves up. The removed member gets no email. Whether organisers are told I haven't thought about. Your call.

**Q21.** Should members get an email confirming their own actions (signing up, joining the waiting list, dropping out), or only about things done to them, such as moving up from the waiting list?

**A.** Moving up from the waiting list gets an email, and so does anything an organiser does on their behalf. Confirmations of their own actions I haven't thought about. Your call.

**Q22.** Should organisers be emailed about anything, such as a late drop-out, a trip filling up or someone moving up from the waiting list, and if so, which organisers?

**A.** I haven't thought about that. Your call.

**Q23.** Can any organiser manage every trip and add or remove other organisers, or should some of that be limited to the first organiser or the trip's creator?

**A.** Any organiser can do anything on any trip. We're six volunteers covering for each other. Adding or removing organisers I haven't thought about. Your call.

**Q24.** Besides title, start time and places, do trips need other details (meeting point, description, difficulty, cost, end time), and should these appear in emails?

**A.** I haven't thought about that. Your call.

**Q25.** What time zone is the club in (for example, UK time), so that dates and times in emails are shown correctly?

**A.** UK time. Set it once as `timezone` in the config, `Europe/London`. Everyone's in one place, so "9:00" must mean 9:00.

**Q26.** Do you have an existing member list that needs importing in bulk (and in what format), or will organisers add members one at a time?

**A.** I haven't thought about that. Your call.

**Q27.** Do any members share an email address (such as couples), and if so, how should they log in and be told apart?

**A.** Every member has their own address. A second member with the same address is refused, and addresses are compared ignoring case and spaces.

**Q28.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. They open mail days late and click twice, and nothing here is worth stealing.

**Q29.** How long should a member stay logged in before needing a new link?

**A.** 90 days.

**Q30.** If someone requests a login link for an email that isn't a member's, is it fine to reply as normal and send nothing?

**A.** Yes. Give the same reply whether or not it's a member, otherwise anyone can find out who's in the club.

**Q31.** Should organisers be able to edit members' details and give or remove organiser rights later, and should members be able to update their own name and phone number?

**A.** I haven't thought about that. Your call.

**Q32.** Should past and cancelled trips still appear in the trip list (with cancelled ones marked), or only upcoming ones?

**A.** Past trips are left out unless someone asks for them, with the soonest first. Cancelled trips stay in the list marked `cancelled: true`, because a trip that vanishes makes people phone.

**Q33.** When a member is removed, should their personal details and trip history be erased or kept for the club's records?

**A.** Kept. They're switched off, not deleted, so they can't log in, but past trips still show them. The club wants its trip history.

**Q34.** Is payment or a deposit involved for any trips that the service needs to charge or track?

**A.** I haven't thought about that. Your call.

**Q35.** Can members sign up as soon as a trip is created, or does sign-up open at a set time or give some people priority?

**A.** I haven't thought about that. Your call.

**Q36.** Should all members be emailed when a new trip is posted?

**A.** I haven't thought about that. Your call.

**Q37.** Can a cancelled trip be reinstated, or would an organiser just create a new one?

**A.** I haven't thought about that. Your call.

**Q38.** Can a removed member be added again later with the same email, and should their old history come back?

**A.** I haven't thought about that. Your call.

**Q39.** Do organisers need to record who actually turned up, or penalise no-shows and repeated late drop-outs?

**A.** I haven't thought about that. Your call.

**Q40.** Do you want a record of who did what and when (sign-ups, drop-outs, organiser changes) that organisers can check in case of disputes?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q41.** If a member with a guest reaches the top of the waiting list (or accepts a last-24-hours offer) and only one place is free, should they keep their spot while the next person who fits gets it, should the place be held until two are free, or should the member take it and the guest keep waiting?

**A.** They keep their spot at the top, and the next person behind them who needs just one place gets it. When two places are free, the pair moves up. An empty seat is worse than a skipped turn.

**Q42.** If a member signs up with a guest and only one place is free, should the member take it and the guest wait, should both wait, or should the sign-up be refused?

**A.** Both wait, together as one booking. A guest never holds a place on their own, so the member and guest only go when there's room for the two of them.

**Q43.** In the last 24 hours, when a place is free and people are waiting but nobody has accepted it yet, can a member who isn't on the waiting list sign up and take it, or must they join the list and be offered it along with the others?

**A.** I haven't thought about that. Your call.

**Q44.** Can a member who is already going or waiting add or remove their guest later without losing their own place or spot in the queue, and if they add a guest when the trip is full, where does the guest wait?

**A.** Adding a guest when the trip is full is refused with a plain message, and their booking stays as it was. The guest never waits on their own. Adding one is just a second `POST /trips/{id}/signup` with `guest_name`. The rest of it I haven't thought about, so that's your call.

**Q45.** In the last 24 hours, if nobody on the waiting list accepts a freed place, does it stay reserved for them until the trip starts or open to anyone after some time, and does someone who joins the list after the offer went out get the offer too?

**A.** It stays open to whoever accepts first until the trip starts. If the place is still empty a set number of hours before the start, the trip's contacts are emailed. That's `empty_place_alert_hours` in the config, 6 unless changed. Whether someone who joins the list after the offer went out gets it too, I haven't thought about. Your call.

**Q46.** Should the same offer-and-accept rule apply to every free place in the last 24 hours, however it became free, including places already free when the window begins and those created by an organiser adding someone or raising the number of places?

**A.** I haven't thought about that. Your call.

**Q47.** Should members who have a place see other people's guests in the `going` list, and if so in what form (for example "Sam P." or "Guest of Mary O."), given that organisers see full names?

**A.** I haven't thought about that. Your call.

**Q48.** How should someone ask for past trips, for example `GET /trips?past=true`, and should that return past trips only or past and upcoming together?

**A.** I haven't thought about that. Your call.

**Q49.** What should each `GET /log` entry look like, or is any list under `{"entries": [...]}` showing who did what, to whom, on which trip and when fine?

**A.** Not `entries`. Use `{"log": [...]}`, where each entry has `at`, `by`, `action`, `member` and `trip_id`, with `by` and `member` as email addresses. Someone has to be able to check who did what when a member disputes it.

**Q50.** Where should the club settings (`timezone`, `reminder_days`, `reminder_hour`) live, for example in a `config.json` in the repository root or in `DATA_DIR`, or do you already have a file format?

**A.** In `DATA_DIR/config.json`, not in the code, and every key is optional: `timezone` defaults to `Europe/London`, `reminder_days` to 2 and `reminder_hour` to 9. The numbers will be argued about at the next committee meeting.
