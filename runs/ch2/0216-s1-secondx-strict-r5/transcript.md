# Questions put to the client, and the client's answers

**Q1.** When someone drops out of a full trip and people are waiting, should the first person on the waiting list be promoted to 'going' automatically (and emailed), or should an organiser decide?

**A.** Automatically. The first person waiting gets the place and an email saying so. It's fair and it's no work for the organiser.

**Q2.** Should signups (including joining the waiting list) close a set amount of time before a trip starts, and if so, how long before? Or do they stay open until the trip starts?

**A.** They stay open until the trip starts. Once it has started, nobody can sign up.

**Q3.** Until when may members drop out of a trip? Is there a withdrawal deadline, or can they drop out at any time, including after the trip has started?

**A.** Any time up to the start. After the trip has started it's too late: refuse it with a plain message saying the trip has started, and keep them shown as going. Money and reservations are the organiser's business, not the tool's.

**Q4.** If waiting-list promotions are automatic, should they stop a set amount of time before departure, and how long before?

**A.** Yes. In the last 24 hours a freed place isn't given out automatically, because someone moved up an hour before may never see it and the seat goes empty. Instead everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it.

**Q5.** Should members be able to sign up for a trip that has already started or been cancelled? I plan to refuse with a 4xx; is that right?

**A.** For a trip that has started, yes, refuse it. For a cancelled trip I haven't thought about it. Your call.

**Q6.** When an organiser increases a trip's places, should waiting people be promoted automatically in order? When places are reduced below the number going, should anyone be removed (and if so, who) or should the existing signups stay?

**A.** When places go up, the people waiting move up by the normal rules and get an email. When places are cut below the number going, nobody is removed. The trip is just over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q7.** When a trip is cancelled, should everyone going or waiting be emailed, and should the trip remain visible in GET /trips (with a cancelled flag) or disappear?

**A.** Both. Email everyone going or waiting, and keep the trip in the list marked `cancelled: true`. A trip that vanishes makes people phone.

**Q8.** Should organisers be allowed to edit or cancel trips after they have started?

**A.** I haven't thought about that. Your call.

**Q9.** Which actions should trigger confirmation emails to members: getting a place, joining the waiting list, and voluntarily dropping out?

**A.** Moving up from the waiting list gets an email. I haven't thought about the others. Your call.

**Q10.** How long should a login link stay valid, and should it be single-use?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q11.** Should requesting a new login link invalidate any earlier unused links for that member?

**A.** I haven't thought about that. Your call.

**Q12.** How long should login sessions last before the member has to request a new link?

**A.** 90 days.

**Q13.** Should POST /login/request for an email that isn't a member still return 200 (without sending mail), to avoid revealing who is a member?

**A.** Yes. Give exactly the same reply, status and body, whether or not they're a member. Otherwise anyone can find out who's in the club.

**Q14.** How long before a trip should the reminder email be sent (e.g. 24 hours), and should it go only to members who are going (not those waiting)?

**A.** One reminder, two days before, at 09:00 club time, and only to people with a place. It should say how to drop out. Two days leaves time to fill a freed place before the 24-hour rule starts. Keep the days and the hour in the config as `reminder_days` and `reminder_hour`.

**Q15.** When an organiser changes a trip's start time, should everyone going or waiting be emailed about the change, and should the reminder move to the new time?

**A.** I haven't thought about that. Your call.

**Q16.** If a member has already received a reminder and the trip is rescheduled, should they receive another reminder before the new start time?

**A.** I haven't thought about that. Your call.

**Q17.** If someone signs up or is promoted after the scheduled reminder time but before the trip starts, should they receive a reminder immediately?

**A.** Yes. Send them the reminder at once, one time.

**Q18.** If the service was offline when a reminder was due, should it send the missed reminder when it restarts (provided the trip has not started), or skip it?

**A.** Each reminder goes out exactly once. If the server was down when it was due, it sends it once when it comes back, never twice and never skipped.

**Q19.** Which trip edits besides start-time changes (e.g. title or number of places) should trigger emails to people going or waiting, even when their booking status stays the same?

**A.** I haven't thought about that. Your call.

**Q20.** Should organisers receive emails about members signing up, joining the waiting list, dropping out or being promoted (and which organisers), or should they just check attendance through the service?

**A.** I haven't thought about that. Your call.

**Q21.** When an organiser deletes a member, should their trip places be freed (promoting waiting people), and should their sessions and login links stop working immediately?

**A.** Don't delete them. Switch them off so they can't log in. Their places on future trips are freed and passed on by the normal rules. The removed member gets no email.

**Q22.** When a member is deleted, should their personal details and past attendance be erased from historical trip records and stored outgoing emails, or retained for club records?

**A.** Keep them. A removed member is switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q23.** Can a member who is already going or waiting sign up again? I plan to return their existing status unchanged rather than an error; is that fine?

**A.** Yes, that's right. Return 200 with their current state, the same place or waiting position, and take no second place. They click twice, and an error makes them phone.

**Q24.** Can organisers create other organisers via POST /members with organiser true, and can an organiser be deleted (including the last one)?

**A.** I haven't thought about that. Your call.

**Q25.** Should GET /trips show past trips or only upcoming ones? And should non-organisers see only places_taken counts without names?

**A.** Upcoming trips only, soonest first, with past trips if someone asks for them. On names: a member who has a place sees the others going as first name and initial, in a `going` list like `{"name": "Mary O."}`. A member without a place sees only how many are going. Full names and phone numbers are for organisers only.

**Q26.** Should an organiser be able to add or remove a specific member from a trip on their behalf, or is that out of scope for now?

**A.** Yes, in scope. Some members phone. An organiser signs them up or drops them out by putting `member_id` in the body, and the member gets an email about it. A member can't do that for someone else.

**Q27.** Should adding a member send them a welcome email explaining how to log in (containing a login link)?

**A.** I haven't thought about that. Your call.

**Q28.** Should the email for a member joining the waiting list state their waiting position, and should notifications go out when their position changes as people ahead drop out?

**A.** I haven't thought about that. Your call.

**Q29.** May a member sign up for multiple trips with the same start time?

**A.** I haven't thought about that. Your call.

**Q30.** Which timezone should be used when displaying trip times in emails?

**A.** The club's own time zone, set once as `timezone` in the config, used everywhere. Everyone's in one place, so '9:00' must mean 9:00. Write times as 24-hour HH:MM.

**Q31.** What contact address should notification emails give members for questions about a trip?

**A.** Replies go to the trip's contacts, so put them in `reply_to`. A trip has `contacts`, chosen from the organisers and starting as whoever made the trip. If none are left, use the `club_contact` address from the config.

**Q32.** How long should past trips and attendance records be kept?

**A.** I haven't thought about that. Your call.

**Q33.** In the last 24 hours before a trip, when a place becomes free and people are waiting, are places reserved for those already on the waiting list (who must accept an offer), or may a new signup take a free place immediately?

**A.** In the last 24 hours the freed place is offered to everyone waiting, and the first of them to accept with `POST /trips/{id}/accept` gets it. Whether a brand-new sign-up could take it first, I haven't thought about that. Your call.

**Q34.** May anyone currently on the waiting list accept a free place, or only someone who received an email offering that specific place?

**A.** Only someone who was offered it. In the last 24 hours that's everyone waiting, because they all get the email.

**Q35.** Should an offer of a freed place remain valid until the trip starts, or should it expire sooner (and if so, when)?

**A.** It stays open until the trip starts. If the place is still empty a set number of hours before the start, the organisers get an email. Make that a setting, `empty_place_alert_hours`, 6 unless changed.

**Q36.** Which timezone should the club use for reminders and email times (for example Europe/London or America/Vancouver)?

**A.** It's set once in the config as `timezone`, an IANA name, and used everywhere. If it isn't set, use Europe/London.

**Q37.** What email address should be used as club_contact when a trip has no active organiser contacts?

**A.** It goes in the config as `club_contact`, and the club fills it in. Which address the club uses, I haven't thought about that. Your call.

**Q38.** How will the service receive its configuration, including timezone, reminder_days, reminder_hour and club_contact?

**A.** From `DATA_DIR/config.json`, read at start. Every key is optional, so the committee can change the numbers without anyone touching the code.

**Q39.** If a trip is rescheduled so it is more than 24 hours away again, should available places immediately go to the first people waiting, even if acceptance emails have already been sent?

**A.** I haven't thought about that. Your call.

**Q40.** When an organiser is switched off, should they also stop being a trip contact, with emails using the remaining contacts or club_contact?

**A.** I haven't thought about that. Your call.

**Q41.** If the server comes back online after a trip has already started, should it still send any missed reminders?

**A.** I haven't thought about that. Your call.
