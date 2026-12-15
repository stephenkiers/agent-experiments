# Questions put to the client, and the client's answers

**Q1.** Should only members added by an organiser be able to log in, or can anyone join by requesting a login link?

**A.** Only people an organiser has added as members. Nobody registers themselves, because open sign-up invites strangers on to trips. Adding members through `POST /members` is for organisers only.

**Q2.** When a place becomes available, should it automatically go to the first person on the waiting list, or must they accept an offer before a deadline?

**A.** Automatically. It goes to the first person waiting, and they get an email. That's fair and is no work for the organiser.

**Q3.** Is the waiting list strictly first come, first served, or are there priority rules?

**A.** First come, first served. A member should be able to see where they stand.

**Q4.** When an organiser reduces a trip's capacity below the number of people already going, should the change be refused, existing bookings be kept, or some members be moved to the waiting list?

**A.** Keep everyone. Nobody is removed. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q5.** Should increasing a trip's capacity immediately give the new places to people on the waiting list?

**A.** Yes. People waiting move up by the normal rules, and each one gets an email.

**Q6.** When should signups close relative to the trip's start time?

**A.** At the start time. Nobody can sign up for a trip that has started.

**Q7.** When should members stop being allowed to drop out relative to the trip's start time?

**A.** At the start time. After that it's refused with a plain message saying the trip has started, and they still show as going. Money and reservations are the trip organiser's business, not the tool's.

**Q8.** How long before a trip should its reminder be sent?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the last 24 hours. Put it in the config as `reminder_days` and `reminder_hour`, because the committee will argue about it.

**Q9.** Should reminders go only to people with places, or also to people on the waiting list?

**A.** Only people with a place. It should also tell them how to drop out.

**Q10.** May organisers create other organisers by setting a member's organiser field to true through the member-creation endpoint?

**A.** I haven't thought about that. Your call.

**Q11.** Should deleting the last organiser be prohibited?

**A.** I haven't thought about that. Your call.

**Q12.** May organisers sign up for trips themselves under the same rules as other members?

**A.** I haven't thought about that. Your call.

**Q13.** When a member is deleted, should their future bookings and waiting-list entries be removed immediately and their places offered to waiting members?

**A.** They're not deleted, they're switched off, because the club wants its trip history. Yes, their places on future trips are freed at once and passed on by the normal rules. The removed member gets no email.

**Q14.** When a trip is cancelled, should its bookings be retained for reference or removed?

**A.** Keep it. A cancelled trip stays in the list marked `cancelled: true`, and everyone signed up or waiting is emailed. A trip that vanishes makes people phone.

**Q15.** When a trip is cancelled, should all further signups be blocked?

**A.** I haven't thought about that. Your call.

**Q16.** Which events should trigger emails to the affected member: signup, joining or leaving the waiting list, dropout, promotion from the waiting list, trip edits, cancellation, or membership removal?

**A.** The one that matters most to me is that someone who gets a freed place is told by email, so nobody misses a seat they've been given. Ask me about specifics.

**Q17.** Which trip edits should trigger an email: every edit, or only changes to particular fields?

**A.** I haven't thought about that. Your call.

**Q18.** Should people on the waiting list receive trip edit and cancellation emails, as well as people going?

**A.** For cancellation, yes. Everyone signed up or waiting is emailed. For edits, I haven't thought about that. Your call.

**Q19.** How long should a login link remain valid?

**A.** Seven days. Members open their email days late.

**Q20.** Should a login link be single-use?

**A.** No, it can be used more than once. They click twice, and nothing here is worth stealing.

**Q21.** Should requesting a new login link invalidate any earlier unused links for that member?

**A.** I haven't thought about that. Your call.

**Q22.** How long should a logged-in session remain valid?

**A.** Ninety days.

**Q23.** If someone leaves the waiting list or drops out and later signs up again for a full trip, should they rejoin at the back of the waiting list?

**A.** Yes, they go to the back.

**Q24.** If a trip is created or someone gains a place after the reminder time has passed (but before the trip starts), should they receive an immediate reminder?

**A.** Yes. If someone gets a place after the reminder time has passed, the reminder is sent to them at once, one time only.

**Q25.** If a trip's start time changes after reminders have been sent, should another reminder be sent at the new reminder time?

**A.** I haven't thought about that. Your call.

**Q26.** If the service is offline when a reminder is due, should it send the missed reminder on restart, and should it still do so if the trip has already started?

**A.** Each reminder is sent exactly once, restarts included, so yes, a missed one goes out when it comes back. If the trip has already started by then, I haven't thought about that. Your call.

**Q27.** Should cancelled and past trips remain visible to logged-in members in the trip list and trip details?

**A.** Cancelled trips stay in the list, marked as cancelled. Past trips are left out of the list unless someone asks for them.

**Q28.** Should organisers receive emails about signups, dropouts, waiting-list promotions or other booking changes?

**A.** I haven't thought about that. Your call.

**Q29.** Should waiting members receive an email whenever their queue position changes?

**A.** I haven't thought about that. Your call.

**Q30.** After a membership is deleted, what personal information, if any, should remain in past trip records?

**A.** A removed member isn't deleted, just switched off. Past trips still show them as they were, because the club wants its history.

**Q31.** If a deleted member's email address is added again, should this create a new membership or restore the old one?

**A.** I haven't thought about that. Your call.

**Q32.** Should repeating a signup or dropout request return success without sending another email, or be treated as an error?

**A.** Not an error. It succeeds with a 200 and returns the current state, the same as the first time, including any waiting position. They click twice, and an error makes them phone.

**Q33.** Should trips with zero places be allowed so members can join a waiting list before capacity is decided?

**A.** I haven't thought about that. Your call.

**Q34.** May a member hold places on multiple trips with the same start time?

**A.** I haven't thought about that. Your call.

**Q35.** Should members be allowed to stay logged in on multiple devices at once?

**A.** I haven't thought about that. Your call.

**Q36.** What time zone should "club time" use for the 09:00 reminders (for example, Europe/London, which follows local daylight-saving changes, or America/Vancouver)?

**A.** The club's own time zone, set once in the config as `timezone`, as a name like `Europe/London`, which is what it uses if nothing is set. Everyone is in one place, so 9:00 in the email has to mean 9:00 on their clock, summer time included.
