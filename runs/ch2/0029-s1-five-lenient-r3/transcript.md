# Questions put to the client, and the client's answers

**Q1.** Is there anything about how the club does things today, such as priority for certain members or penalties for no-shows, that the service needs to follow?

**A.** No priority for anyone. It's first come, first served, and members should be able to see where they stand. As for penalties for no-shows, I haven't thought about that. Your call.

**Q2.** When a place frees up on a full trip, should the first person waiting get it automatically, or be offered it and have to accept within a time limit (and if so, how long)?

**A.** Automatically. The first person waiting gets the place and is emailed, because that's fair and makes no work for the organiser. The exception is the last 24 hours before a trip. Then everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it, since someone moved up an hour before may never see the email.

**Q3.** Is there a cut-off for dropping out (e.g. 48 hours before the start), and if so, what happens to someone who needs to pull out after it: are they refused, or allowed but flagged to the organiser?

**A.** No cut-off. Dropping out just frees the place for the next person, and I'd rather they tell us late than not at all.

**Q4.** Is there a cut-off before a trip after which members can no longer sign up or join the waiting list, or be moved up from it?

**A.** Nobody can sign up once the trip has started. In the last 24 hours, nobody is moved up automatically. Everyone waiting is emailed and the first to accept gets the place, because someone moved up at the last minute might never see it.

**Q5.** Can organisers add or remove a particular member on a trip on their behalf (e.g. for someone who phones in), and if so, may they exceed the places limit or jump the waiting list?

**A.** Yes. Some members phone, so an organiser can sign a member up or drop them out by sending their `member_id`, and the member gets an email about it. Whether they can go over the limit or jump the list, I haven't thought about that. Your call.

**Q6.** If an organiser reduces the number of places below the number already going, should the change be refused, the latest sign-ups be moved to the front of the waiting list, or everyone keep their place with the trip over-full?

**A.** Everyone keeps their place and the trip is over-full. It takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q7.** If an organiser increases the number of places, should waiting people be moved up automatically in order and emailed?

**A.** Yes. They move up by the normal rules, in order, and each gets an email.

**Q8.** Can members bring guests or sign up someone else (such as a partner or non-member), or is it strictly one place per member? If guests are allowed, do they take up places?

**A.** A member can bring one guest per trip, no more, because partners come along but more than that crowds members out. The guest is named and takes a place. Send it as `guest_name`, and a booking with a guest counts as 2 in `places_taken`.

**Q9.** Who may see who else is going on a trip: can ordinary members see names, or only the number of places taken and their own status, with phone numbers visible to organisers only?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place only sees how many are going. Full names and phone numbers are for organisers only, because phone numbers must not get around.

**Q10.** Can any organiser manage any trip, or only the organiser who created it (or a named leader)?

**A.** Any organiser can do anything on any trip. Each trip has its own list of `contacts`, picked from the organisers and set with `PATCH /trips/{id}`. It starts as the organiser who made the trip.

**Q11.** Do organisers sign up for trips like any other member, using up a place, and should a trip's leader automatically count towards the limit?

**A.** I haven't thought about that. Your call.

**Q12.** Which changes should send an email (e.g. title, date or start time, number of places, cancellation, being moved on or off the waiting list, being removed), and should each go to those going, those waiting, or both?

**A.** If a trip is cancelled, everyone going or waiting gets an email. If someone is moved up from the waiting list, they get an email. If an organiser signs a member up or drops them out, that member gets an email. Ask me about specifics.

**Q13.** If a trip's date or start time changes, should everyone keep their place, and should a new reminder be sent for the new time even if one has already gone out?

**A.** I haven't thought about that. Your call.

**Q14.** Can a cancelled trip ever be reinstated?

**A.** I haven't thought about that. Your call.

**Q15.** How long before a trip should the reminder go out (and at what time of day), and should there be only one or more than one?

**A.** Just one reminder, two days before, at 09:00 club time. Two days leaves time to fill a freed place before the 24-hour rule kicks in. Make those numbers settings, `reminder_days` and `reminder_hour`, because the committee will argue about them.

**Q16.** Should people on the waiting list get a reminder or any other message at that point, or only those with a place?

**A.** Only those with a place get the reminder. People who are waiting don't.

**Q17.** If someone signs up or gets a place after the reminder time has already passed, should they get the reminder straight away or not at all?

**A.** Send it to them straight away, once.

**Q18.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only when something happens that they didn't do themselves?

**A.** I haven't thought about that. Your call.

**Q19.** Should organisers be emailed about anything, such as a late drop-out or a trip filling up, and if so, which events and which organisers?

**A.** I haven't thought about that. Your call.

**Q20.** What time zone are the club's trips in, so that emails show the correct dates and times (e.g. UK time with summer time)?

**A.** UK time, Europe/London, which handles summer time. Set it once in config.json as `timezone` and use it everywhere times are sent or shown, written as 24-hour HH:MM. Everyone is in one place, so 9:00 has to mean 9:00.

**Q21.** When a member is removed from the club, should they be dropped from all upcoming trips straight away (with waiting people moved up), and should they or anyone else be emailed?

**A.** Yes. Their places on upcoming trips are freed and passed on to people waiting by the usual rules. The removed member gets no email.

**Q22.** When a member is removed, should their past trip records and personal details be kept or erased?

**A.** Kept. They're switched off, not deleted, and past trips still show them, because the club wants its trip history.

**Q23.** Is there a limit on how many upcoming trips one member can be signed up or waiting for, or any rule against trips on the same day or overlapping?

**A.** I haven't thought about that. Your call.

**Q24.** If someone drops out and later signs up again, do they simply go to the back of the queue?

**A.** Yes, they go to the back.

**Q25.** Should there be a limit on the size of a waiting list?

**A.** I haven't thought about that. Your call.

**Q26.** Once a trip has started, should sign-ups, drop-outs and organiser edits all be refused?

**A.** Sign-ups are refused once it's started, and nobody joins part-way. A drop-out is refused too, with a plain message saying the trip has started, and they still show as going. Money and the rest are the trip organiser's business. As for organiser edits after the start, I haven't thought about that. Your call.

**Q27.** Should the trip list show past and cancelled trips (marked as cancelled), or only upcoming ones?

**A.** Trips are listed soonest first, and past trips are left out unless someone asks for them. A cancelled trip stays in the list marked with `"cancelled": true`, because a trip that vanishes makes people phone.

**Q28.** Do trips need any other details in listings or emails, such as a description, meeting point, difficulty, end time or cost?

**A.** I haven't thought about that. Your call.

**Q29.** Do you have an existing member list to import (and if so, in what format), or will organisers add members one at a time through the service?

**A.** Organisers add the members with `POST /members`. Nobody registers themselves, because open sign-up invites strangers onto trips. As for importing an existing list, I haven't thought about that. Your call.

**Q30.** Can two members share one email address (e.g. a couple), or is each email address one person?

**A.** Each member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same one.

**Q31.** Who can create organisers, edit member details or promote a member to organiser, and can an organiser's role be changed or removed later (including protecting the first or last organiser from deletion)?

**A.** I haven't thought about that. Your call.

**Q32.** Do members need to see or change their own name and phone number?

**A.** I haven't thought about that. Your call.

**Q33.** If a removed member's email address is added again, should it restore the old record or create a fresh one?

**A.** I haven't thought about that. Your call.

**Q34.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it should work more than once. Members open email days late and click twice, and there's nothing here worth stealing.

**Q35.** How long should a member stay logged in before needing a new link?

**A.** 90 days.

**Q36.** When someone asks for a login link with an email that isn't a member's, is it right to reply the same as usual and send nothing?

**A.** Yes. The reply should be exactly the same whether or not the address is a member's, otherwise anyone can find out who's in the club. If it isn't a member's address, no mail is sent and no member is created.

**Q37.** If a member plus guest is first on the waiting list and only one place frees up, should we hold it until two are free (so everyone behind waits too), pass it to the next person waiting who fits, or offer it to the member without the guest? Does the same rule apply in the last 24 hours?

**A.** Don't hold it. The place goes to the next person waiting who fits, so a single goes ahead, and the pair stays first in line for when two are free. If only member-plus-guest bookings are waiting, offer the place to them one at a time in waiting order. Each has `claim_hours` (24 unless changed) to take it without the guest, and nobody else can take it while it's held. In the last 24 hours that's different: everyone waiting is emailed and the first to accept gets it.

**Q38.** In the last 24 hours, if a place is free but people are still waiting, can a member who isn't on the list take it by signing up, or is it reserved for those waiting to accept?

**A.** I haven't thought about that. Your call.

**Q39.** If a member signs up with a guest when only one place is left, should both go on the waiting list, or can the member take the place while the guest waits?

**A.** They both go on the waiting list together as one booking. A guest never holds a place on their own.

**Q40.** Can a member add, remove or rename a guest after booking without losing their own place or spot in the queue? If they add a guest when the trip is full, should only the guest wait, or can't the guest be added at all?

**A.** Removing or renaming a guest I haven't thought about, so that's your call. Adding a guest when the trip is full is refused with a plain message, and the booking stays as it was, because a guest never waits alone. Adding a guest later is just a second `POST /trips/{id}/signup` with `guest_name`.

**Q41.** Apart from cancellations and moves off the waiting list, which trip changes (date, start time, title, number of places, contacts) should send an email, and should it go to those going, those waiting, or both?

**A.** I haven't thought about that. Your call.

**Q42.** Should ordinary members see a trip's contacts (on the trip or in emails such as the reminder), and if so which details: first name and initial, full name, phone number, email address?

**A.** I haven't thought about that. Your call.

**Q43.** Should a trip's contacts be emailed about things that happen on that trip, such as drop-outs?

**A.** I haven't thought about that. Your call.

**Q44.** Should members with a place see other people's guests in the going list, and if so how should a guest appear (e.g. their own first name and initial, such as "Sam T.", or "guest of Mary O.")?

**A.** I haven't thought about that. Your call.
