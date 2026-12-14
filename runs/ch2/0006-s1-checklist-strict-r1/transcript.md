# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically (and be emailed), or be offered it and have to confirm within a time limit?

**A.** Automatically, and they're emailed. It's fair and it's no work for the organiser.

**Q2.** If places are handed out automatically, should that stop at some point before the trip (say 24 hours), so nobody is given a place too late to know about it?

**A.** Yes. In the last 24 hours nobody is moved up automatically. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`, because someone moved up an hour before may never see it. The hours are a setting, `late_window_hours`.

**Q3.** Is there a deadline after which members can no longer drop out themselves, and if so how long before the trip and what should happen to late cancellations?

**A.** I haven't thought about that. Your call.

**Q4.** Is there a time when sign-ups close (for example when the trip starts, or a day or two before), and should organisers be able to set it per trip?

**A.** Sign-ups close when the trip starts. Whether organisers can set it per trip I haven't thought about. Your call.

**Q5.** How long before a trip should the reminder go out, and should it be the same for every trip?

**A.** Two days before, at 09:00 club time, which gives time to fill a freed place before the 24-hour rule starts. It's one club setting rather than per trip: `reminder_days` and `reminder_hour` in the config.

**Q6.** Should people on the waiting list also get a reminder or any notice before the trip, or only those with a place?

**A.** Only those with a place. The reminder also says how to drop out.

**Q7.** If someone gets a place after the reminder time has already passed, should they get a reminder straight away or just the 'you have a place' email?

**A.** Send them the reminder straight away, once.

**Q8.** If an organiser reduces the number of places below the number already going, should the last people to sign up be moved to the front of the waiting list, should everyone keep their place, or should the change be refused?

**A.** Everyone keeps their place, because the tool doesn't throw anyone off a trip by itself. The trip is over-full, takes no more sign-ups, and the organiser sorts it out.

**Q9.** Which changes to a trip should email people (date/time, title, cancellation, place numbers), and should waiting-list members be told too?

**A.** A cancellation emails everyone signed up or waiting, and the trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone. For the other changes I haven't thought about it. Your call.

**Q10.** Besides login and reminder emails, should members get a confirmation email for things they do themselves, such as signing up or dropping out?

**A.** I haven't thought about that. Your call.

**Q11.** Should organisers be emailed about anything, such as a drop-out close to the trip or a trip filling up?

**A.** I haven't thought about that. Your call.

**Q12.** Can ordinary members see who else is going on a trip (names only, or phone numbers too), or is that for organisers only?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.", in a `going` list. Full names and phone numbers are for organisers only, and a member without a place sees only how many are going. Phone numbers must not get around.

**Q13.** Can organisers add or remove a particular member from a trip on their behalf (for example someone who phones in), and may they go over the place limit or jump the waiting list?

**A.** Yes, an organiser can sign a member up or drop them out by sending `member_id`, and the member is emailed, because some members phone. Going over the limit or jumping the list I haven't thought about. Your call.

**Q14.** Does an organiser who wants to walk sign up like any member and count towards the places?

**A.** I haven't thought about that. Your call.

**Q15.** Can any organiser manage any trip, or only the trips they created or lead?

**A.** Any organiser can manage any trip. Each trip has `contacts`, a list of organisers that starts as whoever made it and can be changed, and replies go to them.

**Q16.** When a member is removed from the club, should they be logged out, taken off all future trips (with the waiting list moving up), and have their personal details erased or kept for past-trip records?

**A.** They're switched off, not deleted. They can't log in, their places on future trips are freed and passed on, and past trips still show them, because the club wants its history.

**Q17.** If someone asks for a login link with an email that isn't a member, is it right to show the same reply and send nothing?

**A.** Yes, the same reply whether or not they're a member, and nothing sent. Otherwise anyone could find out who's in the club.

**Q18.** How long should a login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice.

**Q19.** How long should a member stay logged in before needing a new link?

**A.** Ninety days.

**Q20.** Do any members share an email address (couples or families), and if so does each need to sign up separately?

**A.** Every member has their own address. A second member with the same address is refused, and addresses are compared ignoring case and spaces.

**Q21.** Should members be able to bring guests or sign up someone else?

**A.** A member may bring one named guest per trip, sent as `guest_name`, and the guest takes a place. Partners come along, but more than one crowds members out. Only organisers sign up someone else, with `member_id`.

**Q22.** Can a member be on two trips at the same time or overlapping days, or should that be blocked?

**A.** I haven't thought about that. Your call.

**Q23.** Should past and cancelled trips still appear in the trip list for members, or only upcoming ones?

**A.** Past trips are left out unless asked for. Cancelled ones stay in the list marked `cancelled: true`, so nobody wonders where it went.

**Q24.** Do trips need other details for members, such as meeting point, description, difficulty or an end time, or a named leader?

**A.** I haven't thought about that. Your call.

**Q25.** Can a cancelled trip be reinstated, or would you just create a new one?

**A.** I haven't thought about that. Your call.

**Q26.** What time zone is the club in, so that dates and times in emails read correctly?

**A.** It's set once in the config as `timezone`, an IANA name, and it's `Europe/London` if it's not set. Every time sent and shown uses it, because 9:00 must mean 9:00.

**Q27.** How will you get your 200 existing members in: one at a time by an organiser, or do you need a bulk import?

**A.** An organiser adds members with `POST /members`, and nobody registers themselves. A bulk import I haven't thought about. Your call.

**Q28.** Should members be able to update their own name, phone or email, or only organisers?

**A.** I haven't thought about that. Your call.

**Q29.** Is there anything that limits who can join a trip, such as paid-up membership, or a cap on how many upcoming trips one person can book?

**A.** Only people an organiser has added as members can sign up, because the club knows its members. Paid-up status or a cap on bookings I haven't thought about. Your call.

**Q30.** How long should you keep personal data and trip history after a trip or after someone leaves?

**A.** When someone leaves they're switched off, not deleted, so past trips still show them. Beyond that I haven't thought about it. Your call.

**Q31.** If a member with a guest needs two places but only one is free (at sign-up or when the waiting list moves), should the pair wait together while the next person who fits gets it, should everyone behind them wait too, or should the member go alone?

**A.** The pair waits and keeps their turn at the front, and the next person who needs only one place gets it. An empty seat is worse than a skipped turn. The pair moves up when two places are free.

**Q32.** Can a member add or remove a guest after signing up, and if the trip is full when they add one, should they keep their own place and have only the guest wait?

**A.** Adding a guest is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full it's refused with a plain message and their booking stays as it was, because a guest never waits alone. Removing a guest I haven't thought about. Your call.

**Q33.** In the last 24 hours, if a place is free and people are waiting, can someone not on the waiting list sign up and take it, or is it held for those waiting until the trip starts?

**A.** I haven't thought about that. Your call.

**Q34.** Should members with a place see other people's guests in the `going` list, and if so in the same first-name-and-initial form?

**A.** I haven't thought about that. Your call.

**Q35.** If a trip's date or time changes after the reminder has gone out, should people get a fresh reminder for the new time?

**A.** I haven't thought about that. Your call.

**Q36.** If someone who was switched off rejoins the club, should an organiser be able to switch them back on with the same email and history?

**A.** I haven't thought about that. Your call.

**Q37.** You mentioned settings "in the config": do you already expect a particular file name and place for it (for example `config.json` in `DATA_DIR`)?

**A.** Yes, `config.json` in `DATA_DIR`, read at start, and every key is optional. The numbers will be argued about at the next committee meeting, so they mustn't be in the code.
