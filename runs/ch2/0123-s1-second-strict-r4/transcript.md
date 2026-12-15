# Questions put to the client, and the client's answers

**Q1.** How should your existing 200 members get into the system (added one at a time or imported from a list, with or without a welcome email, and are there upcoming trips to load too), and can anyone not added by an organiser join or request to join?

**A.** Nobody registers themselves. Only people an organiser has added as members can log in or sign up, because the club knows its members and open sign-up invites strangers on to trips. Adding a member is `POST /members`, for organisers only. As for importing the list, a welcome email or loading upcoming trips, I haven't thought about that. Your call.

**Q2.** When a place frees up on a full trip, should the first person waiting get it automatically, or be offered it and have to accept within a time limit (and if so, how long)?

**A.** Automatically. The freed place goes to the first person waiting and they're emailed. It's fair and it's no work for the organiser.

**Q3.** Do any members share an email address, such as couples or families, and if so how should each of them log in, sign up and receive emails?

**A.** Every member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same address.

**Q4.** Is it always first come, first served, or should some people get priority, such as members who missed out on a previous trip or who often drop out late?

**A.** Always first come, first served, with no priority for anyone. It has to be fair and plain to see.

**Q5.** If someone drops out and later signs up again for a full trip, do they go to the back of the waiting list like anyone new, or can they reclaim their earlier place?

**A.** They go to the back, like anyone new.

**Q6.** Is there a cut-off for dropping out (e.g. 48 hours before the start), and if so, what happens to someone who needs to pull out after it?

**A.** I haven't thought about that. Your call.

**Q7.** Is there a time before the trip after which the waiting list should stop moving people into places, and should someone moved up close to the start be told anything different, such as to confirm with the organiser?

**A.** Yes. In the last 24 hours before a trip, nobody is moved up automatically. Everyone waiting is emailed, and the first to accept gets the place with `POST /trips/{id}/accept`. Someone moved up an hour before may never see it, and then the seat goes empty. So nobody is moved up close to the start in the first place.

**Q8.** If an organiser increases the number of places on a trip with a waiting list, should waiting people be moved in straight away, in queue order, and emailed?

**A.** Yes. They move up by the normal rules, in order, and each one is emailed.

**Q9.** If an organiser reduces the number of places below the number already going, should the change be refused, should the latest sign-ups be moved to the top of the waiting list, or should everyone keep their place?

**A.** Everyone keeps their place. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q10.** Do organisers and trip leaders sign up for trips like other members, do they take up places, and should a leader have a guaranteed spot?

**A.** I haven't thought about that. Your call.

**Q11.** Do members bring guests, and if so, how should guests count against the places?

**A.** Yes, one guest per trip, named, and the guest takes a place. Partners come along, but more than one guest crowds members out. The sign-up carries `guest_name`, and that booking counts 2 in `places_taken`.

**Q12.** Can any organiser see, edit and cancel any trip, or should some of that be limited to the organiser who created or leads it?

**A.** Any organiser can do anything on any trip. There are only six of them and they cover for each other.

**Q13.** Can organisers make other members organisers or remove that role (or remove another organiser from the club), and should the first or last organiser be protected so there is always at least one?

**A.** I haven't thought about that. Your call.

**Q14.** If a trip's date or time changes, do those going and waiting keep their places automatically or have to confirm again, and should anyone who can't make the new date be exempt from any drop-out cut-off?

**A.** I haven't thought about that. Your call.

**Q15.** Should members get a confirmation email for things they do themselves (signing up, joining the waiting list, dropping out), or only for changes made by others or by the system, such as being moved up from the waiting list?

**A.** I haven't thought about that. Your call.

**Q16.** Which trip changes should email people (title, date/time, number of places), and should the waiting list be told as well as those going?

**A.** I haven't thought about that. Your call.

**Q17.** When an organiser cancels a trip, should both those going and those waiting be emailed, and can a cancelled trip ever be reinstated?

**A.** Yes, everyone signed up or waiting is emailed. The trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone. Reinstating a cancelled trip I haven't thought about. Your call.

**Q18.** How long before a trip should the reminder go out, and should there be more than one?

**A.** One reminder, two days before at 09:00 club time, and only to people with a place. Two days leaves time to fill a freed place before the last 24 hours. Put the days and hour in the config as `reminder_days` and `reminder_hour`.

**Q19.** If a trip is moved after its reminder has already gone out, should a new reminder be sent for the new time?

**A.** I haven't thought about that. Your call.

**Q20.** If someone joins a trip after the reminder time has passed, should they get the reminder straight away or not at all?

**A.** Straight away, once.

**Q21.** What should the reminder contain beyond the title and time, such as who to contact if you can't make it, and does a contact's phone number go in it?

**A.** It says how to drop out. Anything beyond that, phone numbers included, I haven't thought about. Your call.

**Q22.** Do trips need other details besides title, start time and places, such as meeting point, description, difficulty or cost?

**A.** I haven't thought about that. Your call.

**Q23.** Do any trips run over several days, so that an end date is needed as well as a start?

**A.** I haven't thought about that. Your call.

**Q24.** Do any trips need a sign-up opening or closing date, or can members sign up any time until the trip starts?

**A.** Nobody can sign up once the trip has started. Opening or closing dates before that I haven't thought about. Your call.

**Q25.** Should all members be emailed when a new trip is opened for sign-up, or do they just find it in the list?

**A.** I haven't thought about that. Your call.

**Q26.** Should members be able to see their trips and their waiting-list position at any time, and should they be emailed when that position changes?

**A.** Yes. A member sees their own state on a trip as going, waiting with their own position, offered, or none, under `me` with `status` and `position`. They aren't shown how long the list is or who's on it. Emailing them when their position changes I haven't thought about. Your call.

**Q27.** Should ordinary members be able to see who else is going on a trip (names only, say), or only organisers?

**A.** A member who has a place sees the others going as first name and initial, like `{"name": "Mary O."}` in the `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers must not get around.

**Q28.** Once a trip has started, should sign-ups, drop-outs and organiser edits all be blocked, or do organisers need to correct records afterwards?

**A.** Sign-ups are refused once it has started, and nobody joins part-way. Dropping out is refused too, with a plain message that the trip has started, and the record still shows them as going. Money and reservations are the organiser's business, not the tool's. Organisers correcting records afterwards I haven't thought about. Your call.

**Q29.** Can organisers add someone to a trip or remove them from it on their behalf, including going over the limit?

**A.** Yes. An organiser can sign a member up or drop them out on their behalf by sending `member_id`, and the member is emailed, because some members phone. Going over the limit I haven't thought about. Your call.

**Q30.** Do you need emergency contact, medical or other information (such as a note about needing a lift) for people on a trip, and who should be able to see it?

**A.** I haven't thought about that. Your call.

**Q31.** Who can view and correct a member's name, phone number and email (organisers only, or members too), and do organisers need a searchable list of all members?

**A.** Phone numbers and full names are for organisers only. The rest I haven't thought about. Your call.

**Q32.** When a member leaves or is removed, should their personal details and trip history be erased or kept, and if they are re-added should the old history be restored?

**A.** Neither. They're switched off, not deleted, so they can't log in, and past trips still show them. The club wants its trip history. Restoring it if they're re-added I haven't thought about. Your call.

**Q33.** When a member is removed from the club, should their upcoming places be freed for the waiting list and should they be emailed about it?

**A.** Their places on future trips are freed and passed on to people waiting by the normal rules. The removed member gets no mail.

**Q34.** How long should records of members, past trips and who attended them be kept before being deleted?

**A.** I haven't thought about that. Your call.

**Q35.** Should organisers be able to send their own message through the service to everyone on a trip, for example about a change of meeting point or bad weather?

**A.** I haven't thought about that. Your call.

**Q36.** Should organisers be emailed when someone drops out or a trip fills up, and if so which organisers and for which events?

**A.** I haven't thought about that. Your call.

**Q37.** Does each trip have a named leader who should be shown to members or receive the list of attendees before the trip?

**A.** Each trip has a list of `contacts` chosen from the organisers, set with `PATCH /trips/{id}`. It starts as the organiser who made the trip, and replies to trip mail go to all of them. Showing them to members or sending them the attendee list I haven't thought about. Your call.

**Q38.** Do organisers need to record who actually turned up, or see a history of who signed up and dropped out and when, for example to spot late drop-outs or no-shows?

**A.** I haven't thought about that. Your call.

**Q39.** Can members opt out of any emails, such as reminders, or are all those concerning their trips compulsory?

**A.** I haven't thought about that. Your call.

**Q40.** Times will be stored in UTC, so which time zone should emails show them in?

**A.** The club's own time zone, set once as `timezone` in the config, `Europe/London` if absent, and written as 24-hour `HH:MM`. Everyone's in one place, and 9:00 has to mean 9:00.

**Q41.** When a member with a guest (2 places) is first on the waiting list, or signs up, and only 1 place is free, should they wait with the place held empty until 2 are free, wait while it goes to the next person who fits, or be able to take it without the guest (leaving the guest behind or waiting)?

**A.** They stay first in line, and the place goes to the next person who needs only one, because an empty seat is worse than a skipped turn. If only member-plus-guest bookings are waiting, the place is offered to them one at a time in order. Each gets `claim_hours` (24 unless changed) to take it without their guest, and nobody else can have it meanwhile. Inside the last 24 hours it's first to accept instead.

**Q42.** Can a member who is already going or waiting add, remove or rename their guest later without losing their place or queue position (and how should the request do it, e.g. signing up again with a new or empty `guest_name`)? If adding a guest needs a place when the trip is full, what should happen to their own booking?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full, that's refused with a plain message and their own booking stays as it was, because a guest never waits alone. Removing or renaming a guest I haven't thought about. Your call.

**Q43.** In the last 24 hours, while a free place is on offer to the waiting list, can a member who isn't on the list sign up and take it, or is it reserved for those waiting (who must accept the offer) until the trip starts?

**A.** I haven't thought about that. Your call.

**Q44.** Should everyone waiting also be offered a place that is already free when the last 24 hours begin (e.g. one too small for a booking with a guest) or that an organiser adds then, and should people who join the waiting list after an offer went out be offered it too? Does each offer stay open until someone takes it or the trip starts?

**A.** A place that's still free when the last 24 hours start becomes first to accept, and places an organiser adds follow the normal rules, so that's the same then. The offer stays open until the trip starts. If a place is still empty `empty_place_alert_hours` before the start (6 unless changed), the organisers are emailed. Whether people who join the list after the offer went out get it too, I haven't thought about. Your call.

**Q45.** When an organiser signs up or moves a member on their behalf, must they follow the same rules as members (join the back of the waiting list when full, refused after the start), or can they go over the limit or jump the queue? Can they add a guest this way too?

**A.** They can add a guest this way by sending `guest_name` along with `member_id`. Whether they follow the same rules or can go over the limit or jump the queue, I haven't thought about. Your call.

**Q46.** How long should an emailed login link work, can it be used more than once, and how long should a member stay logged in before needing a new one?

**A.** Seven days, and it can be used more than once. Staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing.

**Q47.** How should a guest appear in the `going` and `waiting` lists: who sees the guest's name (organisers, members with a place), and in what form (e.g. a `guest_name` on the member's entry, shown in full or as first name and initial)?

**A.** In an organiser's `going` and `waiting` lists, the member's entry carries `guest_name`. What members with a place see of guests I haven't thought about. Your call.

**Q48.** In the last 24 hours, if someone on the waiting list doesn't want an offered place, do they simply ignore it and stay on the list, and should the others be told once it has been taken?

**A.** Yes, the others are told. As soon as the place is taken, everyone else who was sent the offer gets an email saying it's gone. Whether ignoring it just leaves them on the list I haven't thought about. Your call.

**Q49.** If a trip with open offers is moved to more than 24 hours away, should the offers be withdrawn and the free places filled automatically in queue order again?

**A.** I haven't thought about that. Your call.

**Q50.** How should a trip's `contacts` be sent and returned (a list of organiser member ids, or of email addresses), and should replies go to them through a `reply_to` field in each outbox email file?

**A.** `contacts` is a list of organiser member ids, set with `PATCH /trips/{id}`, starting as the organiser who made the trip. Each mail file has `reply_to` as a list of their addresses, so replies go to all of them. If none are left, replies go to the `club_contact` from the config.

**Q51.** Where should the config (`timezone`, `reminder_days`, `reminder_hour`) live, for example a `config.json` in `DATA_DIR`, in the repository root or next to `server.py`, or do you have no preference?

**A.** In `DATA_DIR/config.json`, read at start, with every key optional. The numbers will be argued about at the next committee meeting, so they mustn't be in the code.
