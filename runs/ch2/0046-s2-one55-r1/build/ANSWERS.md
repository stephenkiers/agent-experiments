# Questions put to the client, and the client's answers

**Q1.** When a place opens on a full trip, should the first person waiting be moved in automatically, or be offered the place and have to accept it (and if so, how long do they get)?

**A.** Moved in automatically, and they get an email saying so. It's fair and it's no work for the organiser.

**Q2.** Is there a cut-off after which members can no longer drop out, or should late dropouts be allowed but flagged or reported to the organiser?

**A.** I haven't thought about that. Your call.

**Q3.** Is there a cut-off for signing up or for promotion from the waiting list (e.g. nobody gets moved in during the last 24 hours before the trip)?

**A.** Yes. In the last 24 hours a freed place isn't handed out automatically. Everyone waiting gets an email and the first to accept gets it, because someone moved in an hour before may never see it and the seat goes empty. Make the hours a setting, `late_window_hours`. Separately, nobody can sign up once a trip has started.

**Q4.** How long before a trip should the reminder be sent, and should there be just one?

**A.** Just one, 2 days before at 09:00 club time, and only to people with a place. It should say how to drop out. Two days gives time to fill a freed place before the 24-hour rule starts. Make the days and hour settings, `reminder_days` and `reminder_hour`.

**Q5.** Should people on the waiting list get any reminder or a final 'you didn't get a place' email, or only people who are going?

**A.** The reminder goes only to people who are going. I haven't thought about a 'you didn't get a place' email. Your call.

**Q6.** If someone gets a place after the reminder time has already passed, should they get a reminder straight away, or is the 'you have a place' email enough?

**A.** Send them the reminder straight away, once.

**Q7.** If an organiser reduces places below the number already going, should the change be refused, should the most recent signups be moved to the top of the waiting list, or should everyone keep their place?

**A.** Everyone keeps their place. The tool doesn't throw anyone off a trip by itself. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out.

**Q8.** If an organiser increases places, should waiting members be moved in automatically, in waiting list order?

**A.** Yes. They move up by the normal rules and get an email, the same as when someone drops out.

**Q9.** Which trip changes should email members (title, date/time, number of places), and should waiting members be told as well as those going?

**A.** I haven't thought about that. Your call.

**Q10.** If a trip's date or time changes, should people keep their places automatically, and should the reminder be sent again for the new date even if one already went out?

**A.** I haven't thought about that. Your call.

**Q11.** When a trip is cancelled, who should be emailed, and can a cancelled trip ever be reinstated?

**A.** Everyone signed up or waiting gets an email, and the trip stays in the list marked cancelled, `"cancelled": true`. A trip that vanishes makes people phone. I haven't thought about bringing a cancelled trip back. Your call.

**Q12.** Should cancelled and past trips still appear in the trip list for members, for organisers, or not at all?

**A.** Cancelled trips stay in the list, marked cancelled, so nobody wonders where they went. Past trips are left out unless someone asks for them, and the list runs soonest first.

**Q13.** When a member is removed, should they be dropped from all upcoming trips (promoting people from the waiting list), and should they or the organisers be emailed about it?

**A.** Yes. Their places on upcoming trips are freed and passed on to whoever is waiting, by the normal rules. The removed member gets no email. I haven't thought about telling the organisers. Your call.

**Q14.** Should a removed member's name and phone be erased entirely, or kept on records of past trips?

**A.** Kept. A removed member is switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q15.** If a removed member rejoins with the same email, should their old record be restored or should they start fresh?

**A.** I haven't thought about that. Your call.

**Q16.** Should organisers be emailed about anything, such as dropouts, promotions from the waiting list or a trip filling up, and if so which organisers?

**A.** I haven't thought about that. Your call.

**Q17.** Should members get a confirmation email for actions they take themselves (signing up, joining the waiting list, dropping out)?

**A.** I haven't thought about that. Your call.

**Q18.** If someone drops out and then signs up again, do they go to the back of the queue, and is there any limit on doing this?

**A.** They go to the back. I haven't thought about a limit. Your call.

**Q19.** Can organisers add or remove a particular member on a trip themselves (for people who phone in), including going over the limit or jumping the waiting list?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, because some members phone. The member gets an email about it. Pass `member_id` in the sign-up or drop-out body. I haven't thought about going over the limit or jumping the queue. Your call.

**Q20.** Do organisers also sign up for trips like ordinary members, and does a trip leader need a place that counts towards the limit?

**A.** I haven't thought about that. Your call.

**Q21.** Should ordinary members be able to see who else is going on a trip (names only, or nothing beyond the count)?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only.

**Q22.** Should members be able to see their own status and waiting list position on a trip after signing up?

**A.** Yes. They see their own state: going, waiting with their own position, offered, or none. Put it under `me` with a `status`, plus `position` when waiting. They don't see how long the waiting list is or who is on it.

**Q23.** Can members be on two trips that overlap or fall on the same day, or should that be blocked?

**A.** I haven't thought about that. Your call.

**Q24.** Is there any limit on how many upcoming trips one member can sign up for, or any priority for people who missed out before?

**A.** I haven't thought about a limit. As for priority, it's first come, first served.

**Q25.** Do trips open for signup as soon as they're created, or should organisers be able to set a date when signups open?

**A.** I haven't thought about that. Your call.

**Q26.** Can members bring guests or sign up someone else, such as a partner or child?

**A.** A member may bring one guest per trip. The guest is named and takes a place. Partners come along, and more than one would crowd members out. The sign-up can carry `guest_name`.

**Q27.** How long should an emailed login link remain valid, and should it work only once?

**A.** Seven days, and it works more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q28.** How long should a member stay logged in before needing a new link?

**A.** Ninety days.

**Q29.** If someone who isn't a member asks for a login link, is it right to reply the same as usual but send nothing?

**A.** Yes, exactly the same reply, and no mail goes out. Otherwise anyone could find out who is in the club.

**Q30.** Should organisers be able to make other members organisers or take the role away later, or is setting it when the member is added enough?

**A.** I haven't thought about that. Your call.

**Q31.** Can organisers remove other organisers, including the first one, as long as at least one organiser remains?

**A.** I haven't thought about that. Your call.

**Q32.** Do you need a way to edit a member's details (name, phone, email), and can members edit their own?

**A.** I haven't thought about that. Your call.

**Q33.** Do you need to import your existing 200 members in bulk, for instance from a spreadsheet, or will organisers add them one at a time?

**A.** I haven't thought about that. Your call.

**Q34.** What timezone should dates and times be shown in within emails (e.g. UK time, including summer time)?

**A.** The club's own time zone, set once and used in everything sent and shown, so 9:00 means 9:00. It's the `timezone` setting, an IANA name with `Europe/London` as the default. Write times as 24-hour HH:MM.

**Q35.** Besides title, start time and places, do trips need other details such as meeting point, description, difficulty or cost, especially for reminder emails?

**A.** I haven't thought about that. Your call.

**Q36.** Is there any payment or deposit involved in holding a place?

**A.** Not in the tool. Money and reservations are the trip organiser's business.

**Q37.** Do organisers need to record who actually turned up after a trip?

**A.** I haven't thought about that. Your call.

**Q38.** Do organisers need a history of who signed up and dropped out, and when, to settle disputes?

**A.** I haven't thought about that. Your call.

**Q39.** Should phone numbers be visible to all organisers for every trip, including after it has happened, or should they be removed after some time?

**A.** Phone numbers are for organisers only, so they don't get around. I haven't thought about removing them after a while. Your call.

**Q40.** Is there anything that has gone wrong with how you run sign-ups today that this service must get right?

**A.** Nothing comes to mind. Ask me about anything specific.

**Q41.** How will the settings (`timezone`, `reminder_days`, `reminder_hour`, `late_window_hours`) be set and changed: a file in `DATA_DIR` (what name and format?), environment variables, or an organiser API call?

**A.** A file, `DATA_DIR/config.json`, read when the server starts, with every key optional: `timezone`, `reminder_days`, `reminder_hour`, `late_window_hours` and so on. The numbers will be argued about at the next committee meeting, so they mustn't be in the code.

**Q42.** If a member signing up with a guest finds only one place free, should both wait until two are free, should the member go and the guest wait, or should they be asked to choose?

**A.** They wait together until two places are free. A member and their guest are one booking, and a guest never holds or waits for a place alone.

**Q43.** If the first people waiting are a member and guest (needing two places) and only one place frees, should it pass to the next single person, or be held until a second place opens?

**A.** It goes to the next single person, and the pair stays first in line. An empty seat is worse than a skipped turn.

**Q44.** Can a member who is already going or waiting add or remove just their guest later, and if a guest is added to a full trip, what happens to the member's own place?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full it's refused with a plain message and the member keeps their own place unchanged, because a guest never waits alone. I haven't thought about removing just the guest. Your call.

**Q45.** In the last 24 hours, how does someone accept an offered place: by calling the normal sign-up again, or some other way you expect the screens to use (and does the offer stay open until the trip starts)?

**A.** They call `POST /trips/{id}/accept` with `{}`, and it answers 200 with `{"status": "going"}`. Yes, the offer stays open until the trip starts.

**Q46.** While a freed place is on offer to the waiting list in the last 24 hours, can someone who isn't on the list sign up and take it, or do they join the waiting list?

**A.** I haven't thought about that. Your call.

**Q47.** In the last 24 hours, if one place is free and a waiting member with a guest accepts, should the member be able to go without the guest, or must they wait for two places?

**A.** I haven't thought about that. Your call.

**Q48.** When places are offered in the last 24 hours, should a member who doesn't respond or says no keep their spot on the waiting list and be emailed again each time another place frees?

**A.** Yes. Everyone waiting keeps their place in the queue and gets an email each time a place frees in the last 24 hours. The tool doesn't take anyone off by itself.

**Q49.** Once a trip has started, can organisers still add or drop people (for example to correct the record), or is the list frozen for everyone?

**A.** I haven't thought about that. Your call.

**Q50.** Who should see a guest's name: only organisers, or also other members with a place (and if so, shown as first name and initial like members)?

**A.** Organisers see it: put `guest_name` on the entry in their `going` and `waiting` lists. I haven't thought about other members seeing it. Your call.

**Q51.** Should a member with a guest get the same single reminder and emails on the guest's behalf, with no separate contact details needed for the guest?

**A.** I haven't thought about that. Your call.

**Q52.** Are any trips longer than one day, so that a trip should still be listed as current after its start time (and if so, how would we know when it ends)?

**A.** I haven't thought about that. Your call.

**Q53.** If the service is down when a reminder or other timed email is due, should it be sent late when it restarts (as long as the trip hasn't started), or skipped?

**A.** Each reminder goes out exactly once, even if the server restarts or the clock jumps past the reminder time.

**Q54.** Is there any time of day when automatic emails such as waiting-list promotions or late offers should be held back, or is sending immediately at any hour fine?

**A.** I haven't thought about that. Your call.

**Q55.** Should every member-facing email carry anything specific, such as the club's name or an organiser's contact address or phone number to reply to if there's a problem?

**A.** Replies go to the trip's contacts by name, never a no-reply address, because members reply to emails and a person must get it. Put them in `reply_to` as a list, and if a trip has no contacts left, use `club_contact` from the config.
