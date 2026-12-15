# Questions put to the client, and the client's answers

**Q1.** When a place opens up (someone drops out or places are increased), should the first person on the waiting list be promoted automatically and emailed, or should an organiser confirm it?

**A.** Automatically. The first person waiting gets the place and is emailed, which is fair and is no work for the organiser. If an organiser raises the places, people move up the same way, with mail.

**Q2.** Should the waiting list follow signup order strictly, or do any members have priority?

**A.** Strictly in sign-up order. First come, first served, and nobody gets priority.

**Q3.** If someone leaves the waiting list or drops out and later signs up again, should they join the back of the queue or recover their original position?

**A.** The back of the queue. Leaving gives up your spot.

**Q4.** Should signing up or dropping out be refused once a trip has started or been cancelled, or when the member is already signed up or not signed up?

**A.** Once a trip has started, both are refused with a plain message. A member who tries to drop out after the start stays listed as going, and nobody joins part-way. For a cancelled trip, I haven't thought about that. Your call. Signing up when you're already on the trip, or dropping out when you're not, should not be refused: it succeeds with a 200 and returns where they stand now. They click twice, and an error makes them phone.

**Q5.** Is there a cutoff before the trip start after which dropping out or signing up is not allowed?

**A.** No. Both are allowed right up until the trip starts.

**Q6.** Should any signup or dropout cutoff also stop automatic promotions from the waiting list, or should places that open after the cutoff remain empty?

**A.** Places shouldn't sit empty. In the last 24 hours before a trip (`late_window_hours` in the config), a freed place isn't handed out automatically. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before may never see the email.

**Q7.** If an organiser reduces a trip's places below the number already going, should anyone be removed from the trip, or should the change be refused?

**A.** Neither. Nobody is removed and the change isn't refused. The trip is simply over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q8.** Should places_taken count only the people going (not those waiting)?

**A.** Yes, it counts the places actually taken by people going. Waiting doesn't take a place.

**Q9.** Can organisers sign up for trips themselves under the same rules as other members?

**A.** I haven't thought about that. Your call.

**Q10.** May a member sign up for multiple trips with the same start time?

**A.** I haven't thought about that. Your call.

**Q11.** Which actions should trigger an email to the affected member: getting a place, joining the waiting list, leaving the waiting list, and giving up a place?

**A.** Getting a place, yes: someone moved up from the waiting list is emailed. For joining the waiting list, leaving it, or giving up a place, I haven't thought about that. Your call.

**Q12.** Should waiting members receive an email whenever their position in the queue changes?

**A.** I haven't thought about that. Your call.

**Q13.** How long before a trip starts should the reminder be sent (e.g. 24 hours), and should it go only to members who are going, not those waiting?

**A.** Two days before, at 09:00 club time, and only to people with a place. It should tell them how to drop out. Two days gives time to fill a freed place before the last-24-hours rule starts. Keep the days and hour in the config as `reminder_days` and `reminder_hour`.

**Q14.** If someone signs up or is promoted after the reminder time but before the trip starts, should they receive a reminder immediately as well as their confirmation or promotion email?

**A.** Yes. If they get a place after the reminder time, send them the reminder at once, just one time.

**Q15.** If an organiser changes a trip's start time, should going and waiting members be emailed and the reminder rescheduled to the new time, including sending another reminder if one has already been sent?

**A.** I haven't thought about that. Your call.

**Q16.** Should changes to a trip's title or number of places trigger emails, and should they go to people going, people waiting, or both (even if their booking status is unchanged)?

**A.** I haven't thought about that. Your call.

**Q17.** When a trip is cancelled, should everyone going or waiting be emailed, and should the trip still appear in GET /trips (marked cancelled) or be hidden?

**A.** Email everyone signed up or waiting. Keep the trip in the list, marked `"cancelled": true`. A trip that vanishes makes people phone.

**Q18.** If the service restarts or resumes after a trip has already started, should it send any missed reminders or discard them?

**A.** Each reminder should go out exactly once, whatever restarts happen. As for sending one after the trip has already started, I haven't thought about that. Your call.

**Q19.** If a trip is created or changed to start within the reminder window (or the clock moves past the reminder time), should a reminder still be sent immediately?

**A.** If the clock jumps past the reminder time, the reminder still goes out, but only once per person, never twice. Anyone who gets a place after the reminder time is sent it at once, one time.

**Q20.** Should organisers receive emails about signups, dropouts or waiting-list promotions, and if so, which organisers should receive them?

**A.** I haven't thought about that. Your call.

**Q21.** What changes, if any, should organisers be allowed to make to trips that have started or been cancelled (editing, cancelling)?

**A.** I haven't thought about that. Your call.

**Q22.** How long should a login link stay valid, and can it be used only once?

**A.** Seven days, and it can be used more than once. Members open email days late and click twice, and nothing here is worth stealing.

**Q23.** When someone requests another login link, should any earlier unused links stop working?

**A.** I haven't thought about that. Your call.

**Q24.** How long should a session stay valid before the member has to log in again?

**A.** 90 days.

**Q25.** Should POST /login/request for an unknown email still return 200 without sending anything, to avoid revealing who is a member?

**A.** Yes. The reply should be exactly the same, status and body, whether or not the address belongs to a member. Otherwise anyone can find out who's in the club.

**Q26.** Should newly added members receive a welcome email explaining how to log in (or a login link automatically)?

**A.** I haven't thought about that. Your call.

**Q27.** When an organiser deletes a member, should they be removed from all trips (promoting people from the waiting list) and should their login stop working immediately?

**A.** Don't delete them, switch them off. They can't log in any more. Their places on future trips are freed and passed on to people waiting in the usual way. Past trips still show them, because the club wants its history.

**Q28.** Should a deleted member receive an email confirming that their membership and any trip bookings have been removed?

**A.** No, a removed member gets no mail.

**Q29.** When a member is deleted, should their personal details be erased entirely or retained in historical attendance records and previously generated emails, and if retained, for how long?

**A.** Keep them. A removed member is switched off, not erased, and past trips still show them. As for how long, I haven't thought about that. Your call.

**Q30.** Can a member create another organiser through POST /members with organiser true, and can an organiser delete themselves or the last organiser?

**A.** No. Only an organiser can use `POST /members`. As for an organiser deleting themselves or the last organiser, I haven't thought about that. Your call.

**Q31.** Should duplicate email addresses be refused when creating a member, and is email comparison case-insensitive?

**A.** Yes, refuse it. Every member has their own address. Compare addresses ignoring case and spaces.

**Q32.** Should GET /trips list past trips or only upcoming ones, and should it be sorted by start time?

**A.** Upcoming trips only, unless past ones are asked for. Sort them soonest first.

**Q33.** Should members see the going and waiting lists in any form (e.g. names only), or only their own status on a trip?

**A.** A member who has a place sees the others going as first name and initial, like `{"name": "Mary O."}` in a `going` list. A member without a place sees only how many are going. No member sees the waiting list. Phone numbers and full names are for organisers only, because phone numbers must not get around.

**Q34.** Should GET /trips/{id} for a member include their own status (going, waiting with position, or none)?

**A.** Yes. Give it a `me` field with `status` set to going, waiting, offered or none, and `position` when they're waiting. A member should be able to see where they stand.

**Q35.** Is it acceptable to refuse trips with a start time in the past or places less than 1?

**A.** I haven't thought about that. Your call.

**Q36.** Which timezone should be used when displaying trip times in emails?

**A.** The club's own time zone, set once as `timezone` in the config. Write times as 24-hour HH:MM. Everyone is in one place, so 9:00 must mean 9:00.
