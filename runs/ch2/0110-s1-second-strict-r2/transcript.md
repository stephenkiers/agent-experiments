# Questions put to the client, and the client's answers

**Q1.** Is a place strictly first come, first served (with anyone who drops out and signs up again going to the back of the queue), or should anyone get priority or keep an old spot, such as trip leaders, newer members or people who missed out last time?

**A.** Strictly first come, first served. Nobody gets priority. Someone who leaves the waiting list and signs up again goes to the back.

**Q2.** When a place frees up on a full trip, should the first person waiting get it automatically (and be emailed), or be offered it and have to accept within a time limit?

**A.** The first person waiting gets the place automatically and is emailed. That's fair and gives the organiser no work.

**Q3.** Should automatic moves or offers from the waiting list stop at some point before the trip, so nobody gets a place too late to make it? If so, how long before, and what happens to a place freed after that?

**A.** Yes. In the last 24 hours before a trip a freed place isn't handed out automatically. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before may never see the email, and then the seat goes empty. Put the hours in the config as `late_window_hours`.

**Q4.** Is there a cutoff for dropping out (e.g. 48 hours before the start)? If so, what happens to someone who tries after it, and can an organiser still remove them?

**A.** I haven't thought about a cutoff. Your call. An organiser can always drop a member out on their behalf by sending `member_id`, and the member is emailed.

**Q5.** Can members bring or book for someone else (a guest, partner or child)? If so, does each person take a place, and how are they queued on the waiting list?

**A.** Yes, one guest per trip, named, and the guest takes a place. Partners come along, and more than one would crowd members out. Call the field `guest_name`; a booking with a guest counts 2 in `places_taken`.

**Q6.** Do any members share an email address (couples or families, for example), and if so how should each of them log in and sign up separately?

**A.** Every member has their own address. A second member with the same address is refused. Addresses are compared ignoring case and spaces.

**Q7.** Do sign-ups open as soon as a trip is created, or at a date and time organisers set, so that everyone gets a fair chance?

**A.** I haven't thought about that. Your call.

**Q8.** When do sign-ups close: at the trip's start time, some time before it, or at a date the organiser sets for each trip?

**A.** Sign-ups close at the trip's start time. Nobody can sign up once it has started.

**Q9.** Are any trips restricted to certain members (by experience or paid-up membership, say), or should anything else stop someone booking, such as a temporary bar, unpaid subscriptions or past no-shows?

**A.** I haven't thought about that. Your call.

**Q10.** Does a place depend on payment, approval or a signed waiver? If so, should this service track it, and does non-payment affect someone's place?

**A.** I haven't thought about that. Your call.

**Q11.** If a trip's date or time changes, does everyone keep their place and waiting position or must they confirm again? Should a new reminder be sent if one has already gone out, and can people then drop out without a late penalty?

**A.** I haven't thought about that. Your call.

**Q12.** When organisers cancel a trip, should they be able to give a reason? Do you ever need to reinstate a cancelled trip with its original sign-ups, or is creating a new one fine?

**A.** I haven't thought about that. Your call.

**Q13.** If an organiser changes the number of places, should added places go to waiting people immediately, in order? If places are cut below the number already going, should the change be refused, or should some people (e.g. the latest to join) move to the front of the waiting list?

**A.** Added places go to the people waiting straight away, by the normal rules, and they're emailed. If places are cut below the number going, nobody is removed and nobody is moved. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q14.** Can organisers add or remove a particular member on a trip on their behalf, including over the places limit?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by sending `member_id`, and the member is emailed. Some members phone rather than click. Going over the places limit I haven't thought about. Your call.

**Q15.** Should organisers be able to change the order of the waiting list or choose who gets a free place?

**A.** I haven't thought about that. Your call.

**Q16.** Can organisers sign up for trips like any other member, and does an organiser or leader attending count towards the number of places?

**A.** I haven't thought about that. Your call.

**Q17.** How long before a trip should the reminder go out, and should there be more than one? Should people on the waiting list get one, and should someone who gets a place after that time be reminded straight away?

**A.** One reminder, 2 days before at 09:00 club time, and only to people with a place. It says how to drop out. Two days leaves time to fill a freed place before the 24-hour rule starts. Someone who gets a place after that time gets the reminder at once, one time. Put the timing in the config as `reminder_days` and `reminder_hour`.

**Q18.** Which trip changes and waiting-list changes should be emailed, and to whom (those going, those waiting)? Should members also get confirmation of things they did themselves, such as signing up or dropping out?

**A.** Every mail is plain text, and replies go to real people on the trip's contacts list. Nothing comes from a no-reply address, because members reply to emails. Each mail carries `reply_to`. Ask me about specifics.

**Q19.** Should members be emailed when a new trip is announced or opens for sign-ups, and if so should that go to everyone?

**A.** I haven't thought about that. Your call.

**Q20.** Should organisers be able to send their own message (e.g. a change of meeting point or a weather warning) to everyone on a trip, and should that include the waiting list?

**A.** I haven't thought about that. Your call.

**Q21.** Should organisers get any emails, such as when a trip fills up or someone drops out late, or a list of who's coming with phone numbers shortly before the trip? If so, which organisers and when?

**A.** I haven't thought about that. Your call.

**Q22.** Besides name and phone, do organisers or trip leaders need anything about people on a trip, such as an emergency contact or medical notes?

**A.** I haven't thought about that. Your call.

**Q23.** Can any organiser manage every trip, or only the one who created or leads it? Who can edit members' details or grant and remove the organiser role, and can members edit their own name and phone?

**A.** Any organiser can do anything on any trip. Who edits member details or the organiser role, and whether members edit their own, I haven't thought about. Your call.

**Q24.** Can ordinary members see who else is going on a trip (names only, say), and their own status and waiting-list position?

**A.** A member with a place sees the others going as first name and initial, like "Mary O." A member without a place sees only how many are going. Phone numbers must not get around. Each member sees their own status under `me`: going, waiting with their position, offered, or none. They don't see who else is waiting or how many.

**Q25.** Do trips need any other information, such as a meeting point, description, difficulty or price?

**A.** I haven't thought about that. Your call.

**Q26.** Do you run trips longer than one day, so that they need an end date as well as a start time?

**A.** I haven't thought about that. Your call.

**Q27.** Do organisers need to record who actually turned up, and should no-shows or repeated late drop-outs have any consequence?

**A.** I haven't thought about that. Your call.

**Q28.** Do organisers need a history of who signed up, dropped out or was moved up, and when, to settle disputes or spot repeated late drop-outs?

**A.** Yes, for anything an organiser does for someone else or to a trip. Keep a record of who did it and when, and let organisers read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q29.** Is there any limit on how many upcoming trips or waiting lists a member can be on, or how long a waiting list can be? Should booking two trips that overlap or fall on the same day be blocked?

**A.** I haven't thought about that. Your call.

**Q30.** Can people join, or ask to join, through this service, or do organisers add them? Is there an existing member list to import, and should new members get a welcome email?

**A.** Organisers add members with `POST /members`. Nobody registers themselves, because the club knows its members and open sign-up invites strangers onto trips. An import or a welcome email I haven't thought about. Your call.

**Q31.** When a member is removed from the club, should they be dropped from all upcoming trips (promoting waiting people), logged out at once and emailed about it?

**A.** They're switched off, not deleted, so they can't log in any more. Their places on future trips are freed and passed on to the people waiting. Past trips still show them, because the club wants its history. They get no email about it.

**Q32.** How long should past trip records and members' personal details be kept before being deleted or erased, and can a removed member be added again with the same email?

**A.** I haven't thought about that. Your call.

**Q33.** Is there anything about how your current sign-up method goes wrong that you especially want this service to prevent?

**A.** Nothing comes to mind. Ask me about anything specific.

**Q34.** What time zone is the club in, so that times in emails show as local time?

**A.** Set the zone once in the config as `timezone`; it's `Europe/London` if you leave it out. Every time shown or sent uses that zone, because everyone is in one place and "9:00" must mean 9:00.

**Q35.** How long should an emailed login link stay valid, should it work only once, and how long should someone stay logged in before needing a new one?

**A.** A link works for 7 days and can be used more than once. Staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing.

**Q36.** Should reminders and other trip emails name a contact person for the trip, with their phone number, and if so whom?

**A.** Replies go to the trip's contacts. Those are organisers kept in the trip's `contacts` list, which starts as the organiser who made the trip and can be changed. If no contacts are left, replies go to the club contact in the config. Whether to include phone numbers I haven't thought about. Your call.

**Q37.** Should members be able to opt out of any emails, such as reminders or new-trip announcements?

**A.** I haven't thought about that. Your call.

**Q38.** Should the trip list include past and cancelled trips, or only upcoming ones?

**A.** Upcoming trips, soonest first. Past trips are left out unless someone asks for them. A cancelled trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone.

**Q39.** A booking with a guest needs 2 places. If only 1 is free and that booking is first on the waiting list, should the place go to the next person who fits (with the first keeping their position), be held until 2 are free, or be offered to that member without the guest?

**A.** The place goes to the next person waiting who needs only one place, and the member with the guest stays first in line. An empty seat is worse than a skipped turn.

**Q40.** In the last 24 hours, if a freed place is unaccepted and people are still waiting, can a member who isn't on the waiting list take it with an ordinary sign-up, or is it reserved for those waiting (who claim it with `accept`)? If someone new joins the list then, can they accept it too?

**A.** I haven't thought about that. Your call.

**Q41.** Can a member who is already going or waiting add, remove or rename a guest without losing their own place or queue position? If they add a guest when the trip is full, what should happen (for example, the member keeps their place and only the guest waits)?

**A.** Adding a guest when the trip is full is refused with a plain message, and their booking stays exactly as it was. A guest never waits alone. Adding a guest later is just a second `POST /trips/{id}/signup` with `guest_name`. Removing or renaming a guest I haven't thought about. Your call.

**Q42.** May a member and their guest be split when only 1 place is free: at sign-up, should both wait or may the member go while the guest waits? In the last 24 hours, may a waiting member with a guest accept the single place and go alone?

**A.** At sign-up they aren't split. The guest never holds a place or waits on their own, so the member and their guest wait together. Taking the single place alone in the last 24 hours I haven't thought about. Your call.

**Q43.** When a trip is cancelled, or its date, start time or title changes, should the email go to both those going and those waiting?

**A.** For a cancellation, yes: everyone signed up or waiting is emailed. A trip that vanishes makes people phone. Changes to the date, time or title I haven't thought about. Your call.

**Q44.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out, accepting a place), or only when something happens that they didn't do themselves?

**A.** I haven't thought about that. Your call.

**Q45.** So that "I never dropped out" can be checked, should `GET /log` also record members' own sign-ups, drop-outs and accepts, and automatic moves off the waiting list, not just organisers' actions?

**A.** What I need is a record of anything an organiser does for someone else or to a trip, with who and when. Whether to log members' own actions and automatic moves as well I haven't thought about. Your call.

**Q46.** Should members with a place see other people's guests by name in the list of who's going (for example as first name and initial), or only see them counted in the numbers?

**A.** I haven't thought about that. Your call.

**Q47.** Should ordinary members see the trip contacts, including their names and phone numbers, in the app or in emails, so they can ring them on the day?

**A.** Replies go to the trip's contacts. Whether to include their phone numbers I haven't thought about. Your call.

**Q48.** Besides moves off the waiting list, trip changes and organisers' actions on a member's behalf, should any other change be emailed, for example an improved waiting position, or telling people offered a late place that someone else has taken it?

**A.** Yes. As soon as someone takes a late place, everyone else who was offered it is emailed that it has gone. A better waiting position I haven't thought about. Your call.

**Q49.** Where should the config file live, what should it be called, what format should it use, and what key names do you want for the club contact and any other settings you haven't already named?

**A.** It's `DATA_DIR/config.json`, JSON, read at start, and every key is optional. Call the club contact `club_contact`. The others are `club_name`, `guest_limit` (1), `empty_place_alert_hours` (6) and `claim_hours` (24), along with the ones already named. The numbers will be argued about at the next committee meeting.

**Q50.** When a trip has several contacts, should `reply_to` in each email be a list of all their addresses, one comma-separated string, or just one address?

**A.** A list of all the contacts' addresses in `reply_to`. A real person must get the reply.

**Q51.** How should organisers change a trip's contacts, for example by sending `contacts` as a list of member ids in `PATCH /trips/{id}`, or do your screens already expect a particular field?

**A.** Yes, send `contacts` as a list of organiser member ids in `PATCH /trips/{id}`.

**Q52.** How should someone ask for past trips, for example `GET /trips?past=true`, and should that return only past trips or past and upcoming together?

**A.** I haven't thought about that. Your call.

**Q53.** Do your screens expect particular response shapes, or may we choose: the field holding other people's names (e.g. `going`), whether a guest in the organiser's `going` and `waiting` lists is a `guest_name` on the member's entry or a separate entry, and what each `GET /log` entry contains (e.g. `at`, `actor_id`, `action`, `trip_id`, `member_id`)?

**A.** For other people's names, use `going`, as a list of `{"name": "Mary O."}`. In the organiser's `going` and `waiting` lists, the guest is a `guest_name` on the member's entry, not a separate entry. Each `GET /log` entry has `at`, `by`, `action`, `member` and `trip_id`, with `by` and `member` as email addresses.
