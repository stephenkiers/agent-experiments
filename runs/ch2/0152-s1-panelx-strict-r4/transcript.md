# Questions put to the client, and the client's answers

**Q1.** Should login be limited to members already added by an organiser, or may anyone with an email address join?

**A.** Only people an organiser has added as members. Nobody registers themselves, because the club knows its members and open sign-up invites strangers on to trips.

**Q2.** When a place becomes free, should the first person waiting get it automatically, or first receive an offer they must accept within a deadline (and if so, how long should they have before it passes to the next person)?

**A.** The first person waiting gets it automatically, and they're emailed. It's fair and it's no work for the organiser.

**Q3.** Should waiting lists always follow signup order, or does the club (or organisers) need to give some members priority?

**A.** Sign-up order, first come, first served. No priority for anyone.

**Q4.** Are bookings strictly for individual members, or may members book places for guests, household members or groups?

**A.** A member may bring one guest per trip. The guest is named and takes a place, so the sign-up carries a `guest_name` and counts 2 in `places_taken`. Partners come along, but more than one guest would crowd members out.

**Q5.** Are there eligibility requirements (such as experience, membership category or renewal status) that members must meet before joining particular trips?

**A.** I haven't thought about that. Your call.

**Q6.** When should signups close relative to the trip's start time?

**A.** When the trip starts. Nobody can sign up for a trip that has started.

**Q7.** Should members be able to drop out right up to departure, or is there an earlier cutoff? How should last-minute withdrawals be handled, and what should happen beyond freeing the place?

**A.** They can drop out right up until the trip starts. There's no earlier cutoff. In the last 24 hours a freed place isn't handed out automatically. Everyone waiting is emailed and the first to accept it gets it, because someone moved up an hour before might never see the message.

**Q8.** How close to departure may a waiting member still be offered or given a place, so that automatic promotions stop before members get too little notice?

**A.** Automatic moving up stops 24 hours before the start. After that, everyone waiting is emailed and the first to accept gets the place, through `POST /trips/{id}/accept`. The 24 is the `late_window_hours` setting.

**Q9.** If an organiser reduces a trip's capacity below the number already booked, should the change be refused, existing bookings be honoured, or some members be moved to the waiting list?

**A.** Honour the existing bookings and remove nobody. The trip is just over-full, it takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q10.** If a trip's date or time changes, should existing bookings remain confirmed or should members have to confirm again?

**A.** I haven't thought about that. Your call.

**Q11.** May organisers grant and revoke organiser privileges and remove any member (including other organisers), or should that power belong to a designated club administrator? Do you expect organiser responsibilities to split into separate roles, such as managing membership versus particular trips?

**A.** I haven't thought about a separate administrator, or about splitting the organiser role. Your call.

**Q12.** Should every organiser be able to manage every trip, or only trips they created?

**A.** Any organiser can manage any trip. There are only six of them, and they cover for each other.

**Q13.** Do organisers need to book, withdraw or correct waiting-list positions on a member's behalf, for example when a member phones them?

**A.** Yes, they can sign a member up or drop them out on the member's behalf, and the member is emailed. The call carries a `member_id`. Some members phone. I haven't thought about organisers correcting waiting positions, so that's your call.

**Q14.** When a member is removed or deleted, should all their future bookings be cancelled immediately, their waiting-list entries removed, and their places offered to waiting members?

**A.** Yes. The member is switched off, not deleted. Their future places and waiting entries are freed and passed on by the normal rules, and past trips still show them. The removed member gets no mail.

**Q15.** Which booking rules are likely to differ between trips rather than apply club-wide (including signup or dropout deadlines and reminder timing or frequency)? When a rule changes, should existing bookings keep their original rules or follow the new ones?

**A.** They're club-wide values in `DATA_DIR/config.json`, not per trip and not in code, because the numbers will be argued about at the next committee meeting. I haven't thought about whether existing bookings keep the old rules. Your call.

**Q16.** How long before a trip should its reminder be sent?

**A.** Two days before, at 09:00 club time. That gives time to fill a freed place before the 24-hour rule starts. Those are `reminder_days` and `reminder_hour` in the config.

**Q17.** Should people still on the waiting list receive a pre-trip email, or should reminders go only to people with confirmed places?

**A.** Only people with a place get the reminder.

**Q18.** If someone gets a place after the usual reminder time, should they receive a reminder immediately as well as their booking confirmation?

**A.** Yes, they get the reminder straight away, once.

**Q19.** If a trip is rescheduled after a reminder has already gone out, should another reminder be sent before the new start time? If the service restarts after a reminder was due, how late is that reminder still useful?

**A.** If the service restarts, each reminder still goes out exactly once, never twice and never missed. I haven't thought about rescheduled trips. Your call.

**Q20.** When a trip is cancelled, should everyone booked or waiting be notified?

**A.** Yes, everyone signed up or waiting is emailed. The trip also stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone.

**Q21.** Which booking changes (signups, dropouts, promotions, a trip becoming full) should trigger emails to organisers, or should organisers simply check attendance through the service?

**A.** I haven't thought about that. Your call.

**Q22.** Should waiting members receive an email whenever their queue position changes?

**A.** I haven't thought about that. Your call.

**Q23.** What practical trip information must members receive, such as meeting point, expected difficulty or equipment to bring, and what additional trip or member information do you already expect to need?

**A.** I haven't thought about that. Your call.

**Q24.** Which time zone should trip times use in emails to members?

**A.** The club's own time zone, set once as `timezone` in the config, with Europe/London if it's absent. Everyone is in one place, so 9:00 must mean 9:00.

**Q25.** Who should members contact about a trip or a problem with their booking?

**A.** They reply to the email and it goes to the trip's organisers by name. Each mail carries a `reply_to`, and there's no no-reply address. They reply to emails, so a person must get it.

**Q26.** Will each member have a separate email address, or must people sharing one mailbox have separate memberships?

**A.** Every member has their own address. A second member with the same address is refused, and addresses are compared ignoring case and spaces.

**Q27.** May members hold confirmed places on trips that overlap?

**A.** I haven't thought about that. Your call.

**Q28.** Should members see past and cancelled trips in the trip list, and for how long, or only upcoming active trips?

**A.** Upcoming trips soonest first. Past trips are left out unless asked for, and cancelled ones stay in the list marked cancelled. I haven't thought about how long. Your call.

**Q29.** What information about past trips, attendance, waiting-list history and deleted members must be retained, and for how long?

**A.** The club wants its trip history kept, so nothing gets deleted, and removed members are switched off rather than deleted. I haven't thought about how long. Your call.

**Q30.** Which organiser actions (granting privileges, removing members, cancelling trips, booking or waiting-list changes) must be recorded so disputes can be resolved, who may inspect those records, and how long should they be kept?

**A.** Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check. I haven't thought about how long to keep it.

**Q31.** Are any trip details or member details too sensitive to include in notification emails?

**A.** I haven't thought about that. Your call.

**Q32.** Who is authorised to approve an account recovery or email address change when a member can no longer access their mailbox, and who restores administrative access if the club loses all organiser accounts?

**A.** I haven't thought about that. Your call.

**Q33.** Will any members need a parent or guardian to control their account?

**A.** I haven't thought about that. Your call.

**Q34.** Who will collect the outbox files, and how will they indicate that a file has been processed?

**A.** I haven't thought about that. Your call.

**Q35.** If a booking change can be saved but its notification cannot be written to the outbox, should the change stand while notification is retried? Who should be alerted if the service cannot save bookings or produce outgoing emails?

**A.** Yes, the change stands. A sign-up must not be lost because the mail is down. The failed mail is kept and organisers can list it at `GET /mail/failures`. I haven't thought about who gets alerted if bookings can't be saved.

**Q36.** How much recent booking data could the club tolerate losing if a backup had to be restored, how long could the service be unavailable before organisers need a manual booking process, and how should manual bookings be reconciled with the waiting list afterwards?

**A.** I haven't thought about that. Your call.

**Q37.** What changes or additions do you already expect after the first version that we should make easy to introduce, and will future screens need to keep working while the API evolves?

**A.** How mail is sent must be swappable by a setting, `MAIL_SENDER`, because the club will move to a mail service later. Ask me about specifics.

**Q38.** Which rules, settings or email wording should volunteers be able to change themselves through future screens without a developer updating the service?

**A.** The club's numbers live in `DATA_DIR/config.json`, not in code, so they can change without a developer rewriting anything. I haven't thought about screens for it. Ask me about specifics.

**Q39.** Could trips later have separate allocations of places (for example reserved for leaders or different walking groups), or become recurring events or contain separately bookable sessions?

**A.** I haven't thought about that. Your call.

**Q40.** Do you anticipate notification channels besides email, or exchanging data with existing club systems?

**A.** I haven't thought about other channels. What matters is that the club can take everything out as one JSON file through `GET /export` and start a new server from it.
