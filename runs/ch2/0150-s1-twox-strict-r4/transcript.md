# Questions put to the client, and the client's answers

**Q1.** May only members added by an organiser log in, or should requesting a login link allow anyone to join the club?

**A.** Only people an organiser has added can log in or sign up. Nobody registers themselves, and adding members through `POST /members` is for organisers only. The club knows its members, and open sign-up invites strangers on to trips.

**Q2.** When a place becomes available, should the first waiting member receive it automatically or be asked to accept it?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair, and it's no work for the organiser.

**Q3.** Should the waiting list always follow signup order, or do some members have priority?

**A.** Signup order. First come, first served, and nobody jumps the queue.

**Q4.** If promotion requires acceptance, how long should the member have to accept before the place is offered to someone else?

**A.** Normally it doesn't require acceptance. A freed place goes straight to the first person waiting, and they're emailed.

**Q5.** If someone drops out and later signs up again, should they join the end of the waiting list?

**A.** Yes, they go to the back. They gave up their spot.

**Q6.** When should signups and joining the waiting list close relative to the trip's start time?

**A.** At the start time. Nobody can sign up for a trip that has started, and that includes the waiting list.

**Q7.** When should members stop being able to drop out through the service?

**A.** Once the trip has started. After that it's refused with a plain message saying the trip has started, and they still show as going. Money and reservations are the organiser's business, not the tool's.

**Q8.** Should automatic waiting-list promotions stop at a particular time before the trip?

**A.** Yes, in the last 24 hours. Then a freed place isn't handed out. Everyone waiting is emailed and the first to accept gets it, through `POST /trips/{id}/accept`. Someone moved up an hour before may never see the email, and the seat goes empty. The hours are `late_window_hours` in the config.

**Q9.** What should happen if an organiser reduces a trip's capacity below the number of confirmed participants?

**A.** Nobody is removed. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q10.** Should increasing a trip's capacity immediately allocate the new places to waiting members?

**A.** Yes. The waiting members move up by the normal rules and get an email.

**Q11.** What should happen to existing bookings and the waiting list when a trip is cancelled?

**A.** The trip stays in the list marked cancelled, with `"cancelled": true`, and everyone signed up or waiting is emailed. A trip that just vanishes makes people phone.

**Q12.** Who should receive a cancellation email: confirmed participants, waiting members, or both?

**A.** Both. Everyone signed up or waiting gets the email.

**Q13.** May an organiser create another organiser by setting organiser to true in POST /members (the member-creation endpoint)?

**A.** I haven't thought about that. Your call.

**Q14.** Should deleting the last organiser be prohibited?

**A.** I haven't thought about that. Your call.

**Q15.** When a member is deleted, what should happen to their bookings and waiting-list entries, and should their places on future trips immediately become available to waiting members?

**A.** They're switched off, not deleted. Their places on future trips are freed and passed on to whoever is waiting, by the normal rules. Past trips still show them. The removed member gets no mail.

**Q16.** What personal information, if any, should be retained after a member is deleted?

**A.** We don't delete them. The record is kept and switched off so the club keeps its trip history.

**Q17.** When a deleted member's email address is added again, should that person receive a fresh membership or recover their previous membership?

**A.** I haven't thought about that. Your call.

**Q18.** How long before a trip should its reminder be sent?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the last 24 hours start. Both numbers are in the config as `reminder_days` and `reminder_hour`.

**Q19.** Should reminders go only to people with confirmed places, or also to people on the waiting list?

**A.** Only people with a place. Waiting members don't get one.

**Q20.** Which actions should trigger emails to the affected member, such as signup, joining the waiting list, dropping out, or receiving a place?

**A.** The one that matters most is getting a place off the waiting list. That person must be emailed. Ask me about specifics.

**Q21.** Which trip edits should trigger an email to people already signed up?

**A.** I haven't thought about that. Your call.

**Q22.** Should members receive an email whenever their waiting-list position changes?

**A.** I haven't thought about that. Your call.

**Q23.** Should organisers receive emails when members sign up, drop out, or gain a place from the waiting list?

**A.** I haven't thought about that. Your call.

**Q24.** If someone gets a place after the reminder time but before the trip starts, should they receive a reminder immediately?

**A.** Yes, they get it at once, one time.

**Q25.** If a trip is rescheduled after its reminder has been sent, should another reminder be sent before the new start time?

**A.** I haven't thought about that. Your call.

**Q26.** If the service was offline when a reminder was due, should it send that reminder when it restarts, and how late may it still be sent?

**A.** Yes. Each reminder goes out exactly once, whatever the restarts. How late is too late I haven't thought about, so that part is your call.

**Q27.** Should a reminder ever be sent after the trip has already started?

**A.** I haven't thought about that. Your call.

**Q28.** How long should an emailed login link remain valid?

**A.** Seven days. Members open their email days late.

**Q29.** Should a login link work only once?

**A.** No, it can be used more than once. They click twice, and nothing here is worth stealing.

**Q30.** Should requesting another login link invalidate any earlier unused links?

**A.** I haven't thought about that. Your call.

**Q31.** How long should a login session remain valid?

**A.** Ninety days. Logging in again is a nuisance for them.

**Q32.** May organisers sign up for trips and join waiting lists under the same rules as other members?

**A.** I haven't thought about that. Your call.

**Q33.** May members sign up for multiple trips with overlapping times?

**A.** I haven't thought about that. Your call.

**Q34.** Should cancelled and past trips remain visible in the trip list for ordinary members?

**A.** Cancelled trips stay in the list marked cancelled, so nobody wonders where they went. Past trips are left out unless asked for.

**Q35.** During the late window (last 24 hours), if a place is free but people are waiting, should a new signup join the waiting list or get the place immediately?

**A.** I haven't thought about that. Your call.

**Q36.** May anyone currently on the waiting list use POST /trips/{id}/accept, including someone who joined after the available-place email was sent, or only people who received that email?

**A.** I haven't thought about that. Your call.

**Q37.** If unfilled places already exist when the late window begins, should everyone waiting receive an invitation to accept a place at that point?

**A.** I haven't thought about that. Your call.

**Q38.** If someone joins the waiting list while a late-window place is available, should they immediately receive an invitation to accept it?

**A.** I haven't thought about that. Your call.

**Q39.** If an organiser moves a trip's start time out of the late window while places are available, should automatic promotion resume immediately?

**A.** I haven't thought about that. Your call.

**Q40.** What time zone should "club time" use for the 09:00 reminders, for example Europe/London?

**A.** The club's own time zone, set once, and used for everything sent and shown. Everyone's in one place, so 9:00 has to mean 9:00. It's `timezone` in the config, an IANA name like Europe/London, and Europe/London if it isn't set.

**Q41.** How will you supply configuration values such as late_window_hours, reminder_days and reminder_hour, for example in DATA_DIR/config.json?

**A.** Yes, in `DATA_DIR/config.json`, read at start, not in the code. The numbers will be argued about at the next committee meeting, so they need to change without a rewrite.

**Q42.** Should members receive confirmation emails when they sign up, join the waiting list, or drop out?

**A.** I haven't thought about that. Your call.
