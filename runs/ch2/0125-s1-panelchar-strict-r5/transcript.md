# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically and be emailed, or be offered it and have to accept within a time limit (and if so, how long)?

**A.** Automatically. The first person waiting gets the place and is emailed, with no accepting and no time limit. It's fair and it's no work for the organiser.

**Q2.** Is there a cut-off before a trip after which members can no longer sign up, join the waiting list or drop out? If so, how long before, would it differ from trip to trip, and what should someone do if they need to pull out after it?

**A.** Sign-ups close when the trip starts, not before. I haven't thought about different cut-offs for different trips, so that's your call. Someone who tries to drop out after the start is told plainly that the trip has started, and the record still shows them as going. Money and arrangements are the trip organiser's business, not the tool's.

**Q3.** If a place frees up shortly before a trip (say the night before or that morning), should the next waiting person still be moved in automatically, or is there a cut-off after which organisers sort it out by hand?

**A.** In the last 24 hours nobody is moved in automatically. Everyone waiting is emailed, and the first to accept gets the place with `POST /trips/{id}/accept`. Someone moved up an hour before may never see the email, and the seat goes empty. The 24 hours is a setting, `late_window_hours`.

**Q4.** Is it strictly one place per member for themselves, or can members bring guests or non-members, or book for someone else, now or later?

**A.** A member may bring one named guest per trip, and the guest takes a place. Partners come along, but more than one guest crowds members out. The sign-up carries `guest_name`, and the limit is the `guest_limit` setting.

**Q5.** Is it purely first come, first served, or are there (or might there be) rules about who gets a place, such as priority for newcomers or people who missed out last time, or places held back for some members?

**A.** First come, first served. It's fair and plain to see. There are no priority rules.

**Q6.** Is there any limit on how many upcoming trips one member can hold places on or wait for, and should two trips at the same time be allowed, warned about or blocked?

**A.** I haven't thought about that. Your call.

**Q7.** If an organiser reduces the number of places below the number already going, should the change be refused, should the latest to get places move to the front of the waiting list and be told, or should everyone keep their place?

**A.** Everyone keeps their place. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q8.** Do organisers need to add or remove a particular member on a trip on their behalf, for example someone who phones in, can't use the website or has no email?

**A.** Yes. An organiser can sign a member up or drop them out on their behalf, and the member is emailed. Some members phone. The organiser's call carries `member_id`.

**Q9.** Is one organiser role enough, where any organiser can manage every trip and member and see all names and phone numbers, or should each trip have its own leader with access and notifications limited to their trips?

**A.** One role is enough. Any organiser can do anything on any trip. Each trip has a list of `contacts`, chosen from the organisers and set with `PATCH /trips/{id}`. It starts as the organiser who made the trip, and replies to that trip's mail go to all of them.

**Q10.** How long before a trip should the reminder go out, is one reminder enough, might it differ per trip, and should people on the waiting list get anything then?

**A.** One reminder, 2 days before at 09:00 club time, and it says how to drop out. Two days gives time to fill a freed place before the 24-hour rule starts. It's the same for every trip, set by `reminder_days` and `reminder_hour`. People on the waiting list get nothing then.

**Q11.** If someone gets a place after the reminder time has already passed (late sign-up or promotion), should they get the reminder straight away, or is the confirmation email enough?

**A.** Send them the reminder straight away, once.

**Q12.** Which changes to a trip (date or time, title, places, meeting point or other details) should send an email, and should waiting-list members get it as well as those going?

**A.** I haven't thought about that. Your call.

**Q13.** If a trip's date or time changes, do people going and waiting keep their places automatically or must they reconfirm, and should they get a fresh reminder for the new time?

**A.** I haven't thought about that. Your call.

**Q14.** When a trip is cancelled, should everyone going and waiting be emailed, and is cancelling permanent or does an organiser ever need to undo it?

**A.** Yes, everyone going and waiting is emailed. The trip stays in the list with `cancelled: true`, because a trip that vanishes makes people phone. I haven't thought about undoing a cancellation, so that's your call.

**Q15.** Should organisers be emailed when someone drops out: every time or only for late dropouts, and if so which organisers?

**A.** I haven't thought about that. Your call.

**Q16.** Should ordinary members be able to see who else is going on a trip (names only), just the numbers, or nothing?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going.

**Q17.** Should ordinary members ever see anyone's phone number, for instance the trip leader's for the day itself?

**A.** No. Phone numbers are for organisers only. The committee doesn't want them getting around.

**Q18.** What information do trips need besides title, start time and places, such as meeting point, distance, difficulty, end time, what to bring, leader contact or notes?

**A.** I haven't thought about that. Your call.

**Q19.** Do some members, such as couples or families, share one email address, and if so must each person be able to sign up separately?

**A.** Every member has their own address. A second member with the same address is refused, and addresses are compared ignoring case and spaces.

**Q20.** Are any members under 18 or otherwise vulnerable, so that their details or attendance need tighter restriction?

**A.** I haven't thought about that. Your call.

**Q21.** When a member is removed, should they be taken off all upcoming trips and waiting lists (moving the next people up), logged out, have pending login links cancelled, and be emailed about it?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on by the normal rules. They get no email.

**Q22.** When a member leaves or is removed, should their name, email and phone be erased entirely, including from past trip records and stored emails, or kept for some period?

**A.** No, nothing is erased. They're switched off and past trips still show them, because the club wants its trip history.

**Q23.** If someone requests a login link for an address that isn't a member, is it acceptable to show the same 'check your email' message and send nothing, or should strangers be told, or be able to join themselves?

**A.** Yes, show the same reply whether or not the address belongs to a member, and send nothing to a stranger. Otherwise anyone can find out who is in the club. Strangers can't join themselves; an organiser adds members.

**Q24.** How long should an emailed login link stay usable, should it work only once (bearing in mind double clicks and email scanners), and should requesting a new one cancel older links?

**A.** Seven days, and it works more than once. Members open mail days late and click twice, and nothing here is worth stealing. I haven't thought about a new link cancelling older ones, so that's your call.

**Q25.** How long should someone stay logged in before needing a new link (days, weeks or months), and do you need log out, including 'log out everywhere' for a lost phone?

**A.** 90 days. I haven't thought about logging out, so that's your call.

**Q26.** Can any organiser grant or remove organiser rights, including from the first one named in the server settings, and should removing the last organiser be refused?

**A.** I haven't thought about that. Your call.

**Q27.** How will your 200 existing members get into the system: added one at a time by organisers, bulk imported from a list, or self-registered?

**A.** Organisers add them with `POST /members`. Nobody registers themselves, because the club knows its members. I haven't thought about one at a time versus a bulk list, so that's your call.

**Q28.** Should new members get a welcome email explaining how to log in when they are added?

**A.** I haven't thought about that. Your call.

**Q29.** Do you need a record of who signed up, dropped out, added, removed or changed what and when, to settle disputes or trace a misused account?

**A.** I haven't thought about that. Your call.

**Q30.** What history of past trips do you need (who attended or dropped out late, for insurance, reports or priority rules), how long should it and the phone numbers be kept, and should numbers be hidden once a trip is over?

**A.** I haven't thought about that. Your call.

**Q31.** Should members be able to see or correct their own details, or may only organisers change them (bearing in mind that changing an email address hands over the account)?

**A.** I haven't thought about that. Your call.

**Q32.** Do organisers take up one of the places when they go on a trip, and do they sign up the same way as everyone else?

**A.** I haven't thought about that. Your call.

**Q33.** When an organiser increases the places on a trip, should waiting people be moved in automatically, in waiting-list order?

**A.** Yes. They move up by the normal rules, in waiting order, and are emailed.

**Q34.** Do you want a sign-up opening date for trips, so popular ones don't fill before most people have seen them?

**A.** I haven't thought about that. Your call.

**Q35.** Should all members get an email when a new trip is posted?

**A.** I haven't thought about that. Your call.

**Q36.** Should organisers be able to send a message to everyone on a trip, for example when the meeting point changes or the weather turns?

**A.** I haven't thought about that. Your call.

**Q37.** Are trips likely to start costing money, with payment or a deposit affecting who gets or keeps a place?

**A.** I haven't thought about that. Your call.

**Q38.** Do you expect other clubs or separate groups, with their own members and organisers, to use this within a year or so?

**A.** I haven't thought about that. Your call.

**Q39.** Do organisers need to record who actually turned up, and does a no-show have any consequence?

**A.** I haven't thought about that. Your call.

**Q40.** Which time zone should trip times in emails be shown in (UK time or another local zone)?

**A.** UK time. Every time is in the club's own zone, set once as `timezone` in the config, and `Europe/London` is the default. Everyone is in one place, so "9:00" must mean 9:00.

**Q41.** Once an email is written to the outbox folder, what actually sends it, and do you expect this service to notice and retry or tell someone if it never goes?

**A.** By default the service just writes each email to the outbox, and how mail is sent can be swapped with the `MAIL_SENDER` setting, which names a module with `send(message)`. The club will move to a mail service later. If a send fails, the sign-up or other action still goes through, the failed mail is kept, and organisers can list failures at `GET /mail/failures`. I haven't thought about retrying, so that's your call.

**Q42.** In the last 24 hours, if a place is free while people are waiting, can a member who isn't on the waiting list sign up and take it straight away, or is it kept for those waiting (and if so, until when)?

**A.** I haven't thought about whether someone not on the waiting list can step in and take it. Your call. The offer to those waiting stays open until the trip starts.

**Q43.** A member wants to bring a guest but only one place is left: should they both wait until two places are free, should the member go and the guest wait, or should the member choose?

**A.** They wait together until two places are free. The member and guest are one booking, and a guest never holds a place or waits on their own.

**Q44.** If a member and guest are first on the waiting list and only one place frees up, should it go to the next single person, be held until the pair can both go, or be offered to the member alone?

**A.** The single person behind them gets the place, and the pair stays first in line. An empty seat is worse than a skipped turn.

**Q45.** Can a member who already has a place add, remove or rename their guest without losing their own place, including when the trip is full (where would an added guest go)?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full, that's refused with a plain message and their booking stays as it was, because a guest never waits alone. I haven't thought about removing or renaming a guest. Your call.

**Q46.** When an organiser signs up someone who phoned and the trip is full, should that person join the back of the waiting list, or can the organiser put them straight on the trip, over the limit or ahead of others?

**A.** They join the back of the waiting list like anyone else. It's first come, first served, and that's fair and plain to see.

**Q47.** Do you run, or expect to run, kinds of trip that need different rules from an ordinary walk, such as weekends away or coach trips, and if so what differs?

**A.** I haven't thought about that. Your call.

**Q48.** May trip emails and trip pages show the contacts' names and personal email addresses (no phone numbers) to ordinary members, so they can reply or get in touch, or should replies go through a shared club address?

**A.** Replies to trip mail go straight to the trip's contacts, by name, with no no-reply address. Each mail's `reply_to` lists them. Members reply to emails, and a person must get them. I haven't thought about showing the contacts on the trip page, so that's your call.

**Q49.** Should other members with a place see guests' names in the going list (shortened like members' names, perhaps marked as someone's guest), see only an unnamed "guest", or see nothing beyond the count?

**A.** I haven't thought about that. Your call.

**Q50.** After a trip has started, should organisers still be able to add or remove people (for instance to record a walker who turned up or rang too late to cancel), or is the record frozen for everyone?

**A.** Once the trip has started, nobody joins and nobody drops out. Someone who tries to drop out is told plainly that the trip has started, and the record still shows them as going. I haven't thought about organisers recording who actually turned up. Your call.

**Q51.** If an organiser switches off the wrong member, or someone rejoins with the same email address, should an organiser be able to switch their old record back on, and should the places they lost be restored or must they sign up again?

**A.** I haven't thought about that. Your call.

**Q52.** If a member or former member formally asks for their personal data to be deleted (as UK data protection law lets them), does the tool need a way for an organiser to anonymise them, given that nothing is otherwise erased?

**A.** I haven't thought about that. Your call.

**Q53.** When something breaks, such as emails not going out on the night before a trip, who finds out and fixes it, and how technical are they?

**A.** I haven't thought about that. Your call.

**Q54.** Is anyone going to back up the data, and if the machine dies, how much could you afford to lose (a day's sign-ups, an hour's, none)?

**A.** A sign-up that has been confirmed must survive the server being killed, because a lost sign-up strands someone. I haven't thought about backups. Your call.

**Q55.** When one of the settings changes (late window, guest limit, reminder day or hour), is it enough for whoever runs the server to edit a config file and restart, or must organisers be able to change it themselves?

**A.** Editing the config file and restarting is enough. The values live in `DATA_DIR/config.json`, not in the code, and are read at start. The numbers will be argued about at the next committee meeting.
