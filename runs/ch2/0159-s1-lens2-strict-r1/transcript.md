# Questions put to the client, and the client's answers

**Q1.** When a member drops out of a full trip and people are waiting, should the first person on the waiting list automatically get the place (and an email), or should an organiser approve it?

**A.** Automatically. The first person waiting gets the place and an email. It's fair and it's no work for the organiser.

**Q2.** When a trip is full and a member signs up, should they always be put on the waiting list automatically?

**A.** Yes. They go on the waiting list and are told their position.

**Q3.** Should organisers be able to sign members up for a trip or remove them on their behalf (not in the contract), and should a member be able to see or change only their own sign-ups?

**A.** Yes, organisers can sign a member up or drop them out for them, because some members phone instead. Put a `member_id` in the body, and the member gets an email. A member can only act for themselves; if they try it for someone else, it's refused.

**Q4.** If someone requests a login link for an email that isn't a member, should the API still answer 200 without sending anything (so membership isn't revealed), or tell them it's unknown?

**A.** Give exactly the same reply whether or not the address is a member, and send nothing to a stranger. Otherwise anyone can find out who's in the club.

**Q5.** How long should a login link stay valid, and should it be usable only once? (Suggestion: 15 minutes, single use.)

**A.** No, not 15 minutes. Seven days, and it can be used more than once. Members open their mail days late and click twice, and there's nothing here worth stealing.

**Q6.** How long should a session last before the member must log in again? (Suggestion: 30 days, or until they log out.)

**A.** 90 days. I don't want them logging in again every month.

**Q7.** Should members see who else is going or waiting (names), or only counts such as places_taken, with names and phones visible to organisers only? Is it right that only organisers ever see phone numbers?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going, and nobody but organisers sees who's waiting. Yes, phone numbers and full names are for organisers only.

**Q8.** When an organiser deletes a member, should that member be removed from all trips (with waiting people promoted), their sessions stop working immediately, and they be unable to log in afterwards? Should their personal data be erased, and should past trip records keep their name?

**A.** Don't delete them, switch them off. They can't log in. Their places on future trips are freed and passed on to whoever's waiting, and past trips still show them. The club wants its trip history. They don't get an email about it.

**Q9.** Can an organiser create another organiser (organiser: true in POST /members) and demote or remove other organisers, and should the last remaining organiser be protected from removal?

**A.** I haven't thought about that. Your call.

**Q10.** If an organiser raises a trip's places, should waiting people be promoted automatically in order? And if they lower it below the number already going, should anyone be removed, or should the change be refused?

**A.** Raising the places moves people up by the normal rules, and they get an email. Lowering it below the number going removes nobody and isn't refused. The trip is just over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q11.** What should happen when a member who is going or waiting tries to sign up again for the same trip: a harmless success, or an error?

**A.** A harmless success. Return 200 with their current state, the same place or the same waiting position. They click twice, and an error makes them phone.

**Q12.** Should members be able to sign up for a trip that is cancelled, or one whose start time is in the past, and what error is expected?

**A.** Once a trip has started, nobody can sign up. Refuse it with a plain sentence in `message`. A cancelled trip I haven't thought about. Your call.

**Q13.** Should signing up or dropping out be blocked once a trip has started, or within some cut-off before it (for example, no dropping out in the last 24 hours)?

**A.** Blocked once it's started, both ways. A drop-out after the start is refused with a plain message saying the trip has started, and they still show as going. There's no cut-off before the start, though. They can drop out in the last 24 hours.

**Q14.** When a trip is cancelled, should everyone going or waiting get an email, and should the trip remain visible in GET /trips marked as cancelled, or disappear?

**A.** Both. Email everyone going or waiting. The trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone.

**Q15.** How long before the trip should the reminder be sent (e.g. 24 or 48 hours), and should it go only to people going, or also to those waiting?

**A.** Two days before, at 09:00 club time, and only to people with a place. It should say how to drop out. Two days leaves time to fill a freed seat. Make the timing settings in the config: `reminder_days` and `reminder_hour`.

**Q16.** If an organiser changes a trip's start time, should going and waiting people be emailed, and should the reminder be rescheduled to the new time?

**A.** I haven't thought about that. Your call.

**Q17.** If a trip is created or moved so that the reminder time has already passed, should a reminder still be sent right away, or skipped?

**A.** I haven't thought about that. Your call.

**Q18.** Should a member who dropped out and signs up again go to the back of the waiting list or get their place back if one is free?

**A.** Back of the queue. They don't keep their old spot.

**Q19.** Should members get a 'you're on the waiting list' email and a 'you're going' email on signup, or only emails for changes they didn't cause themselves (like promotion or cancellation)?

**A.** I haven't thought about that. Your call.

**Q20.** Should GET /trips by default show past trips and cancelled trips, or only upcoming ones?

**A.** Upcoming only, soonest first, and past trips only if asked for. Cancelled ones stay in the list, marked cancelled.

**Q21.** Is it fine for emails to be unique per member, treated case-insensitively, so a duplicate POST /members gets a 409?

**A.** Yes. Every member has their own address, compared ignoring case and spaces, and a second member with the same address is refused. Refuse it with a plain sentence. The exact status code is your call.

**Q22.** Can members update their own details like name, phone or email, or only organisers?

**A.** I haven't thought about that. Your call.

**Q23.** Should an organiser be able to set places to zero, and is there a maximum number of places or a limit on title length?

**A.** I haven't thought about that. Your call.

**Q24.** Should the server limit repeated login requests per email address or per client (e.g. a few per hour) to prevent spamming members with emails or guessing tokens?

**A.** Yes, at most three login links per email address per hour, counting addresses that aren't members too. Past that, send nothing but give the same reply. A limit per client I haven't thought about.

**Q25.** Should emails to members (changes, reminders) include only the minimum needed (trip title and time) and never other members' personal details?

**A.** I haven't thought about that. Your call.

**Q26.** Is it acceptable that the login link host is fixed as https://club.example, or should it come from a configuration setting?

**A.** I haven't thought about that. Your call.

**Q27.** Should organisers also be emailed when someone signs up or drops out, or is that unnecessary?

**A.** I haven't thought about that. Your call.

**Q28.** Do you need an audit record of organiser actions (who deleted a member, cancelled a trip, etc.), and if so how long should it be kept?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check. How long to keep it I haven't thought about.

**Q29.** How long should data about past trips and deleted members be kept before it is removed, if at all?

**A.** I haven't thought about that. Your call.

**Q30.** Since a login link is valid for 7 days and reusable, anyone who gets the email (forwarded, shared mailbox) gets in for a week. Do you accept that, or should a link stop working once a newer link is requested for the same address?

**A.** I accept it. Members open their mail days late and click twice, and there's nothing here worth stealing. Whether an older link should stop when a newer one is requested, I haven't thought about. Your call.

**Q31.** Should logging out be supported (an endpoint that ends the session immediately), and should a member's existing sessions stop at once when an organiser switches them off or demotes them?

**A.** A switched-off member can't get in at all. That's the point of switching them off. A logout endpoint and what happens on demotion I haven't thought about. Your call.

**Q32.** Can an organiser create other organisers and demote or deactivate them, and should the last active organiser be protected from deactivation or demotion so the club can't be locked out?

**A.** I haven't thought about that. Your call.

**Q33.** Can members edit their own name, phone or email, or only organisers (and if organisers, via which endpoint, e.g. PATCH /members/{id})?

**A.** I haven't thought about that. Your call.

**Q34.** Should a deactivated member be able to be reactivated, and does their email address stay reserved or can it be reused for a new member?

**A.** I haven't thought about that. Your call.

**Q35.** Should sign-up and drop-out be refused on a cancelled trip, and with what message?

**A.** I haven't thought about that. Your call.

**Q36.** Can an organiser who is also a member sign themselves up and drop out like anyone else, and when an organiser signs another member up for a full trip, should that member go on the waiting list like anyone else or can the organiser override the limit?

**A.** An organiser signing someone up for a full trip doesn't override anything. The member goes on the waiting list like anyone else and is told their position. Organisers signing themselves up I haven't thought about. Your call.

**Q37.** When an organiser lowers places below the number going and someone then drops out, should the freed place go to the waiting list only once going falls below places? Also, is zero a valid number of places, and are there limits on places or title length?

**A.** Yes, nobody moves up from the waiting list until the number going is below the places. Zero places and limits on places or title length I haven't thought about. Your call.

**Q38.** What should emails contain and who gets them: only the trip title, time and what changed (never other members' names or phone numbers)? Should a member be emailed when they sign up themselves, or only for changes they didn't cause (promotion, cancellation, an organiser acting for them)? Should organisers be emailed on sign-ups and drop-outs?

**A.** When an organiser acts for a member, the member gets an email. What the emails contain, emails for a member's own sign-up, and emails to organisers on sign-ups and drop-outs I haven't thought about. Your call.

**Q39.** What time zone is 'club time' for the 09:00 reminder (e.g. Europe/London, with daylight saving)? Should reminder_days, reminder_hour and the login link host (default https://club.example) live in a config file or environment variables?

**A.** The club's own time zone, set once, and every time shown or sent is in it, so 09:00 means 09:00 local, daylight saving and all. It goes in `DATA_DIR/config.json` as `timezone`, `Europe/London` if it's not set, with `reminder_days` and `reminder_hour` in the same file. The link host I haven't thought about. Your call.

**Q40.** If a trip's start time is changed, should going and waiting people be emailed, and should the reminder move to the new time (and be sent again if it was already sent)?

**A.** I haven't thought about that. Your call.

**Q41.** If a trip is created or moved so the reminder time has already passed, should the reminder be sent right away or skipped?

**A.** I haven't thought about that. Your call.

**Q42.** Should the audit log at GET /log be append-only (no one, organisers included, can edit or delete entries), how long should it be kept, and should it support filtering by date or member?

**A.** I haven't thought about that. Your call.

**Q43.** Should organisers see cancelled and past trips in GET /trips with the same default (upcoming only), and how should past trips be requested (e.g. ?past=1)?

**A.** Upcoming trips only, soonest first, with cancelled ones left in and marked `cancelled: true`. Past trips only show if asked for. How they're asked for is your call.
