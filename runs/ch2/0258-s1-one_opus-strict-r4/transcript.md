# Questions put to the client, and the client's answers

**Q1.** When someone drops out of a full trip, should the first person on the waiting list be moved into the place automatically, or only offered it (and if offered, how long do they have to accept)?

**A.** Moved in automatically, and they get an email telling them. It's fair and it's no work for the organiser.

**Q2.** How long before a trip should the reminder email go out (e.g. 24 hours), and should it go to people on the waiting list as well as those going?

**A.** Two days before, at 09:00 club time, and only to people who have a place, with a line on how to drop out. Two days leaves time to fill a freed seat. Put the numbers in config.json as `reminder_days` and `reminder_hour`, because the committee will argue about them.

**Q3.** If an organiser reduces a trip's places below the number already going, what should happen to the people who no longer fit: moved to the front of the waiting list, kept as going, or should the change be refused?

**A.** Kept as going. Nobody is removed. The trip is just over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** If an organiser increases a trip's places, should people on the waiting list be moved into the new places automatically, in order?

**A.** Yes. They move up by the normal rules, in order, and each gets an email.

**Q5.** Can members sign up, drop out or join the waiting list after the trip has started, and is there any cut-off before the start (e.g. no signups or dropouts within 24 hours)?

**A.** Once it's started, nobody signs up and nobody drops out. A drop-out then is refused with a plain message saying the trip has started, and they still show as going. I haven't thought about a cut-off before the start. Your call.

**Q6.** If a trip's start time is changed, should everyone going and waiting be emailed, and should the reminder be rescheduled to match the new time (including sending again if one was already sent)?

**A.** I haven't thought about that. Your call.

**Q7.** When a trip is cancelled, should everyone going and waiting get an email, and should the cancelled trip still appear in GET /trips (marked cancelled) or disappear?

**A.** Yes, everyone going or waiting gets an email. The trip stays in the list with `cancelled: true`. A trip that vanishes makes people phone.

**Q8.** When a member is deleted, should their place on any trips be freed (moving up the waiting list), and should they be told by email?

**A.** They aren't deleted, they're switched off. Their places on future trips are freed and passed on the usual way. They don't get an email.

**Q9.** Which changes should trigger an email to a member: e.g. signing up, being put on the waiting list, moving off the waiting list into a place, dropping out, trip changed, trip cancelled? Any you'd leave out?

**A.** Anyone who gets a place off the waiting list must be emailed. That's the one that strands people if it's missed. Ask me about specifics.

**Q10.** How long should a login link stay valid, and can it be used only once?

**A.** Seven days, and it can be used more than once. They open mail days late and click twice, and there's nothing here worth stealing.

**Q11.** How long should a login session last before the member has to log in again?

**A.** Ninety days.

**Q12.** If someone requests a login link for an email that isn't a member, should we silently do nothing (still answering 200) so outsiders can't tell who is a member?

**A.** Yes. Give exactly the same reply either way, same status and same body, so nobody can find out who's in the club.

**Q13.** Should organisers be able to sign up for trips themselves like any member?

**A.** I haven't thought about that. Your call.

**Q14.** Should GET /trips show all trips including past and cancelled ones, or only upcoming ones, and in what order?

**A.** Soonest first. Leave past trips out unless someone asks for them. Cancelled trips stay in, marked cancelled.

**Q15.** Should a member be able to see, in the trip details, whether they themselves are going or waiting and their waiting position?

**A.** Yes. They should see whether they're going, waiting with their own position, offered, or none, under `me` with a `status` and a `position` when waiting. They aren't shown how long the list is or who's on it.

**Q16.** Should ordinary members see the names of others going on a trip, or is that (and phone numbers) for organisers only?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.". Full names and phone numbers are for organisers only. A member without a place sees only how many are going.

**Q17.** If a member already going or waiting signs up again, should it be refused with an error or just return their current status?

**A.** Just return their current state with a 200, same place and same position. They click twice, and an error makes them phone.

**Q18.** Should one member be limited in how many trips they can be on at once, or be prevented from signing up for trips that overlap in time?

**A.** I haven't thought about that. Your call.

**Q19.** If someone on the waiting list drops out, should others below them move up and be told their new position by email?

**A.** The positions close up, with no gaps. I haven't thought about emailing them their new position. Your call.

**Q20.** Is there a maximum length for the waiting list, or can it grow without limit?

**A.** I haven't thought about that. Your call.

**Q21.** When a member is deleted, should their past trip history be kept (e.g. for records) or removed entirely, and can the same email be added again later?

**A.** Kept. They're switched off, not deleted, and past trips still show them, because the club wants its history. I haven't thought about adding the same email again. Your call.

**Q22.** Can a deleted or removed organiser be the last organiser, or should the service refuse to remove the last organiser?

**A.** I haven't thought about that. Your call.

**Q23.** Can an organiser edit or cancel a trip that has already started or finished?

**A.** I haven't thought about that. Your call.

**Q24.** Should a cancelled trip be restorable, or is cancelling final?

**A.** I haven't thought about that. Your call.

**Q25.** Must phone be provided when adding a member, and should emails be treated as case-insensitive (Bob@x.com same as bob@x.com)?

**A.** I haven't thought about whether phone is required. Your call. Emails, yes: compare them ignoring case and spaces, so Bob@x.com is bob@x.com.

**Q26.** Should two members be allowed to share the same email address (e.g. a couple), or must every email be unique?

**A.** Every member has their own address. A second member with the same address is refused.

**Q27.** Should organisers be able to add or remove a specific member to/from a trip on their behalf (e.g. someone who phoned in)?

**A.** Yes, because some members phone. The organiser sends `member_id` in the sign-up or drop-out, and the member gets an email. A member can't do that for someone else.

**Q28.** Is it acceptable for trip places to be zero (e.g. waiting-list only), and is there an upper limit on places?

**A.** I haven't thought about that. Your call.

**Q29.** Should organisers get any emails themselves, e.g. when someone drops out close to the trip date?

**A.** I haven't thought about that. Your call.

**Q30.** What should the 'from' name or sign-off in emails be (e.g. club name), and do you have wording preferences for the emails?

**A.** Plain text, from a person and not a no-reply, with replies going to the trip's contacts, which is `reply_to` on each mail. On wording, keep each kind of mail in its own file under `templates/` so the secretary can reword them without touching code.

**Q31.** Q15 lists 'offered' as a possible status, but Q1 says people move off the waiting list automatically. Is there a case where a place is only offered rather than given, and if so, when and for how long?

**A.** Yes, in the last 24 hours before a trip. Then a freed place isn't given to anyone. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept` and an empty body. Someone moved up an hour before might never see it, and the seat goes empty.

**Q32.** What time zone is 'club time' for the 09:00 reminder (for example Europe/London, with summer time), and should it go in config.json?

**A.** The club's own time zone, set once, and every time sent or shown uses it. Put it in config.json as `timezone`, an IANA name, with `Europe/London` if it's not set. Everyone's in one place, so 9:00 has to mean 9:00.

**Q33.** Who are a trip's 'contacts' for reply_to? Is it the organiser who created the trip, a list the organiser sets on the trip, or a fixed club address? What field name should organisers use to set it?

**A.** A list of organisers on the trip, called `contacts` and holding organiser member ids, set with `PATCH /trips/{id}`. It starts as the organiser who made the trip and can be changed, and replies go to all of them. If none are left, replies go to the `club_contact` address in config.json.

**Q34.** What address and name should emails come from? Is it one fixed person for the whole club (set in config.json), or the trip's contact?

**A.** I haven't thought about that. Your call.

**Q35.** Apart from moves off the waiting list and cancellations, which of these should send an email: joining (going), joining the waiting list, dropping out, a change to the trip's start time, a change to the trip's title?

**A.** I haven't thought about those. Your call.

**Q36.** If someone gets a place after the reminder time has already passed (late sign-up or a move off the waiting list within the two days), should they get the reminder straight away, or does the move-up email count as enough?

**A.** Send them the reminder straight away, once.

**Q37.** How should a client ask GET /trips to include past trips? For example `GET /trips?past=true`, or something else?

**A.** I haven't thought about that. Your call.

**Q38.** When an organiser signs up a member on their behalf and the trip is full, should that member go on the waiting list like anyone else, or can the organiser give them a place over the limit?

**A.** Waiting list like anyone else. First come, first served.

**Q39.** Can someone on the waiting list still leave it after the trip has started, or is the waiting list frozen too?

**A.** I haven't thought about that. Your call.

**Q40.** Should a switched-off member be able to log in at all, and should their existing sessions stop working straight away?

**A.** No, a switched-off member can't log in. I haven't thought about sessions they already have. Your call.

**Q41.** Should organisers be able to switch a member back on, or re-add the same email, with their history kept?

**A.** I haven't thought about that. Your call.

**Q42.** For the 'Mary O.' display, should it be the first word of the name plus the initial of the last word? What should be shown for someone with only one name?

**A.** Yes, the first word of the name and the first letter of the last word, so "Mary O.". Someone with only one name is shown with that name as it is.
