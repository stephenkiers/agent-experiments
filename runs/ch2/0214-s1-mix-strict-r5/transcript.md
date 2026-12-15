# Questions put to the client, and the client's answers

**Q1.** Should only members already added by an organiser be able to log in, or can anyone join by requesting a login link?

**A.** Only people an organiser has added. Nobody registers themselves, because the club knows its members and open sign-up invites strangers on to trips. Adding a member is `POST /members`, and only an organiser can do it.

**Q2.** When a place becomes available (for example someone with a place drops out), should the first person on the waiting list get it automatically (with an email), or should they receive an offer they must accept, or an organiser approve it?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair, and it's no work for the organiser.

**Q3.** If a waiting-list offer needs acceptance or approval, how long should the person have before it passes to the next person?

**A.** There's no passing it along one by one. Normally the place is just given to the next person. In the last 24 hours, everyone waiting gets the email at once and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before might never see it, and the seat would go empty.

**Q4.** Should waiting-list priority always follow the order people joined, or does the club use another rule?

**A.** The order they joined. First come, first served, and it should be plain to see.

**Q5.** When an organiser lowers a trip's places below the number already going, should anyone be removed, or should the change be refused?

**A.** Nobody is removed, and the change isn't refused either. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q6.** When an organiser raises a trip's places, should the extra places be filled immediately and automatically from the waiting list, in order?

**A.** Yes. They move up by the normal rules and get an email.

**Q7.** When a trip is cancelled, should everyone going or waiting get a cancellation email, and should signups be refused afterwards?

**A.** Yes, everyone signed up or waiting gets an email. The trip stays in the list with `cancelled: true`, because a trip that vanishes makes people phone. As for refusing sign-ups afterwards, I haven't thought about that. Your call.

**Q8.** Which changes should trigger an email to the affected member (signing up, dropping out, moving off the waiting list, trip edits, cancellation, etc.)?

**A.** The one that matters most is that someone who gets a place off the waiting list is emailed, so nobody misses a seat they've been given. Ask me about specifics.

**Q9.** When an organiser deletes a member, should their places and waiting spots be removed automatically (releasing places to people on the waiting list), and should the member get an email?

**A.** They're switched off, not deleted. Their places on future trips are freed and passed on to people waiting in the usual way. The removed member gets no email.

**Q10.** When a member is deleted, should their personal details and past attendance be erased, or should any history be retained?

**A.** Keep it. They're switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q11.** How close to a trip's start may members sign up, and can they sign up for a trip that has already started or been cancelled (should that be refused)?

**A.** They can sign up right up to the start. Once a trip has started, sign-ups are refused. As for cancelled trips, I haven't thought about that. Your call.

**Q12.** How close to a trip's start may members drop out, and can they drop out of a trip that has already started or been cancelled (should that be refused)?

**A.** They can drop out up to the start. After it has started it's refused, with a plain message saying the trip has started, and they still show as going. Money and reservations are the organiser's business, not the tool's. As for cancelled trips, I haven't thought about that. Your call.

**Q13.** At what point should the service stop promoting people from the waiting list?

**A.** In the last 24 hours before the trip. After that, nobody is moved up automatically. Everyone waiting is emailed and the first to accept gets the place. The hours are a setting, `late_window_hours` in the config.

**Q14.** How long before a trip starts should the reminder email be sent (e.g. 24 hours)?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the 24-hour rule starts. Put them in the config as `reminder_days` and `reminder_hour`.

**Q15.** Should the reminder go only to people with confirmed places, and not to people on the waiting list?

**A.** Yes, only people with a place. And it should say how to drop out.

**Q16.** If someone gains a place after the normal reminder time, should they receive a reminder immediately?

**A.** Yes. Send it to them at once, one time.

**Q17.** If a trip's start time is changed, should going and waiting members get an email, and should the reminder move to the new time (including another reminder if one was already sent)?

**A.** I haven't thought about that. Your call.

**Q18.** How long should a login link stay valid, and should it be usable only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q19.** How long should a session last before the member must log in again?

**A.** Ninety days.

**Q20.** If someone requests a login link for an email that is not a member, should the server still answer 200 and send nothing, so membership isn't revealed?

**A.** Yes. Give exactly the same reply whether or not the address belongs to a member, and send nothing to a stranger. Otherwise anyone could find out who's in the club.

**Q21.** Can organisers sign themselves up for trips like members, and can an organiser create other organisers via POST /members with organiser true?

**A.** Whether organisers sign themselves up, I haven't thought about that. Your call. Whether an organiser can make other organisers that way, I haven't thought about that either. Your call.

**Q22.** Should signing up twice for the same trip be refused with an error, or just return the current status?

**A.** Just return the current state with a 200, the same as the first time, and don't take a second place. They click twice, and an error makes them phone.

**Q23.** Should GET /trips list cancelled and past trips for members, and should they be marked (e.g. a 'cancelled' field)?

**A.** Cancelled trips stay in the list, marked with `cancelled: true`. Past trips are left out unless they're asked for, and the list is soonest first.

**Q24.** Should members (non-organisers) see only the trip summary fields, with going/waiting lists hidden, but perhaps their own status for the trip?

**A.** Mostly, yes. A member sees their own state in `me`: going, waiting with their own position, offered, or none. They never see the waiting list or how long it is. A member with a place also sees who else is going as first name and initial, like "Mary O.", while one without a place only sees how many are going.

**Q25.** Should creating a member with an email that already exists be refused (409), and should email matching ignore upper/lower case?

**A.** Yes, refuse it. Every member has their own address. Addresses are compared ignoring case and spaces.

**Q26.** Are there limits on trip places (must be a positive whole number), and should a starts_at in the past be refused when creating a trip?

**A.** I haven't thought about that. Your call.

**Q27.** May members hold places on multiple trips that start at the same time?

**A.** I haven't thought about that. Your call.

**Q28.** Should organisers receive emails about signups and dropouts, or just inspect attendance through the service?

**A.** I haven't thought about that. Your call.

**Q29.** When a member on the waiting list drops out, should they just leave the list with the people behind moving up, without any email to others?

**A.** Yes, they leave and the people behind close up, with no gaps in the order. As for emailing the others, I haven't thought about that. Your call.

**Q30.** Does the first organiser's email from ORGANISER_EMAIL need a name and phone, or can those be left empty?

**A.** I haven't thought about that. Your call.

**Q31.** While a vacant place is being offered to the waiting list in the late window, may a newly arriving member take it directly, or must they join the waiting list and accept an offer?

**A.** I haven't thought about that. Your call.

**Q32.** If someone joins the waiting list while an offer is open, should they immediately receive the offer and become eligible to accept?

**A.** I haven't thought about that. Your call.

**Q33.** How long should an unanswered late-window offer remain valid?

**A.** It stays open until the trip starts. A seat someone can still grab is better than one that goes empty.

**Q34.** If another place becomes available while an offer is already open, should everyone still waiting receive another email?

**A.** I haven't thought about that. Your call.

**Q35.** Should a member receive a confirmation email when they initially sign up, whether they get a place or join the waiting list?

**A.** I haven't thought about that. Your call.

**Q36.** Should a member receive a confirmation email when they voluntarily drop out?

**A.** I haven't thought about that. Your call.

**Q37.** Which time zone should define “club time” for reminders?

**A.** The club's own time zone, set once and used for everything that's sent and shown. Everyone is in one place, so 9:00 must mean 9:00. It's `timezone` in the config, an IANA name, and `Europe/London` if it isn't set.

**Q38.** How should organisers read and change configuration settings: through HTTP endpoints, or a file under DATA_DIR?

**A.** A file, `DATA_DIR/config.json`, read when the server starts. The numbers will be argued about at the next committee meeting, so they shouldn't be in the code.
