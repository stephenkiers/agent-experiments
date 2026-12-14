# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically (and be emailed), or be offered it and have to accept within a time limit? If offered, how long do they have?

**A.** They get it automatically and are emailed. It's fair and gives the organiser no work, so there's no offer to accept and no time limit.

**Q2.** Is there a cut-off after which members can no longer sign up or drop out themselves (for example, none, 48 hours before, or once the trip starts, or whenever an organiser decides)? What should happen to someone who needs to pull out after it?

**A.** The cut-off is when the trip starts; until then members can sign up or drop out themselves. Someone who tries to pull out after the start is refused with a plain message saying the trip has started, and the record still shows them as going. Money and reservations are the trip organiser's business, not the tool's.

**Q3.** If places free up close to the trip (say the day before or on the morning), should waiting people still be moved up automatically, or is there a cut-off? What should happen to the waiting list once the trip gets close or starts?

**A.** In the last 24 hours a freed place isn't given out automatically, because someone moved up an hour before may never see it. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it. The 24 hours is a setting, `late_window_hours`. I haven't thought about what happens to the waiting list once the trip starts. Your call.

**Q4.** Do any members share an email address (for example, couples or families)?

**A.** Every member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same address.

**Q5.** If an organiser reduces the number of places below the number already going, should the change be refused, should the latest sign-ups move to the front of the waiting list, or should everyone keep their place and the trip be over-full?

**A.** Everyone keeps their place and the trip is over-full. It takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q6.** If an organiser increases the places, should waiting members be moved up automatically in order and emailed?

**A.** Yes, they move up by the normal rules, in order, and are emailed.

**Q7.** If someone drops out and later signs up again, do they go to the back of the queue like anyone else?

**A.** Yes, they go to the back.

**Q8.** Should organisers be able to add or remove a particular member on a trip themselves (for example, for someone who phones in), even if the trip is full or sign-ups are closed?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, and the member is emailed, because some members phone. Put the member in the body as `member_id`. I haven't thought about overriding a full or closed trip. Your call.

**Q9.** Can members bring guests or non-members, or book a place for someone else? If so, how do they count towards places?

**A.** A member can bring one named guest per trip, and the guest takes a place, so the booking counts 2 in `places_taken`. Send the name as `guest_name` with the sign-up. More than one guest would crowd members out.

**Q10.** Do organisers who go on a trip take up one of the limited places like any other member, or are leaders counted separately?

**A.** I haven't thought about that. Your call.

**Q11.** Is there any limit on how many upcoming trips or waiting lists one member can be on, or a rule against overlapping or same-day trips?

**A.** I haven't thought about that. Your call.

**Q12.** Are there rules about who gets places, such as priority for those who missed out before, payment before a place is confirmed, or penalties for no-shows or late drop-outs, or is it strictly first come, first served?

**A.** Strictly first come, first served, so members can see where they stand.

**Q13.** Should ordinary members be able to see who else is going on a trip (names only, never phone numbers), or only the number of places taken?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Phone numbers and full names are for organisers only.

**Q14.** How long before a trip should the reminder be sent, and should there be more than one?

**A.** One reminder, 2 days before, at 09:00 club time. Two days leaves time to fill a freed place before the 24-hour rule starts. Keep both numbers in the config as `reminder_days` and `reminder_hour`.

**Q15.** Should people on the waiting list get the reminder or any pre-trip notice, or only those with a place?

**A.** Only those with a place.

**Q16.** If someone signs up or is moved off the waiting list after the reminder time has passed, should they get a reminder straight away or none?

**A.** Send them the reminder straight away, once.

**Q17.** If an organiser moves a trip's date or time, do people keep their places and waiting positions or must they confirm again? Should a new reminder be sent, even if one already went out for the old date?

**A.** I haven't thought about that. Your call.

**Q18.** Which changes to a trip (title, date or time, number of places, cancellation) should email members, and should the waiting list be told as well as those going?

**A.** Cancelling a trip emails everyone signed up or waiting. Ask me about specifics.

**Q19.** When a trip is cancelled, should both those going and those waiting be emailed, and can a cancelled trip ever be reinstated?

**A.** Yes, both those going and those waiting are emailed, and the trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone. I haven't thought about reinstating one. Your call.

**Q20.** Should members get an email confirming their own actions (signing up, joining the waiting list, dropping out), or only about changes made by others or by the system? Are there any emails you don't want?

**A.** I haven't thought about that. Your call.

**Q21.** Should organisers be emailed about anything, such as a late drop-out, a place freeing up close to the start or a trip filling up? If so, which events, and which organisers?

**A.** If a place is still empty a set number of hours before the start, the trip's contacts are emailed. That's a setting, `empty_place_alert_hours`, 6 unless changed. I haven't thought about the other events.

**Q22.** When a member is removed from the club, should they be taken off all upcoming trips (promoting people from the waiting list) and logged out at once, and should they be emailed about it?

**A.** They're switched off, not deleted, so they can't log in, and their places on future trips are freed and passed on to those waiting by the usual rules. The removed member gets no email.

**Q23.** After a member is removed, should their past trip history be kept, or their personal details erased?

**A.** Keep it. Past trips still show them, because the club wants its trip history.

**Q24.** Can there be several organisers, all equally able to manage every trip and to add or remove members and other organisers (including giving or removing the organiser role), or should a trip be managed only by whoever leads it?

**A.** Any organiser can do anything on any trip. Each trip has a list of `contacts` chosen from the organisers, which starts as whoever made it and can be changed with `PATCH /trips/{id}`.

**Q25.** How will your existing 200 members be loaded: added one at a time by organisers, or imported in bulk from an existing list or spreadsheet (and in what format)?

**A.** Organisers add them with `POST /members`; nobody registers themselves. I haven't thought about a bulk import from a spreadsheet. Your call.

**Q26.** Besides title, start time and places, do trips need other details shown on screen and in emails, such as meeting point, description, difficulty, end time or cost?

**A.** I haven't thought about that. Your call.

**Q27.** Should cancelled and past trips still appear in the trip list for members (cancelled ones marked as such), or only upcoming ones?

**A.** Cancelled trips stay in the list marked cancelled. Past trips are left out unless asked for, and the list runs soonest first.

**Q28.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q29.** How long should a member stay logged in before needing a new link (for example, 30 days)?

**A.** 90 days.

**Q30.** What time zone and date format should be used for trip times in emails (for example, UK time)?

**A.** The club's own time zone, set once as `timezone` in the config, `Europe/London` if absent, with times written 24-hour as HH:MM. Everyone is in one place, so "9:00" must mean 9:00.

**Q31.** Can organisers edit a member's name, phone number or email after they've been added, and can members update their own details?

**A.** I haven't thought about that. Your call.

**Q32.** Should any organiser see members' phone numbers for every trip, or are there other privacy limits, such as hiding them after the trip?

**A.** Yes, any organiser can see them on any trip. Phone numbers are for organisers only. I haven't thought about hiding them after the trip.

**Q33.** Can members sign up as soon as a trip is created, or should sign-ups open at a set date and time?

**A.** I haven't thought about that. Your call.

**Q34.** Should all members be emailed when a new trip is posted?

**A.** I haven't thought about that. Your call.

**Q35.** Do you need to record attendance or no-shows after a trip, with any consequences for future sign-ups?

**A.** I haven't thought about that. Your call.

**Q36.** If a removed member is added again with the same email, should they be treated as a brand new member with no old sign-ups?

**A.** I haven't thought about that. Your call.

**Q37.** If only one place is free and the first person waiting has a guest (so needs two), should the next single person get it, should it be held until a second place is free, or should the first person be offered it without their guest?

**A.** The next single person gets it, and the pair stays first in line for when two places are free. An empty seat is worse than a skipped turn.

**Q38.** If only one place is free and a member asks to sign up with a guest, should both join the waiting list, should the member take the place without the guest, or should the request be refused so they can choose to come alone?

**A.** I haven't thought about that. Your call.

**Q39.** In the last 24 hours, while a freed place is unclaimed and people are still waiting, can a member who isn't on the waiting list take it with an ordinary sign-up, or is it reserved for those waiting (and if so, until when)?

**A.** I haven't thought about that. Your call.

**Q40.** Can a member add, remove or rename their guest after signing up without losing their own place or queue position, and if adding a guest isn't possible because the trip is full, what should happen?

**A.** Adding a guest is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full, it's refused with a plain message and their booking stays as it was, because a guest never waits alone. I haven't thought about removing or renaming a guest. Your call.

**Q41.** When an organiser changes a trip's date or time, title, or number of places, which of these changes should send an email, and should it go to those going, those waiting, or both?

**A.** I haven't thought about emails for a new date, time or title. Your call. If the places go up, the people moved up from the waiting list get the usual email.

**Q42.** If a trip's date or time moves, should everyone keep their place and queue position, and should people get a fresh reminder for the new date even if one was already sent?

**A.** I haven't thought about that. Your call.

**Q43.** Should the empty-place alert to trip contacts cover any unfilled place (including a trip that never filled), or only a place someone gave up that nobody has taken, and should it be skipped while people waiting are still being offered it?

**A.** It's sent when a place is still empty `empty_place_alert_hours` before the start. It isn't skipped while people are waiting, because their offer stays open until the trip starts anyway. I haven't thought about a trip that never filled. Your call.

**Q44.** Should the empty-place alert be sent only once per trip or each time a place becomes free, including a place that first frees up after the 6-hour mark?

**A.** I haven't thought about that. Your call.

**Q45.** When an organiser signs someone up to a full or already started trip, should it be refused or waiting-listed as normal, or can the organiser force them into a place (over-filling it)?

**A.** A trip that has started is refused, even for an organiser, because nobody joins part-way. I haven't thought about forcing someone on to a full trip. Your call.

**Q46.** Should an organiser who goes on a trip take up one of the limited places like any other member?

**A.** I haven't thought about that. Your call.

**Q47.** Should members with a place see other people's guests in the `going` list, and if so how (for example, shortened like members' names or "guest of Mary O."), or should they see only that there is a guest or a count?

**A.** I haven't thought about that. Your call.

**Q48.** Should members be able to see who a trip's contacts are (name, and perhaps phone or email), on the trip page or in the reminder, so they can reach someone on the day or in an emergency?

**A.** I haven't thought about that. Your call.

**Q49.** Do you want members emailed to confirm their own actions (signing up, joining the waiting list, dropping out), or only about things done by others or by the system, and should all members be emailed when a new trip is created?

**A.** I haven't thought about confirmation emails for a member's own actions, or about emailing everyone when a new trip is created. Your call.

**Q50.** Should trips carry any extra details, such as a meeting point or description, to show on screen and in emails?

**A.** I haven't thought about that. Your call.

**Q51.** Can organisers correct a member's name, phone or email after adding them, and can members update their own details?

**A.** I haven't thought about that. Your call.
