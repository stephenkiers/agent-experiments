# Questions put to the client, and the client's answers

**Q1.** May anyone become a member by requesting a login link, or must an organiser add their email address first?

**A.** An organiser has to add them first. Nobody registers themselves, because the club knows its members and open sign-up invites strangers on to trips. Adding someone is `POST /members`, and only an organiser can do it.

**Q2.** When a place becomes available (for example someone drops out of a full trip), should the first person waiting be promoted automatically and emailed, or must they accept an offer?

**A.** Moved up automatically and emailed. It's fair, and it's no work for the organiser.

**Q3.** Should waiting-list priority always follow signup order, or are there exceptions?

**A.** Signup order: first come, first served. People need to be able to see where they stand.

**Q4.** When an organiser raises a trip's places, should waiting people be promoted automatically in order?

**A.** Yes. They move up by the normal rules, and each one gets an email.

**Q5.** What should happen if an organiser reduces a trip's places below the number already going: should anyone be removed, or should the change be refused?

**A.** Neither. Nobody is removed and the change goes through. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q6.** Are trips with zero places allowed (so everyone who signs up joins the waiting list), or must places be a positive integer?

**A.** I haven't thought about that. Your call.

**Q7.** When should signups and waiting-list entries close relative to the trip's start, and should signing up be refused for trips that have already started or been cancelled?

**A.** They close at the start time, so signing up for a trip that has started is refused. I haven't thought about cancelled trips. Your call.

**Q8.** Is there a deadline after which members cannot drop out through the service, and should dropping out be allowed after the start?

**A.** They can drop out right up to the start. After it has started it's too late: it's refused with a plain message saying the trip has started, and they still show as going.

**Q9.** When a trip is cancelled, should everyone going or waiting be notified immediately by email?

**A.** Yes, everyone going or waiting gets an email. The trip also stays in the list, marked `cancelled: true`, because a trip that vanishes makes people phone.

**Q10.** If a member signs up twice for the same trip, should it be refused (4xx) or return their current status unchanged?

**A.** Return their current status unchanged, with a 200. They click twice, and an error makes them phone.

**Q11.** When a member is deleted, should their future places and waiting-list entries be removed immediately, with freed places reassigned (promoting the waiting list) and their sessions ended?

**A.** Not deleted, switched off. They can't log in any more. Their places on future trips are freed and passed on to people waiting in the usual way. Past trips still show them, and they get no mail about it.

**Q12.** How long before a trip's start should the reminder email be sent (e.g. 24 hours)?

**A.** Not 24 hours. Two days before, at 09:00 club time. That gives time to fill a freed place before the last-24-hours rule starts. Both numbers are settings, `reminder_days` and `reminder_hour`.

**Q13.** Should reminders go only to people with places, or also to people on the waiting list?

**A.** Only people with a place. The reminder also tells them how to drop out.

**Q14.** Which events should trigger emails to members: their own signup or dropout, joining the waiting list, promotion, trip changes and cancellation?

**A.** The one that matters most to me: anyone who gets a place off the waiting list is emailed. Ask me about specifics.

**Q15.** Should a change to a trip's start time (PATCH starts_at) or other trip details be emailed to going and waiting members, and which changes count?

**A.** I haven't thought about that. Your call.

**Q16.** If a trip is rescheduled after its reminder was sent, should the reminder be rescheduled and another one sent before the new start time?

**A.** I haven't thought about that. Your call.

**Q17.** How long should a login link stay valid, and should it be single-use?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q18.** How long should a session last before the member has to log in again?

**A.** 90 days.

**Q19.** Should POST /login/request for an unknown email still return 200 (without sending mail) to avoid revealing who is a member?

**A.** Yes. The reply is the same whether or not the address belongs to a member, so nobody can find out who's in the club.

**Q20.** May organisers create other organisers via POST /members with organiser true?

**A.** I haven't thought about that. Your call.

**Q21.** Can an organiser delete themselves, and should deletion of the last remaining organiser be blocked?

**A.** I haven't thought about that. Your call.

**Q22.** Should GET /trips include cancelled and past trips, and should they be marked (e.g. a 'cancelled' field)?

**A.** Past trips are left out unless someone asks for them, and the list runs soonest first. Cancelled trips stay in the list, marked `cancelled: true`.

**Q23.** Should an ordinary member see anything of other attendees via GET /trips/{id}, or only the counts?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Phone numbers and full names are for organisers only.

**Q24.** Should a member's own waiting position be returned (e.g. in GET /trips/{id})?

**A.** Yes. Put it under `me`, with `status` set to waiting and their `position`. They don't see how long the list is or who is on it.

**Q25.** Should a duplicate email when creating a member be rejected (409)?

**A.** Yes, refuse it. Every member has their own address, and addresses are compared ignoring case and spaces. The exact status code is up to you.

**Q26.** Should creating a member send them a welcome email?

**A.** I haven't thought about that. Your call.

**Q27.** Should members who drop out from the waiting list get any email, or only going members get a confirmation?

**A.** I haven't thought about that. Your call.

**Q28.** Should deleting a member erase their personal information from past trip records, or must attendance history be retained?

**A.** Keep the history. The member is switched off, not deleted, and past trips still show them.

**Q29.** May organisers edit a trip after it has started or been cancelled?

**A.** I haven't thought about that. Your call.

**Q30.** Must starts_at be in the future when creating a trip?

**A.** I haven't thought about that. Your call.

**Q31.** Should waiting-list promotions continue after signups close, and if so, until when?

**A.** Yes, right up to the start. Inside the last 24 hours (`late_window_hours`) a freed place isn't given automatically. Everyone waiting is emailed and the first to accept gets it.

**Q32.** If a member gets a place after the reminder time has passed, should they receive a reminder immediately?

**A.** Yes. They get the reminder at once, one time.

**Q33.** If the service was offline when a reminder was due, should it send the missed reminder on restart, and should it still do so after the trip has started?

**A.** Each reminder is sent exactly once, so a missed one goes out when the service comes back. I haven't thought about what happens after the trip has started. Your call.

**Q34.** Should organisers receive emails about signups, dropouts or waiting-list changes?

**A.** I haven't thought about that. Your call.

**Q35.** May members book trips whose times overlap, or should the service prevent conflicting bookings?

**A.** I haven't thought about that. Your call.

**Q36.** How should a waiting member accept a place offered during the last 24 hours: by calling a new POST /trips/{id}/accept endpoint, or by calling the existing signup endpoint again?

**A.** A new call: `POST /trips/{id}/accept` with an empty body `{}`. It answers 200 with `{"status": "going"}`.

**Q37.** During the last 24 hours, are available places reserved for people already waiting, or may members who are not waiting sign up and take them?

**A.** I haven't thought about that. Your call.

**Q38.** If an organiser increases capacity during the last 24 hours, should the new places use the emailed first-to-accept rule too?

**A.** Yes. New places go to people waiting by the normal rules, with an email. Inside the last 24 hours, the normal rule is that everyone waiting is emailed and the first to accept gets the place.

**Q39.** Are reminder_days, reminder_hour and late_window_hours club-wide settings, or can they differ for each trip?

**A.** Club-wide. They live in `DATA_DIR/config.json`, not in code, because the numbers will be argued about at the next committee meeting.

**Q40.** Which time zone should '09:00 club time' use, for example Europe/London?

**A.** The club's own time zone, set once, and every time that is sent or shown uses it. It's the `timezone` setting, an IANA name such as `Europe/London`, which is also the default if it's left out. Everyone is in one place, so "9:00" must mean 9:00.

**Q41.** Should organisers change these settings through the API, or is a configuration file maintained by whoever runs the service sufficient?

**A.** A file is enough. The settings go in `DATA_DIR/config.json`, which is read when the service starts. That way the committee's numbers can change without rewriting anything.
