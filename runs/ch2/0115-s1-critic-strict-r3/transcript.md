# Questions put to the client, and the client's answers

**Q1.** When a trip is full and someone with a place drops out, should the first person waiting get the place automatically (with an email), or be offered it and have to accept within a time limit?

**A.** Automatically. The first person waiting gets the place and an email. It's fair, and it's no work for the organiser.

**Q2.** Is there a cut-off before a trip after which members can no longer drop out or sign up, or after which the waiting list no longer moves up automatically? If so, how long before the start?

**A.** Nobody can sign up once a trip has started. And in the last 24 hours the waiting list stops moving up by itself: everyone waiting is emailed and the first to accept gets the place. Someone moved up an hour before may never see the email, and the seat goes empty. The hours are `late_window_hours` in config.json.

**Q3.** Can a member bring a guest or book a place for someone else, such as a partner, child or non-member, and if so how should that count against the places and the waiting list?

**A.** A member can bring one guest per trip, named, and the guest takes a place. Send it as `guest_name` on the sign-up, and a booking with a guest counts two in `places_taken`. Partners come along, but more than one guest would crowd members out.

**Q4.** Do any members share an email address (couples or households, for instance), and if so how should each of them log in, be identified and sign up?

**A.** Every member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same address.

**Q5.** Is it strictly first come, first served, or does anyone get priority for places (for example people who missed out last time, new members or the trip leader)?

**A.** Strictly first come, first served. It has to be fair and plain to see.

**Q6.** Should organisers be able to override the normal rules, for example by moving someone up the waiting list or letting in an extra person on a full trip?

**A.** I haven't thought about that. Your call.

**Q7.** Should sign-ups for a trip open as soon as it is created, or should organisers be able to set a later opening date and time so everyone gets a fair chance?

**A.** I haven't thought about that. Your call.

**Q8.** Do any trips involve a fee or deposit, and if so should payment affect who gets or keeps a place, or should the service record who has paid?

**A.** I haven't thought about that. Your call.

**Q9.** Does each trip need a named leader, do they take up one of the limited places, and should members be able to see their contact details?

**A.** Each trip has a list of contacts chosen from the organisers. It starts as whoever made the trip and can be changed, as `contacts` set with `PATCH /trips/{id}`, and replies go to them. I haven't thought about whether they take a place. Phone numbers are for organisers only, so they don't get around.

**Q10.** Can every organiser edit, cancel and see names and phone numbers for every trip, or only for trips they created or lead?

**A.** Any organiser can do anything on any trip. There are only six of them and they cover for each other.

**Q11.** Are there members who have no email address or won't use the website, and if so how should they be signed up and told about changes?

**A.** An organiser signs them up on their behalf, after a phone call, by putting `member_id` in the body. How they're told about changes I haven't thought about. Your call.

**Q12.** Should organisers be able to sign a member up or remove them from a trip on their behalf, for example after a phone call?

**A.** Yes. Some members phone. The organiser passes `member_id` in the sign-up or drop-out, and the member is emailed.

**Q13.** If an organiser reduces places below the number already going, should the change be refused, should the last to sign up be moved to the front of the waiting list, or should everyone keep their place?

**A.** Everyone keeps their place. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q14.** If an organiser increases the number of places, should waiting members be moved up automatically in order?

**A.** Yes. They move up by the normal rules, with an email.

**Q15.** When a trip is cancelled, should both going and waiting members be emailed, and should the trip still appear in the list marked as cancelled or be hidden?

**A.** Both going and waiting get an email, and the trip stays in the list marked `cancelled: true`. A trip that vanishes makes people phone.

**Q16.** Which trip changes should email members (title, start time, number of places), and should waiting members be told as well as those going?

**A.** I haven't thought about that. Your call.

**Q17.** How long before a trip should the reminder be sent, and should it go only to those with a place or also to people on the waiting list?

**A.** One reminder, two days before at 09:00 club time, only to people with a place. Two days gives time to fill a freed place before the 24-hour rule starts. They're `reminder_days` and `reminder_hour` in the config.

**Q18.** If someone gets a place, or a trip is created or moved, after the reminder time has already passed, should the reminder be sent straight away or skipped?

**A.** If someone gets a place after the reminder time, send it to them straight away, once. A trip created or moved late I haven't thought about. Your call.

**Q19.** Are any trips longer than one day, so that we need an end date or time as well as the start?

**A.** I haven't thought about that. Your call.

**Q20.** Do trips need other details, such as a meeting point or description, to be stored and included in the reminder?

**A.** I haven't thought about that. Your call.

**Q21.** Should ordinary members see who else is going on a trip (names only, say), or only the number of places taken and their own status?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers must not get around.

**Q22.** When a member is removed, should they be dropped from all upcoming trips (moving waiting people up), be logged out immediately, and be sent any email about it?

**A.** Switch them off, don't delete them. They can't log in, their places on future trips are freed and passed on by the normal rules, and past trips still show them. They get no email about it.

**Q23.** Do you already have a list of the 200 members that needs importing, or will organisers add them one at a time?

**A.** I haven't thought about that. Your call.

**Q24.** Should members be able to update their own name, phone number or email address, or must they ask an organiser?

**A.** I haven't thought about that. Your call.

**Q25.** Should a lapsed membership (an unpaid annual subscription, for instance) stop someone signing up without removing them altogether?

**A.** I haven't thought about that. Your call.

**Q26.** Do organisers need anything beyond name and phone number for people on a trip, such as an emergency contact or medical notes, and if so who should see it?

**A.** I haven't thought about that. Your call.

**Q27.** Should members be emailed when a new trip is opened for sign-up, and if so should that go to everyone?

**A.** I haven't thought about that. Your call.

**Q28.** Should organisers be able to send their own message to everyone going on or waiting for a trip, for example about kit, weather or a new meeting place?

**A.** I haven't thought about that. Your call.

**Q29.** Should members get a confirmation email for actions they take themselves (signing up, joining the waiting list, dropping out), or only for changes caused by others?

**A.** I haven't thought about that. Your call.

**Q30.** Should people still on the waiting list be told when booking closes or the trip starts that they haven't got a place?

**A.** I haven't thought about that. Your call.

**Q31.** When an organiser cancels or changes a trip, should they be able to include a reason or note in the email to members?

**A.** I haven't thought about that. Your call.

**Q32.** Do you need to record who actually turned up, and should late drop-outs or no-shows have any consequence?

**A.** I haven't thought about that. Your call.

**Q33.** Can a cancelled trip be reinstated with its previous sign-ups and waiting list, or would an organiser create a new one?

**A.** I haven't thought about that. Your call.

**Q34.** Should the service prevent the last remaining organiser from being removed or losing the organiser role, so the club can't be locked out?

**A.** I haven't thought about that. Your call.

**Q35.** Should organisers be able to see a history of who signed up, dropped out or was moved up and when, for example to settle disputes about places?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q36.** Before each trip, should the leader or organisers be emailed the list of who's coming with their phone numbers?

**A.** I haven't thought about that. Your call.

**Q37.** Should reminders include anything beyond the trip name and time, such as the names of others going, an organiser's contact details or how to drop out?

**A.** It has to say how to drop out. That way a freed place can still be filled.

**Q38.** How long should records of past trips and attendance, including phone numbers and other personal details, be kept before being deleted?

**A.** I haven't thought about that. Your call.

**Q39.** Should members be able to opt out of any emails, such as reminders or new-trip announcements, or must everyone receive them all?

**A.** I haven't thought about that. Your call.

**Q40.** Should times in emails be shown in a particular local time zone, and if so which?

**A.** The club's own time zone, set once as `timezone` in config.json, Europe/London if not set. Write times as 24-hour HH:MM. Everyone is in one place, so "9:00" must mean 9:00.

**Q41.** In the last 24 hours, how does a waiting member accept a free place (calling sign-up again, a link in the email, or a separate accept call, and if so at what path)? While others are still waiting, is the place reserved for them, or can someone not on the list sign up and take it?

**A.** With a separate accept call: `POST /trips/{id}/accept` with an empty `{}` body, and it answers 200 with `{"status": "going"}`. The first person on the waiting list to accept gets the place. Whether someone not on the list can sign up and take it in the meantime, I haven't thought about that. Your call.

**Q42.** When one place comes free and the first person waiting has a guest (so needs two), should it pass to the next person it fits, should everyone wait until two are free, or can the member take it without the guest?

**A.** It goes to the next person it fits, so a single behind them gets it. The pair stays first in line for when two are free. An empty seat is worse than a skipped turn.

**Q43.** If a member signs up with a guest and only one place is left, should both go on the waiting list, or should the member take the place and the guest wait?

**A.** Both go on the waiting list together. A member and their guest are one booking, and the guest never holds a place on their own.

**Q44.** Can a member who is going or waiting add, change, rename or remove their guest without losing their own place or queue position? If they add a guest when the trip is full, what happens to the guest and to the member? How should these changes be sent?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full, it's refused with a plain message and their booking stays exactly as it was, because a guest never waits on their own. Changing, renaming or removing a guest I haven't thought about. Your call.

**Q45.** When a member drops out and later signs up again, even after dropping out by mistake, do they go to the back of the queue like anyone new?

**A.** Yes, they go to the back, even if they dropped out by mistake.

**Q46.** Once a trip has started, can members still drop out, and can organisers still add or remove people or change the trip (for example to correct who came), or is the record frozen?

**A.** No, a member can't drop out once it's started. They're refused with a plain message saying the trip has started, and the record still shows them as going. Nobody joins part-way either. Whether organisers can correct things afterwards I haven't thought about. Your call.

**Q47.** Should `GET /log` record members' own sign-ups and drop-outs and automatic moves off the waiting list, as well as organiser actions, so an "I never dropped out" dispute can be checked? Do your screens or tests expect particular field names or action words?

**A.** What I need recorded is anything an organiser does for someone else, or to a trip, with who and when. Whether members' own actions and automatic moves go in too, I haven't thought about. Your call. Each entry has `at`, `by`, `action`, `member` and `trip_id`, with `by` and `member` as email addresses, under `{"log": [...]}`. I've no particular action words in mind.

**Q48.** If a trip's start time changes after the reminder has gone out, should people with a place get a new reminder for the new time?

**A.** I haven't thought about that. Your call.

**Q49.** How long should an emailed login link stay valid, should it work only once, and how long should a member then stay logged in?

**A.** Seven days, and it can be used more than once. Then they stay logged in for 90 days. Members open mail days late and click twice, and nothing here is worth stealing.

**Q50.** Is `contacts` a list of organiser member ids, and can ordinary members see the contacts' names and email addresses? For replies to reach them, should each trip email carry a `reply_to` list, include the addresses in the text, or both? Which emails does this apply to, and should each use whoever is listed when it is sent?

**A.** Yes, `contacts` is a list of organiser member ids. Every trip email carries a `reply_to` list with the contacts as they are when it's sent, and if none are left it falls back to `club_contact` from the config. Whether members see the contacts' names and addresses, or whether they go in the text as well, I haven't thought about. Your call.

**Q51.** When a member with a place views a trip, should guests appear among the others going, and if so how (for example "Mary O.'s guest" or by name)? What should the field listing other people be called?

**A.** The list is called `going`, made of entries like `{"name": "Mary O."}`. How guests show in it I haven't thought about. Your call.

**Q52.** If a member is switched off by mistake or comes back later, should organisers be able to switch them on again, and how (for example by adding the same email again)?

**A.** I haven't thought about that. Your call.

**Q53.** Should the reminder's "how to drop out" be a link to a particular web address on the future screens (if so, what), or just wording such as contacting the trip contacts?

**A.** I haven't thought about that. Your call. It just has to tell them how to drop out, so the place can still be filled.

**Q54.** Is there anything else the club does by hand today, or has had arguments about, that you would expect this service to handle?

**A.** Nothing comes to mind. Ask me about anything specific.

**Q55.** Where should `config.json` live (the repository root or `DATA_DIR`), must changes apply without a restart, and what defaults should apply if `late_window_hours`, `reminder_days` or `reminder_hour` are missing?

**A.** It goes in `DATA_DIR/config.json` and is read when the server starts, so changes take effect after a restart. If keys are missing, `late_window_hours` is 24, `reminder_days` is 2 and `reminder_hour` is 9.
