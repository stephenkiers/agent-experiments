# Questions put to the client, and the client's answers

**Q1.** May anyone join by requesting a login link, or must an organiser first add them as a member?

**A.** An organiser has to add them first, with `POST /members`. Nobody registers themselves, because the club knows its members and open sign-up invites strangers on to trips.

**Q2.** When a place becomes available, should the first person waiting get it automatically, or must they accept an offer?

**A.** Automatically. The first person waiting gets the place and is emailed, which is fair and is no work for the organiser.

**Q3.** Should the waiting list always follow signup order, or do some members have priority?

**A.** Signup order, first come first served. Nobody has priority.

**Q4.** When should signups close relative to the trip’s start time?

**A.** Nobody can sign up once the trip has started.

**Q5.** When should members stop being able to drop out through the service?

**A.** I haven't thought about that. Your call.

**Q6.** Should automatic promotion from the waiting list stop at a particular time before departure?

**A.** Yes, in the last 24 hours before the start, set as `late_window_hours` in the config. Then nobody is moved up automatically. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before may never see it.

**Q7.** If a place requires acceptance, how long should the offer remain open before it passes to the next person?

**A.** It doesn't pass from one person to the next. In the last 24 hours the place is offered to everyone waiting at once, and the first to accept gets it.

**Q8.** If someone declines or misses a place offer, should they leave the waiting list or keep a position on it?

**A.** I haven't thought about that. Your call.

**Q9.** What should happen if an organiser reduces a trip’s capacity below the number already booked?

**A.** Nobody is removed. The trip is over-full and takes no more sign-ups, and nobody moves up until it's below the new number. The organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q10.** Should increasing capacity immediately give the extra places to people on the waiting list?

**A.** Yes. They move up by the normal rules, and each one is emailed.

**Q11.** Which changes should trigger an email to the affected member: signup, joining the waiting list, getting a place, dropping out, trip edits, and cancellation?

**A.** Getting a place off the waiting list must be emailed, because a member who doesn't know they're going leaves a seat empty. Ask me about specifics.

**Q12.** Which trip changes should be emailed to everyone signed up, including those waiting?

**A.** Cancellation goes to everyone signed up or waiting. Beyond that I haven't thought about it. Your call.

**Q13.** Should cancelling a trip notify both confirmed participants and people waiting?

**A.** Yes, everyone signed up or waiting is emailed. The trip also stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone.

**Q14.** When a trip’s date or time changes, should existing bookings remain confirmed or require members to confirm again?

**A.** I haven't thought about that. Your call.

**Q15.** How long before a trip should its reminder email be sent?

**A.** Two days before, at 09:00 club time, set by `reminder_days` and `reminder_hour` in the config. Two days leaves time to fill a freed place before the 24-hour rule starts.

**Q16.** Should reminders go only to people with places, or also to people waiting?

**A.** Only people with a place. Waiting members don't get it.

**Q17.** If someone gets a place after the normal reminder time but before the trip starts, should they receive a reminder immediately?

**A.** Yes, send it to them straight away, once.

**Q18.** If a trip is rescheduled after its reminder has been sent, should another reminder be sent for the new date?

**A.** I haven't thought about that. Your call.

**Q19.** Are there any club-specific details that every booking or reminder email must include?

**A.** The reminder must say how to drop out, so a freed place can go to someone else in time.

**Q20.** When a member is deleted, should their future bookings be removed and their places offered to waiting members?

**A.** They aren't deleted, they're switched off. Their places on future trips are freed and passed on to people waiting in the normal way, and they get no mail about it.

**Q21.** What personal information or attendance history, if any, must be retained after a member is deleted?

**A.** Nothing is deleted. The member is switched off, so past trips still show them, because the club wants its trip history.

**Q22.** May organisers create additional organisers through the member-creation endpoint?

**A.** I haven't thought about that. Your call.

**Q23.** May organisers book places for themselves under the same rules as other members?

**A.** I haven't thought about that. Your call.

**Q24.** Should organisers receive emails about signups and dropouts?

**A.** I haven't thought about that. Your call.

**Q25.** Should someone who drops out and signs up again join the back of the waiting list?

**A.** Yes, they go to the back.

**Q26.** Should the service prevent a member from booking multiple trips with the same start time?

**A.** I haven't thought about that. Your call.

**Q27.** Should organisers be allowed to edit or cancel trips after they have started?

**A.** I haven't thought about that. Your call.

**Q28.** Is trip cancellation permanent, or should organisers be able to reopen the same trip?

**A.** I haven't thought about that. Your call.

**Q29.** Should cancelled trips remain visible to members?

**A.** Yes. It stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone.

**Q30.** Should past trips remain visible to members?

**A.** No. Past trips are left out of the list unless someone asks for them, and trips are listed soonest first.

**Q31.** Should waiting members receive an email whenever their queue position changes?

**A.** I haven't thought about that. Your call.

**Q32.** If the service restarts after a reminder was due, should it send that reminder late provided the trip has not started?

**A.** Yes. Each reminder goes out exactly once, never missed and never twice, even across a restart.

**Q33.** Which time zone defines “club time” for reminders (for example, Europe/London), including how daylight-saving changes are handled?

**A.** Whatever zone the club sets once as `timezone` in the config, an IANA name, and `Europe/London` if it's not set. 9:00 must mean 9:00 on the club's clock, summer or winter, because everyone is in one place.

**Q34.** While a freed place is being offered to waiting members during the late window, may a new signup take it immediately, or must they join the waiting list and accept an offer too?

**A.** I haven't thought about that. Your call.

**Q35.** May someone who joins the waiting list after a late-window offer was emailed also claim that place through POST /trips/{id}/accept?

**A.** I haven't thought about that. Your call.

**Q36.** How will the service receive the configuration containing late_window_hours, reminder_days and reminder_hour (for example, a JSON file at DATA_DIR/config.json)?

**A.** Yes, a JSON file at `DATA_DIR/config.json`, read when the server starts, with every key optional. The numbers will be argued about at the next committee meeting, so they mustn't be in the code.

**Q37.** What query parameter should GET /trips use to request past trips, or may I use include_past=true?

**A.** That's up to you.
