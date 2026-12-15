# Questions put to the client, and the client's answers

**Q1.** When a place frees up, should the first person waiting be given it automatically (and emailed), or be offered it and have to accept? If it is an offer, how long do they have before it passes to the next person?

**A.** Given it automatically, and they get an email saying so. It's fair, and it's no work for the organiser.

**Q2.** Is there a point before a trip (for example the evening before) after which the waiting list should stop moving people up automatically, so nobody is given a place too late to notice? If so, what should happen to the free place?

**A.** Yes. In the last 24 hours before a trip, a freed place is not given out automatically. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before may never see it, and then the seat goes empty. Make the 24 hours a setting, `late_window_hours`.

**Q3.** If an organiser lowers the number of places below the number already going, what should happen: refuse the change, keep everyone and let the trip be over-full, or move the latest sign-ups to the waiting list? If people are moved, do they go to the front of the waiting list?

**A.** Keep everyone and let it be over-full. It takes no more sign-ups, and the organiser sorts it out. Nobody is moved, because the tool doesn't throw anyone off a trip by itself.

**Q4.** Should ordinary members see who else is going on or waiting for a trip (even just names), or only the number of places taken, with names and phone numbers kept for organisers?

**A.** A member who has a place sees the others going as first name and initial, like `{"name": "Mary O."}` in a `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers must not get around.

**Q5.** Can every organiser edit, cancel and see the attendee list for every trip, or only for the trips they created?

**A.** Every organiser can do anything on any trip.

**Q6.** Until when can members sign up, and until when can they drop out themselves: right up to the start, or is there an earlier cut-off (after which they must contact an organiser)? Might the cut-off differ from trip to trip?

**A.** Both right up to the start. Nobody can sign up once a trip has started. I haven't thought about an earlier cut-off or one that differs from trip to trip. Your call.

**Q7.** How long before a trip should the reminder go out: a fixed number of hours (e.g. 24 or 48) or a set time such as 6pm the evening before? Should this be one club-wide setting or set per trip, and might you later want more than one reminder?

**A.** Two days before, at 09:00 club time. It's one club-wide setting, `reminder_days` and `reminder_hour` in `config.json`, because the committee will argue about the numbers. Just one reminder. Two days leaves time to fill a freed place before the last 24 hours.

**Q8.** Who should get the reminder: only people with a place, or also people still on the waiting list (perhaps worded differently, such as a note that they did not get a place)?

**A.** Only people with a place. It should tell them how to drop out.

**Q9.** When a trip's date or time changes, should everyone keep their place and simply be emailed, or should they have to confirm again?

**A.** I haven't thought about that. Your call.

**Q10.** When a trip is changed or cancelled, should people on the waiting list be emailed as well as those going?

**A.** For a cancellation, yes: everyone signed up or waiting is emailed. I haven't thought about other changes. Your call.

**Q11.** When a member is removed from the club, should their places on upcoming trips be freed straight away and given to the next people waiting?

**A.** Yes. Their places on future trips are freed and passed on to the people waiting, by the usual rules.

**Q12.** When a member is removed, should their name, phone and email be erased completely, including from past trips, or should some record be kept? How long should records of who went on past trips be kept, and does a club or privacy rule set this?

**A.** Not erased. They're switched off, not deleted, and past trips still show them, because the club wants its trip history. I haven't thought about how long to keep records or any privacy rule. Your call.

**Q13.** If an organiser raises the number of places, should people waiting be moved up straight away in order and emailed?

**A.** Yes. People waiting move up by the normal rules, and they get an email.

**Q14.** Should an organiser be able to add a member to a trip or take one off on their behalf, for example for someone who phones in?

**A.** Yes. Some members phone. The organiser's sign-up or drop-out carries `member_id`, and the member is emailed. A member can't do it for someone else.

**Q15.** Which trip changes should trigger an email: only date or time, or also a change of title or number of places?

**A.** I haven't thought about that. Your call.

**Q16.** Should members get a confirmation email when they themselves sign up, join the waiting list or drop out, or only when something changes that they did not do themselves?

**A.** I haven't thought about that. Your call.

**Q17.** If a trip is moved to a new date or time after the reminder has already gone out, should a fresh reminder be sent?

**A.** I haven't thought about that. Your call.

**Q18.** If a reminder's normal time has already passed, should it still be sent late: to someone who has only just got a place (or is their confirmation email enough), and to everyone if the server was down when it was due but the trip hasn't started?

**A.** Someone who gets a place after the reminder time gets the reminder at once, one time. If the server was down or restarted, it still goes out, and each reminder is sent exactly once.

**Q19.** How long should an emailed login link work for, and should it work only once? Should asking for a new link cancel earlier unused ones, and should requests be limited (say about 5 an hour per address) so nobody can flood a member's inbox?

**A.** Seven days, and it can be used more than once. They open mail days late and click twice, and nothing here is worth stealing. At most 3 links per address per hour, counting addresses that aren't members too. I haven't thought about cancelling earlier links. Your call.

**Q20.** How long should someone stay logged in before needing a new link: a day, a month, or until they log out? Should organisers be logged out sooner, and should members be able to log out of all their devices at once, for example after losing a phone?

**A.** 90 days. I haven't thought about organisers being logged out sooner or logging out of every device at once. Your call.

**Q21.** If someone asks for a login link with an email address that isn't a member's, should the service give the same reply as usual and send nothing, so nobody can find out who is a member, or say the address isn't recognised?

**A.** The same reply either way, and nothing is sent. Otherwise anyone can find out who's in the club.

**Q22.** Who can make someone an organiser or take those rights away while keeping them as a member, and should that take effect immediately? Are two roles, member and organiser, enough, or do you expect others such as a trip leader who manages only their own trips?

**A.** I haven't thought about that. Your call.

**Q23.** Can an organiser remove another organiser or themselves, and should the service always refuse to remove the last remaining organiser so the club can't be locked out?

**A.** I haven't thought about that. Your call.

**Q24.** Should members be able to see and correct their own name, phone and email, or must an organiser do it? If an email address changes, who may change it and should the old address be told, since whoever controls the address can log in as that person?

**A.** I haven't thought about that. Your call.

**Q25.** Can organisers also sign up for trips, taking a place like any other member, and does the organiser who leads a trip count towards its places?

**A.** I haven't thought about that. Your call.

**Q26.** Can a cancelled trip ever be reinstated, and if so should the people who were signed up get their places back, or is cancelling final?

**A.** I haven't thought about that. Your call.

**Q27.** Should cancelled trips (marked as cancelled) and past trips still appear in the trip list, and should organisers see something different from members?

**A.** Cancelled trips stay in the list, marked `"cancelled": true`, because a trip that vanishes makes people phone. Past trips are left out unless asked for. I haven't thought about organisers seeing a different list. Your call.

**Q28.** Should members see their own status on each trip (going, or waiting and at what position), and be emailed when their waiting position changes or only when they get a place?

**A.** Yes. They see their own state: going, waiting with their own position, offered, or none. That's `me` with a `status`, plus `position` when waiting. They aren't shown how long the list is or who's on it. I haven't thought about emailing position changes. Your call.

**Q29.** Is the waiting list always strictly first come first served, with someone who drops out and signs up again going to the back, or might some people get priority, such as those who missed out last time? If someone signs up for a trip they are already on or waiting for, should they simply be told their current status or get an error?

**A.** First come, first served, no priority. Someone who drops out and signs up again goes to the back. A repeat sign-up just succeeds and tells them where they stand, because they click twice and an error makes them phone.

**Q30.** Can a member be signed up for two trips on the same day or at the same time, or should that be refused or warned about? Might you later limit how many trips someone can be signed up for, or stop people who repeatedly drop out late?

**A.** I haven't thought about that. Your call.

**Q31.** What extra details should a trip hold, such as meeting point, distance, difficulty, end time, or the leader and their contact number, and should these appear in the reminder?

**A.** I haven't thought about that. Your call.

**Q32.** Should organisers be emailed about anything, such as sign-ups, drop-outs (perhaps only late ones), a trip filling up or another organiser cancelling a trip, or will they just check the list?

**A.** I haven't thought about that. Your call.

**Q33.** Should organisers see contact details for all members or only for people on a particular trip, and should phone numbers be hidden some time after a trip? Must members agree to their number being shared with organisers, and may a member have no number on record?

**A.** I haven't thought about that. Your call.

**Q34.** Do you expect to store anything more sensitive about members, such as emergency contacts or medical notes, or only name, email and phone? Are any members under 18, and if so should their details be handled differently?

**A.** I haven't thought about that. Your call.

**Q35.** When a member is removed, should they be logged out at once (with unused login links cancelled), and should they be emailed to say they have been removed or should it happen silently?

**A.** They can't log in any more once removed. No email, it happens quietly.

**Q36.** When an organiser adds a new member, should that person get a welcome email so they know they can log in? If the email address is already registered, should the addition be refused with a message or update the existing member's details?

**A.** I haven't thought about a welcome email. Your call. A second member with the same address is refused, with addresses compared ignoring case and spaces, because every member has their own address.

**Q37.** Which time zone should dates and times in emails be shown in (is it UK time for all trips), what should the emails include (club name, contact, sign-off) or never include (such as other members' details), and who should be able to change the wording without a developer?

**A.** The club's own time zone, set once as `timezone` in `config.json`, `Europe/London` if absent, with times as 24-hour HH:MM. Mail is plain text from a named person, and replies go to the trip's contacts, never no-reply. The secretary changes the wording in the files under `templates/`, one per kind of mail. I haven't thought about the rest of the contents. Your call.

**Q38.** Do you want a record of who signed up, dropped out, or changed or cancelled a trip or removed a member, and when, for example to settle disputes? If so, who may see it?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, so when a member says "I never dropped out" someone can check. Organisers read it at `GET /log`.

**Q39.** Should organisers be able to create a trip with a start time in the past for record-keeping, and to edit or cancel a trip that has already started or finished, or should these be refused?

**A.** I haven't thought about that. Your call.

**Q40.** Looking ahead to launch and beyond: who will look after the service (and how comfortable are they with Python), how should they be told of faults, who handles backups and how much data loss is tolerable, which email service and web address will you use, and are there existing records to import? Might you later want guests taking extra places, payments or deposits, draft trips or a set sign-up opening date, repeating trips, text or WhatsApp messages or email preferences, or use by other clubs or sections?

**A.** I haven't thought about who looks after it, fault alerts or backups. A confirmed sign-up must never be lost. We'll move to a mail service later, so how mail is sent is swapped with the `MAIL_SENDER` setting. Guests already come in: one named guest per trip, taking a place, via `guest_name`. Money is the trip organiser's business, not the tool's, and the national association plans one login for all clubs. The rest I haven't thought about. Your call.

**Q41.** If a member wants to bring a guest and only one place is left, do they both wait until two places are free, or may the member take the one place without the guest? And if they are first on the waiting list needing two, should a single freed place be held for them or go to the next person who needs only one?

**A.** They wait together until two places are free. If they're first in line and only one place frees, it goes to the next person who needs just one, and the pair stays first. An empty seat is worse than a skipped turn.

**Q42.** In the last 24 hours, a place is free and the people waiting have been emailed. If a member who was not on the waiting list then tries to sign up, can they take the place straight away, or must they join the waiting list first and then accept like the others?

**A.** I haven't thought about that. Your call.

**Q43.** You said replies go to the trip's contacts. Who are they: the organiser who created the trip, or one or more people chosen for each trip (and can they be changed later)? Are they happy for members to see their name, email address and perhaps phone number, and who gets the replies if a contact leaves or none is set? Whose name should emails come from, including mail that is not about a trip, such as login links?

**A.** Each trip has a list of contacts chosen from the organisers. It starts as the organiser who made the trip and can be changed later; call it `contacts`, set with `PATCH /trips/{id}`. Replies go to all of them, and if none is left they go to the club contact, `club_contact` in the config. I haven't thought about what members see of the contacts or whose name non-trip mail comes from. Your call.

**Q44.** When an organiser signs up someone who phoned in and the trip is full, does that person join the back of the waiting list like anyone else, or may the organiser put them straight on the trip, ahead of the queue or over the limit? And may an organiser accept a place offered in the last 24 hours on behalf of a member who phones?

**A.** They join the back of the waiting list like anyone else, first come first served. I haven't thought about an organiser accepting a late offer on someone's behalf. Your call.

**Q45.** Is the limit one guest per member per trip (not one guest on the whole trip), and might it later change or differ between trips? Can a member who is already going or waiting add, change or drop their guest without losing their own place or position, and if they add one when the trip is full, is the guest refused or do they wait for a place?

**A.** One guest per member per trip, set club-wide as `guest_limit` in the config, because the committee will argue about it. I haven't thought about it differing between trips. Adding a guest later is another `POST /trips/{id}/signup` with `guest_name`. On a full trip that's refused with a plain message and their booking stays as it was, because a guest never waits alone. I haven't thought about changing or dropping a guest. Your call.

**Q46.** You want to be able to check when a member says 'I never dropped out'. Should the log therefore also record what members do themselves (sign up, drop out, accept a place), as well as what organisers do?

**A.** What organisers do for someone else or to a trip is recorded. I haven't thought about logging what members do themselves. Your call.

**Q47.** If an organiser adds places, or moves the trip's start, so that places are free within the last 24 hours, should those also go to the first to accept rather than automatically? And if a trip is moved to a later date while a freed place is still on offer, should the place go automatically to the first person waiting, or stay open to whoever accepts first?

**A.** Yes. Inside the last 24 hours it's the same rule: everyone waiting is emailed and the first to accept gets it. I haven't thought about a trip being moved later while a place is on offer. Your call.

**Q48.** How should a guest appear to the other members going on the trip: by first name and initial, only as 'guest of Mary O.', or not at all, with organisers seeing the guest's full name and who is bringing them? After a trip has finished, should members who went still be able to see who else was on it, or only organisers?

**A.** Organisers see the guest's name on the booking, as `guest_name` in their lists. I haven't thought about how guests show to other members, or what members see after a trip. Your call.

**Q49.** If someone removed from the club rejoins with the same email address, should an organiser switch their old record back on with its trip history, or should they start as a new member?

**A.** I haven't thought about that. Your call.

**Q50.** When someone accepts a place in the last 24 hours, should the others who were emailed get a message that it has gone, or only be told if they try to accept it, and do they stay on the waiting list in case another frees up? If people are still waiting when the trip starts, should they get an email saying they did not get a place, or hear nothing?

**A.** Yes, as soon as someone takes it, everyone else who was offered it gets a mail saying it has gone. I haven't thought about whether they stay on the list or get told at the start. Your call.

**Q51.** The reminder must say how to drop out: should it give a link to the website, tell members to reply to or phone the trip's contact, or both? And when an organiser signs a member up or takes them off, should the email to that member name the organiser or just say 'an organiser'?

**A.** I haven't thought about either. Your call.

**Q52.** If a removed member asks for their personal details to be erased, may an organiser blank their name, phone and email while the trip history still shows that someone took the place? And may saved copies of sent emails, which contain names, addresses and working login links, be deleted after a set time, say 30 days, or does the club want to keep them as proof of what was sent?

**A.** I haven't thought about either. Your call.

**Q53.** When the committee changes a setting such as the reminder days or the 24-hour window, should it apply to trips already set up, or only to trips created afterwards? Who will change the settings in `config.json`, and must changes take effect straight away, or is restarting the service acceptable?

**A.** The settings live in `DATA_DIR/config.json` and are read at start, so a restart is fine. I haven't thought about whether changes apply to trips already set up, or who edits the file. Your call.

**Q54.** If the secretary makes a mistake in a template, such as a misspelt placeholder or a deleted file, should the email still go out using the built-in standard wording, with the problem noted for organisers, or be held until the file is fixed? And if an email can't be delivered after several tries, is a list organisers can check enough, so they can phone the member?

**A.** I haven't thought about a broken template. Your call. For mail that fails, yes, a list is enough. The action still goes through, the failed mail is kept, and organisers check `GET /mail/failures`.

**Q55.** About the national association's single login for all clubs: do you know roughly when it is due, and would it replace your emailed links entirely or work alongside them? Do members have a national membership number, or anything other than their email address, that it could use to match them to your records?

**A.** I don't know when it's due. What matters is that the login can be swapped by a setting: `AUTH=header` trusts the `X-Member-Email` header and sends no links. I haven't thought about running both at once or a membership number. Your call.
