# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person on the waiting list get it automatically, or be offered it and have to accept within some time limit (and if so, how long)?

**A.** They get it automatically, and they're emailed to say so. It's fair and it's no work for the organiser.

**Q2.** Is there a cut-off after which members can no longer drop out (e.g. 48 hours or the day before), and what happens to someone who needs to pull out after it (e.g. should the organiser be told)?

**A.** I haven't thought about that. Your call.

**Q3.** Is there a point before a trip starts after which freed places are no longer filled and nobody is moved up from the waiting list?

**A.** No, places are still filled right up to the start. But in the last 24 hours the place isn't handed out automatically. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before may never see the email, and the seat goes empty. The 24 is a setting, `late_window_hours`.

**Q4.** When do sign-ups close (at the trip's start time or some time before), and do any trips need an opening date or priority for sign-ups rather than being open as soon as they're created?

**A.** Sign-ups close at the trip's start time. Nobody can sign up for a trip that has started. On opening dates or priority, I haven't thought about that. Your call.

**Q5.** Can members bring guests, or is it strictly one place per member?

**A.** A member may bring one guest per trip. The guest is named and takes a place, so the sign-up carries `guest_name` and counts as two in `places_taken`. Partners come along, but more than one guest would crowd members out.

**Q6.** Can two or more members, such as couples, share one email address?

**A.** No. Every member has their own address, and a second member with the same address is refused. Compare addresses ignoring case and spaces, so "Ann@x.com" and "ann@x.com" are the same.

**Q7.** Can organisers add or remove a member on a trip on their behalf, for example someone who phones instead of using the website?

**A.** Yes. An organiser can sign a member up or drop them out by putting `member_id` in the body, and the member is emailed. Some members phone. A member can't do it for someone else.

**Q8.** Is there anything that has gone wrong with how you run sign-ups today that this service must avoid?

**A.** Nothing comes to mind. Ask me about anything specific.

**Q9.** Besides title, start time and number of places, does a trip need anything else to show and include in emails, such as meeting point, description, cost or an organiser's contact number?

**A.** I haven't thought about that. Your call.

**Q10.** Should there be any limit on how many upcoming trips or waiting lists a member can be on, or on signing up for trips that overlap or fall on the same day?

**A.** I haven't thought about that. Your call.

**Q11.** Do organisers sign up like any other member, and do they take up one of the limited places?

**A.** I haven't thought about that. Your call.

**Q12.** If an organiser reduces the number of places below the number already going, should the change be refused, the latest sign-ups moved to the front of the waiting list, or the trip left over-full?

**A.** Leave it over-full. Nobody is removed. It takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q13.** If an organiser increases the number of places, should waiting members be moved up and emailed automatically?

**A.** Yes. They move up by the normal rules and get an email.

**Q14.** If someone drops out and later signs up again, do they go to the back of the queue as a new sign-up?

**A.** Yes, they go to the back.

**Q15.** Which trip changes should email people (date or time, title, number of places, cancellation), and should those on the waiting list get them as well as those going?

**A.** A cancellation emails everyone, both those going and those waiting. The trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone. I haven't thought about the other changes. Your call.

**Q16.** How long before a trip should the reminder be sent (e.g. 24 or 48 hours)?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the last 24 hours start. Both are settings, `reminder_days` and `reminder_hour`.

**Q17.** Should people on the waiting list get a reminder too, or only those with a place?

**A.** Only people with a place.

**Q18.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only for changes caused by others?

**A.** I haven't thought about that. Your call.

**Q19.** Should organisers be emailed about anything, such as dropouts (especially late ones), someone moving up from the waiting list, or a trip becoming full?

**A.** I haven't thought about that. Your call.

**Q20.** Should ordinary members be able to see who else is going on a trip, or only the number of places taken?

**A.** A member who has a place sees the others going as first name and initial, as a `going` list of names like "Mary O.". A member without a place sees only how many are going.

**Q21.** Who besides organisers should be able to see phone numbers, and should they be left out of emails entirely?

**A.** Nobody but organisers sees phone numbers. They mustn't get around. As for emails, I haven't thought about that. Your call.

**Q22.** Should members be able to see which trips they're signed up or waiting for, including their waiting list position?

**A.** Yes. When they look at a trip they see their own state in `me`: going, waiting with their own `position`, offered, or none. They aren't shown how long the waiting list is or who's on it.

**Q23.** Should organisers be able to edit members and give or remove the organiser role, and should the system stop the last organiser (or the first one, or themselves) being removed?

**A.** I haven't thought about that. Your call.

**Q24.** When a member is removed from the club, should they be taken off all upcoming trips (with waiting people moved up), and should they be emailed about it?

**A.** Yes. Switch them off rather than delete them. Their places on future trips are freed and passed on as usual, and past trips still show them. The removed member gets no email.

**Q25.** What time zone should times in emails be shown in (e.g. UK time with summer time), given the system stores UTC?

**A.** The club's own time zone, set once in the config as `timezone`, with `Europe/London` if it isn't set. Show it as 24-hour HH:MM. Everyone is in one place, so "9:00" must mean 9:00.

**Q26.** Do you have an existing list of your 200 members that needs importing, or will organisers add them one at a time?

**A.** I haven't thought about that. Your call.

**Q27.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q28.** How long should a member stay logged in before needing a new link (e.g. 30 days)?

**A.** Ninety days.

**Q29.** If someone signs up or is moved up after the reminder time has passed, should they get a reminder straight away or not at all?

**A.** Straight away, once.

**Q30.** If a trip's date changes after reminders have gone out, should a new reminder be sent for the new date?

**A.** I haven't thought about that. Your call.

**Q31.** Should the trip list show past and cancelled trips to members, or only upcoming ones?

**A.** Leave past trips out unless they're asked for, and list the rest soonest first. Cancelled trips stay in the list, marked cancelled.

**Q32.** Do you need a record of who dropped out and when, or of who actually turned up, and should late dropouts or no-shows be penalised?

**A.** I haven't thought about that. Your call.

**Q33.** Can a removed member be added again with the same email, and if so should their old account and history be restored or should they start fresh?

**A.** I haven't thought about that. Your call.

**Q34.** If a member with a guest (needing two places) is first on the waiting list and only one place frees up, should the place go to the next person who fits, be held empty until two are free, or something else?

**A.** The place goes to the next person who fits, so a single behind them gets it, and the pair stays first in line for when two are free. An empty seat is worse than a skipped turn.

**Q35.** Can a member and their guest ever be split (for example, the member takes a single free place and the guest waits or misses out), whether at signup, on automatic promotion from the waiting list, or when accepting in the last 24 hours?

**A.** A guest never holds a place or waits on their own. The guest goes with the member and leaves when the member leaves.

**Q36.** In the last 24 hours, if a place is free while people are still waiting, can someone not on the waiting list sign up and take it straight away, or is it reserved for those waiting (who must be joined first) until the trip starts?

**A.** I haven't thought about that. Your call.

**Q37.** Can a member who is already going or waiting add, remove or rename a guest without losing their place or position, what should happen if they add a guest when the trip is full, and how should that call look (e.g. signing up again with or without `guest_name`)?

**A.** Adding a guest is just a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full, it's refused with a plain message and their booking stays as it was, because a guest never waits alone. On removing or renaming a guest, I haven't thought about that. Your call.

**Q38.** When the 24-hour late window begins with a place already free and people still waiting (e.g. it couldn't fit a member plus guest), or a new place is added inside the window, should everyone waiting be offered it by email in the same way?

**A.** Yes. Once the trip is inside the last 24 hours, the same rule applies: everyone waiting is emailed and the first to accept gets it. That goes for a place that was already free and for one an organiser adds.

**Q39.** In the `going` lists seen by organisers and by members, how should a guest appear (e.g. as their own entry with their name, or as a `guest_name` field on the member's entry)?

**A.** For organisers, the guest is a `guest_name` field on the member's entry in the `going` and `waiting` lists. How a guest shows in a member's view, I haven't thought about. Your call.

**Q40.** Where should settings such as `timezone`, `late_window_hours`, `reminder_days` and `reminder_hour` live (e.g. environment variables, a JSON file in `DATA_DIR`, or something else), including the exact file or variable names if you have a preference?

**A.** In a file, `DATA_DIR/config.json`, not in code, read when the server starts. The keys are `timezone`, `late_window_hours`, `reminder_days` and `reminder_hour`, alongside things like `club_name` and `guest_limit`, and all are optional. The numbers will be argued about at the next committee meeting.
