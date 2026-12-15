# Questions put to the client, and the client's answers

**Q1.** When a member drops out of a trip they were going on and people are waiting, should the first person on the waiting list be promoted automatically and emailed, or should an organiser confirm it?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair, and it's no work for the organiser.

**Q2.** When an organiser raises a trip's places, should waiting members be promoted automatically in order? When they lower it below the number already going, should anyone be removed or should the extra people keep their places?

**A.** Raising places: yes, the people waiting move up by the normal rules and each gets an email. Lowering below the number going: nobody is removed. The trip is just over-full, takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q3.** Should signing up for a trip that has already started, or that is cancelled, be refused with a 4xx error?

**A.** A trip that has started, yes, refuse it. Make sure the refusal has a `message` in a plain full sentence a member could read, because the screens show it as it is. For cancelled trips I haven't thought about that. Your call.

**Q4.** If a member signs up twice for the same trip (already going or waiting), should it return the current status with 200 or an error such as 409?

**A.** 200 with their current state, the same as the first time, including waiting and their position. They click twice, and an error makes them phone the organiser.

**Q5.** Should dropping out when the member is not signed up be an error (4xx) or a harmless 200?

**A.** A harmless 200 that returns their current state. They click things twice, and an error just makes them phone.

**Q6.** How long should a login link stay valid, and can it be used only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and there's nothing here worth stealing.

**Q7.** If someone asks for a login link with an email that is not a member, should the server still answer 200 and send nothing (so membership isn't revealed), or return an error?

**A.** Give exactly the same reply whether or not the address belongs to a member, and send nothing to a stranger. Otherwise anyone can find out who's in the club.

**Q8.** How long should a session last before it expires and the member must log in again, if at all?

**A.** Ninety days. Nobody wants to be logging in again every week.

**Q9.** Do members (non-organisers) see the going and waiting lists? I assume only organisers see names and phone numbers of other members, and members see only basic trip fields and counts.

**A.** Partly right. A member with a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Phone numbers and full names are for organisers only. Members don't see the waiting list or how long it is either, only their own position.

**Q10.** Can an organiser create other organisers (POST /members with organiser true), and can organisers delete other organisers, including the first one set by ORGANISER_EMAIL? Should the last organiser be protected from deletion?

**A.** I haven't thought about that. Your call.

**Q11.** When an organiser deletes a member, should their places on trips be released (promoting waiting people), their waiting entries removed, and their sessions stop working immediately?

**A.** Don't delete them, switch them off. They can't log in any more, their places on future trips are freed and passed on to whoever's waiting, and past trips still show them. The club wants its trip history.

**Q12.** When a trip is cancelled, should everyone going or waiting be emailed, and should the reminder be skipped for it?

**A.** Yes, everyone going or waiting gets an email, and the trip stays in the list with `cancelled: true`. A trip that just vanishes makes people phone. On the reminder, I haven't thought about that. Your call.

**Q13.** If an organiser moves a trip's start time (PATCH starts_at), should going and waiting members be emailed, and should the reminder be rescheduled to the new time?

**A.** I haven't thought about that. Your call.

**Q14.** Which emails should members get when something changes for them: signed up, put on waiting list, promoted from waiting list, dropped out, trip cancelled, trip changed, removed from the club?

**A.** The one that matters most is that someone moved up from the waiting list is emailed, so nobody misses a place they've been given. Ask me about specifics.

**Q15.** How long before a trip starts should the reminder email be sent (e.g. 24 or 48 hours)?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the last 24 hours. Put them in the config as `reminder_days` and `reminder_hour`, because the committee will argue about them.

**Q16.** Should the reminder go only to members who are going, or also to those on the waiting list?

**A.** Only people with a place. It should also tell them how to drop out.

**Q17.** Should GET /trips include cancelled and past trips, or hide them?

**A.** Leave past trips out unless someone asks for them, and list them soonest first. Cancelled trips stay in the list, marked with `cancelled: true`.

**Q18.** Should a member's own status on a trip (going, waiting, position) be shown to them?

**A.** Yes. A member looking at a trip sees their own state in `me`, with a `status` of going, waiting, offered or none, and their `position` when they're waiting. They don't see how long the list is.

**Q19.** Should creating a member with an email that already exists be rejected, and should email matching ignore upper/lower case?

**A.** Yes, refuse it. Every member has their own address. Compare addresses ignoring case and spaces, so "Ann@x.com" and "ann@x.com" are the same person.

**Q20.** Can an organiser edit or cancel a trip that has already started?

**A.** I haven't thought about that. Your call.

**Q21.** What limits should I validate: minimum and maximum places (is 0 allowed), non-empty title, and starts_at needing to be in the future when creating a trip?

**A.** I haven't thought about that. Your call.

**Q22.** If the server is restarted after a trip's reminder time has passed but the reminder was not sent, should it still send it as long as the trip has not started?

**A.** Yes. Each reminder goes out exactly once, whatever restarts or clock jumps happen. It's never skipped and never sent twice.

**Q23.** Should a reminder be sent for a trip created less than the reminder period before it starts?

**A.** Yes. Anyone who gets a place after the reminder time has passed gets the reminder straight away, once.

**Q24.** The `me` status can be going, waiting, offered or none, but waiting people are promoted automatically. What does 'offered' mean here: is there a case where a freed place is offered and the member must accept it within a time limit, or should I never use 'offered' and promote straight to 'going'?

**A.** Most of the time a freed place goes straight to the first person waiting, who becomes going. Inside the last 24 hours before a trip it's different: nobody is moved up, everyone waiting is emailed, and the first to accept gets the place with `POST /trips/{id}/accept`. Someone moved up an hour before may never see the email, and the seat goes empty.

**Q25.** Which of these should send an email to the member, besides the promoted-from-waiting email: sign-up confirmed, put on the waiting list, drop-out confirmed, trip cancelled (you said yes), trip time or title changed, or account switched off by an organiser? Or only promotion, cancellation and reminders?

**A.** Trip cancelled: yes, everyone going or waiting. Reminders: yes, to people with a place. Account switched off: no mail to them. Sign-up confirmed, put on the waiting list, drop-out confirmed, and trip time or title changed: I haven't thought about those. Your call.

**Q26.** Which timezone is 'club time' for the 09:00 reminder (for example Europe/London, with daylight saving)?

**A.** The club's own time zone, set once in `config.json` as `timezone`, and Europe/London if it isn't set. Everyone is in one place, so 9:00 has to mean 9:00 on their clock, daylight saving and all.

**Q27.** If an organiser creates a member with the email of a switched-off member, should that be refused, or should it bring the old member back with their history?

**A.** Refuse a second member with the same address, because every member has their own. Bringing a switched-off member back I haven't thought about. Your call.

**Q28.** Can organisers switch off other organisers, including the first one from ORGANISER_EMAIL, and should the last remaining active organiser be protected from being switched off?

**A.** I haven't thought about that. Your call.
