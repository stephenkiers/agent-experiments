# Questions put to the client, and the client's answers

**Q1.** When a trip is cancelled, should everyone going or waiting be emailed, and should signups/waiting lists for it then be closed (refused)?

**A.** Yes, everyone signed up or waiting gets an email. The trip stays in the list marked `cancelled: true` rather than vanishing, because a trip that disappears makes people phone. As for closing sign-ups on it, I haven't thought about that. Your call.

**Q2.** When someone drops out of a full trip, should the first person on the waiting list be promoted automatically and emailed? (I assume yes.)

**A.** Yes, the first person waiting gets the place automatically and is emailed. That's fair and it's no work for the organiser. The exception is the last 24 hours before the trip. Then nobody is moved up: everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before may never see it.

**Q3.** If an organiser raises a trip's places, should waiting people be promoted automatically in order, and if places are lowered below the number going, should I keep everyone going and just stop promotions? (I assume so.)

**A.** Raising the places: yes, waiting people move up by the normal rules and get an email. Lowering below the number going: nobody is removed. The trip is over-full, new sign-ups go on the waiting list, and nobody moves up until it's back below the limit. The organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q4.** How long before a trip should the reminder be sent (e.g. 24 hours), and should it go only to people going, not those waiting?

**A.** Not 24 hours. Send one reminder 2 days before, at 09:00 club time, set by `reminder_days` and `reminder_hour` in the config. It goes only to people with a place and says how to drop out. Two days leaves time to fill a freed place before the last-24-hours rule starts.

**Q5.** How long should a login link stay valid, and should it be single-use? (I assume 15 minutes, single-use.)

**A.** No, make it 7 days and usable more than once. Members open their mail days late and click twice, and nothing here is worth stealing.

**Q6.** How long should a session last before the member must log in again? (I assume 30 days.)

**A.** 90 days. They shouldn't have to keep logging in.

**Q7.** Should POST /login/request for an unknown email still return 200 without sending anything, so addresses can't be probed? (I assume yes.)

**A.** Yes. Give exactly the same reply whether or not the address belongs to a member, and send nothing to a stranger. Otherwise anyone can find out who's in the club.

**Q8.** When an organiser deletes a member, should their places be released (promoting the waiting list), their waiting entries removed, and their sessions and login links invalidated? (I assume yes.)

**A.** Don't delete them, switch them off. They can't log in any more, and their places on future trips are freed and passed on to whoever's waiting. Past trips still show them, because the club wants its history. The removed member gets no mail.

**Q9.** If a trip's starts_at is changed, should going and waiting people be emailed and the reminder rescheduled to the new time? (I assume yes.)

**A.** I haven't thought about that. Your call.

**Q10.** Can trips be created with a starts_at in the past, and should signup be refused once a trip has started? (I assume refuse both.)

**A.** Yes, refuse sign-up once a trip has started. Creating a trip with a start time in the past I haven't thought about. Your call.

**Q11.** Should signing up twice for the same trip be an error (4xx) or just return the current status unchanged? (I assume return current status with 200.)

**A.** Return the current state with a 200 and take no second place. They click twice, and an error makes them phone.

**Q12.** Should dropping out when not signed up or waiting be a 4xx or a harmless 200? (I assume 4xx.)

**A.** No, make it a harmless 200 with their current state. Same reason: they click twice, and an error makes them phone the organiser.

**Q13.** Should a member who is already going or waiting on a trip be refused if the trip is cancelled, or does dropout on a cancelled trip just return an error? (I assume error.)

**A.** I haven't thought about that. Your call.

**Q14.** Should GET /trips list cancelled trips and past trips, with a flag such as cancelled: true? (I assume yes, with a cancelled field.)

**A.** List trips soonest first, and leave past trips out unless they're asked for. Cancelled trips stay in with `cancelled: true`.

**Q15.** Can organisers create other organisers via POST /members with organiser: true, and can they remove each other or the first organiser? (I assume yes, but never the last organiser.)

**A.** I haven't thought about that. Your call.

**Q16.** Should duplicate member emails be refused (409), with email matching case-insensitive? (I assume yes.)

**A.** Yes. Every member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same one, with a plain message.

**Q17.** Should places be required to be a positive integer (is 0 allowed), and is there any maximum?

**A.** I haven't thought about that. Your call.

**Q18.** Should organisers be able to sign up for trips themselves like members? (I assume yes.)

**A.** I haven't thought about that. Your call.

**Q19.** Should non-organisers see going/waiting names and phones? (I assume no, only the counts via places_taken.)

**A.** Not quite. A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because phone numbers must not get around.

**Q20.** Should members also be able to see their own status on a trip (e.g. a my_status field in GET /trips/{id})? (I assume yes.)

**A.** Yes, a member should see where they stand. Call it `me`, with `status` set to going, waiting, offered or none, plus their `position` when waiting. They aren't shown how long the waiting list is or who's on it.

**Q21.** Should places_taken count only people going (not waiting)? (I assume yes.)

**A.** Yes, only places actually taken. A booking with a guest counts 2 in `places_taken`.

**Q22.** Is it fine that emails are sent for signup confirmation, waiting-list placement, promotion, dropout confirmation, cancellation, and trip changes, each with its own kind word?

**A.** What matters most to me is that every mail is plain text from a person. Replies go to the trip's contacts by name through `reply_to`, never a no-reply address, because they reply to emails. Ask me about specifics.

**Q23.** Should a reminder be skipped for a trip cancelled before the reminder time, and for someone who dropped out beforehand? (I assume yes.)

**A.** The reminder only goes to people who have a place, so someone who dropped out doesn't get one. A trip cancelled before the reminder time I haven't thought about. Your call.

**Q24.** If the clock jumps past the reminder time (e.g. signup happens after the reminder window has already passed), should a reminder still be sent or skipped? (I assume skipped.)

**A.** Don't skip it. If someone gets a place after the reminder time has passed, send them the reminder at once, one time.

**Q25.** Should the server remember sent reminders across a restart so none are sent twice? (I assume yes.)

**A.** Yes. Each reminder is sent exactly once, whatever restarts or clock jumps happen.

**Q26.** What time zone is 'club time' for the 09:00 reminder (e.g. Europe/London, which has daylight saving)?

**A.** The club's own time zone, set once in the config as `timezone` with an IANA name. If it's not set, use `Europe/London`, daylight saving and all. Everyone is in one place, so 9:00 must mean 9:00 on their clocks.

**Q27.** Where should the config with `reminder_days` and `reminder_hour` live (e.g. a `config.json` in the repository root), and are 2 and 9 the defaults?

**A.** Put it in `DATA_DIR/config.json`, not the repository. Every key is optional, and yes, `reminder_days` defaults to 2 and `reminder_hour` to 9. Those numbers will be argued about at the next committee meeting, so they mustn't live in code.

**Q28.** How does a member sign up with a guest? The contract body is `{}`, so may I add an optional `guests` number (0 or 1, or more?) to the signup body?

**A.** Not a number. A member may bring one guest per trip, and the guest is named, so the sign-up body carries an optional `guest_name`. The guest takes a place, so that booking counts 2. Partners come along, but more than one guest would crowd members out.

**Q29.** If only one place is left and someone signs up with a guest (needing 2), should they go on the waiting list, take the one place without the guest, or be refused?

**A.** They go on the waiting list together. A member and their guest are one booking, and the guest never holds a place alone.

**Q30.** Who are a trip's 'contacts' for `reply_to`: should organisers set them on the trip (names and emails, optional on create), and what should `reply_to` be if none are set (the first organiser's address)?

**A.** A trip's `contacts` is a list of organiser member ids, not names and emails typed in. It starts as the organiser who made the trip and can be changed with `PATCH /trips/{id}`. Replies go to all of them. If none are left, `reply_to` is the `club_contact` address from the config, not the first organiser.

**Q31.** In the last 24 hours, when a place frees up and everyone waiting is emailed, may I treat `POST /trips/{id}/accept` as a body of `{}` that returns 200 `{"status": "going"}` if they got the place and a 4xx if someone else already took it?

**A.** Yes, `{}` in and 200 `{"status": "going"}` for whoever wins. Anyone who loses gets a refusal with a plain `message` saying the place has gone.
