# Questions put to the client, and the client's answers

**Q1.** When someone drops out of a full trip, should the first person waiting get the place automatically (and be emailed), or be offered it and have to confirm within a time limit?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair and it's no work for the organiser.

**Q2.** If places are offered automatically, does that still apply close to the trip, such as the day before or the same morning, or is there a cut-off after which nobody is moved up?

**A.** In the last 24 hours it isn't given automatically. Everyone waiting is emailed and the first to accept gets it, with a `POST /trips/{id}/accept`. Someone moved up an hour before may never see the email, and the seat goes empty.

**Q3.** Is there a deadline for members to drop out or sign up (for example 48 hours before the start), and what should happen to a late drop-out?

**A.** No deadline except the start. Nobody can sign up once a trip has started. A late drop-out frees the place like any other.

**Q4.** How long before a trip should the reminder be sent?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the 24-hour rule starts. Keep both numbers in the config as `reminder_days` and `reminder_hour`.

**Q5.** Should the reminder go only to those with a place, or also to people on the waiting list and organisers?

**A.** Only people with a place. The ones waiting aren't going yet.

**Q6.** If someone gets a place after the reminder time has passed, should they get a reminder straight away?

**A.** Yes, send it to them straight away, once.

**Q7.** If an organiser moves a trip's date, should everyone keep their place or waiting position, and should the reminder be sent again for the new date?

**A.** I haven't thought about that. Your call.

**Q8.** Which changes to a trip should email people (title, date/time, number of places, cancellation), and should those on the waiting list be told too?

**A.** A cancellation emails everyone signed up or waiting. The trip stays in the list with `cancelled: true`, because a trip that vanishes makes people phone. I haven't thought about the other changes. Your call.

**Q9.** If an organiser reduces the places below the number already going, should the change be refused, should the last to sign up be moved to the top of the waiting list, or should the trip stay over-full?

**A.** The trip stays over-full and nobody is removed. It takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q10.** When an organiser increases the places, should people on the waiting list be moved up automatically in order?

**A.** Yes. They move up by the normal rules, in order, and each gets an email.

**Q11.** Should organisers be able to add or remove a particular member on a trip, or reorder the waiting list?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by sending `member_id`, and the member is emailed. Some members phone rather than use it. I haven't thought about reordering the waiting list. Your call.

**Q12.** Should organisers be emailed about anything, such as drop-outs (especially late ones) or a trip filling up?

**A.** I haven't thought about that. Your call.

**Q13.** Do members get an email for their own actions (confirming a sign-up, waiting position or drop-out), or only when something changes because of someone else?

**A.** I haven't thought about that. Your call.

**Q14.** When an organiser removes a member from the club, should they be dropped from future trips (moving others up), and should they be emailed about it?

**A.** Yes. Their places on future trips are freed and passed on to whoever's waiting. They're switched off, not deleted, and they get no email about it.

**Q15.** Is there a limit on how many upcoming trips one member can be signed up for, or any rule against overlapping trips?

**A.** I haven't thought about that. Your call.

**Q16.** If someone drops out and signs up again, do they go to the back of the queue?

**A.** Yes, they go to the back.

**Q17.** Can members see who else is going on a trip (names only, say), or should that stay visible to organisers only?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers mustn't get around.

**Q18.** Should members who aren't organisers see past and cancelled trips in the trip list, or only upcoming ones?

**A.** Upcoming trips, soonest first. Past ones are left out unless asked for. Cancelled trips stay in the list, marked cancelled.

**Q19.** Can organisers take a place on a trip themselves, counting towards the limit like any other member?

**A.** I haven't thought about that. Your call.

**Q20.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it works more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q21.** How long should a member stay logged in before needing a new link?

**A.** Ninety days.

**Q22.** Besides the first organiser, can any organiser add other organisers or remove them, including the first one?

**A.** I haven't thought about that. Your call.

**Q23.** Do you need any other details stored or shown to organisers for a trip or member, such as meeting point, description or emergency contact?

**A.** I haven't thought about that. Your call.

**Q24.** When a member is removed, should their name and phone number be erased, or kept in past trip records?

**A.** Kept. A removed member is switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q25.** What is the club's time zone (for example Europe/London), so that the 09:00 reminder and the times written in emails are right, including over clock changes?

**A.** Every time is in the club's own zone, set once in `config.json` as `timezone` with an IANA name. If it isn't set, use `Europe/London`. Everyone is in one place, so "9:00" must mean 9:00.

**Q26.** In the last 24 hours, if a place is free while people are still waiting and nobody has accepted it, can a member who isn't on the waiting list sign up and take it straight away, or must they join the back of the list?

**A.** I haven't thought about that. Your call.

**Q27.** When an organiser signs up a member who phones in and the trip is already full, should that member join the waiting list like anyone else, or can the organiser put them on the trip over the limit?

**A.** They join the waiting list like anyone else. The organiser is only signing up on their behalf with `member_id`, so it's first come, first served.
