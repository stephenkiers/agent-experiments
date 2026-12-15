# Questions put to the client, and the client's answers

**Q1.** What goes wrong today with how you run sign-ups (e.g. no-shows, late drop-outs, queue-jumping, organiser admin), so we know which problem matters most to solve?

**A.** Today it's a reply-all email thread and one organiser's spreadsheet. The thing that matters most is that no seat goes empty on a full trip. Next worst is a member who thought they were going and was never told otherwise. Ask me about specifics.

**Q2.** When a place frees up on a full trip, should the first person waiting get it automatically, or be offered it and have to accept within a time limit (and if so, how long)?

**A.** Automatically. The first person waiting gets it and is emailed. It's fair and it's no work for the organiser.

**Q3.** Is there a cut-off after which members can no longer sign up or drop out themselves (e.g. the trip start or a set time before it), and what should happen with a late drop-out?

**A.** The cut-off is the trip start. Nobody can sign up after a trip has started. Dropping out after the start is refused with a plain message saying the trip has started, and they still show as going. For a late drop-out in the last 24 hours, the freed place isn't handed out automatically. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it.

**Q4.** If a place frees up very close to the start (say the night before), should the next person still be moved in automatically, should promotions stop, or should an organiser decide?

**A.** In the last 24 hours nobody is moved in automatically. Everyone waiting is emailed and the first to accept gets it, through `POST /trips/{id}/accept`. Someone moved up an hour before may never see the email, and then the seat goes empty.

**Q5.** Can organisers add or remove a particular member on a trip (e.g. for someone who phones in or doesn't use email), or reorder the waiting list?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by sending `member_id` in the body, and the member is emailed. Some members phone. Reordering the waiting list I haven't thought about. Your call.

**Q6.** Do any members lack their own email address or share one, such as couples? If so, how should they log in and be told apart?

**A.** Every member has their own address. A second member with the same address is refused, and addresses are compared ignoring case and spaces. Members with no email at all I haven't thought about. Your call.

**Q7.** Can a member bring a guest or sign up someone else (and would a guest take a place), or is it strictly one place per member?

**A.** A member may bring one guest per trip. The guest is named with `guest_name` and takes a place. More than one crowds members out. A member can't sign up another member. Only organisers can act for someone else.

**Q8.** Is any payment or deposit tied to a place that affects dropping out or moving up from the waiting list?

**A.** No. Money and reservations are the trip organiser's business, not the tool's.

**Q9.** If an organiser lowers the places below the number already going, should the change be refused, the latest sign-ups moved to the front of the waiting list, or everyone keep their place? If places are increased, should waiting people be moved in automatically, in order?

**A.** If places are cut, everyone keeps their place. The trip is over-full and takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip. If places are raised, the people waiting move up by the normal rules in order, with an email.

**Q10.** What details do members need for a trip beyond title, start time and places (e.g. meeting point, description, difficulty, distance, end time, cost, what to bring), and should emails include them in the first version?

**A.** I haven't thought about that. Your call.

**Q11.** Which changes to a trip (date/time, title, places, cancellation) should email people, and should waiting-list members be told too?

**A.** A cancelled trip stays in the list marked `cancelled: true`, and everyone signed up or waiting is emailed. A trip that just vanishes makes people phone. Ask me about specifics.

**Q12.** Should members get an email confirming their own sign-up, waiting-list place or drop-out, or only when something happens that they didn't do themselves?

**A.** I haven't thought about that. Your call.

**Q13.** How long before a trip should the reminder go out (we suggest 24 hours), should there be just one, and should it go only to those with a place or to the waiting list too?

**A.** One reminder, 2 days before at 09:00 club time, and only to people with a place. It should say how to drop out. Two days leaves time to fill a freed place before the 24-hour rule starts. Put those in the config as `reminder_days` and `reminder_hour`.

**Q14.** Are there limits on how many trips a member can hold or wait for at once, such as a maximum number or no overlapping trips?

**A.** I haven't thought about that. Your call.

**Q15.** If a member drops out and later signs up again, should they go to the back of the queue like anyone new?

**A.** Yes, they go to the back.

**Q16.** Should ordinary members see only trip details, counts and their own status (including waiting position), or also the names of others going? We assume phone numbers stay visible to organisers only.

**A.** A member with a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going, plus their own status in `me`, with their position if they're waiting. You're right that phone numbers and full names are for organisers only, so they don't get around.

**Q17.** When a member is removed from the club, should they be logged out at once (with unused login links disabled), dropped from all future trips and waiting lists with others moved up, and told by email?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on by the normal rules. Past trips still show them. They aren't emailed.

**Q18.** If someone not on the members list asks for a login link, is it right to show the same response as for a member and send nothing (so outsiders can't discover who belongs), or should they be able to join or be told to contact an organiser?

**A.** Yes, the same reply as for a member, and nothing is sent. Otherwise anyone could find out who's in the club. Nobody registers themselves. Only an organiser adds members.

**Q19.** How long should an emailed login link stay usable (and only once?), and how long should a member stay logged in before needing a new one? We suggest 15 minutes, single use, and 30 days with a log-out option.

**A.** A link works for 7 days and can be used more than once, and staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing. A log-out option I haven't thought about. Your call.

**Q20.** How will you get your 200 existing members into the service: is adding them one at a time good enough for now, or do you need a bulk import?

**A.** I haven't thought about that. Your call.

**Q21.** Should organisers be emailed when someone drops out, is moved up or a trip fills up (always, or only close to the trip), and if so all organisers or just the trip's own?

**A.** I haven't thought about that. Your call.

**Q22.** Does each trip have a particular organiser or leader responsible for it?

**A.** Any organiser can do anything on any trip. Each trip has `contacts`, a list of organisers that starts as the one who made it and can be changed with `PATCH /trips/{id}`. Replies to trip mail go to all of them. If none is left, replies go to the club contact in the config.

**Q23.** Do all organisers have full power over every trip and member, including managing other organisers, or should some of that be limited (e.g. to the first organiser)?

**A.** Any organiser can do anything on any trip. Managing other organisers I haven't thought about. Your call.

**Q24.** Can organisers make members organisers or remove that role without deleting them, and should removing the first or last remaining organiser be refused so the club can't be locked out?

**A.** I haven't thought about that. Your call.

**Q25.** Can organisers sign up for trips themselves, taking one of the limited places like any other member?

**A.** I haven't thought about that. Your call.

**Q26.** What time zone is the club in, so emails can show local times rather than UTC?

**A.** Every time is in the club's own zone, set once as `timezone` in `config.json` and Europe/London unless changed. That zone is used both in what's shown and what's sent. Everyone is in one place, so "9:00" must mean 9:00.

**Q27.** If someone gets a place after the reminder time has passed, or a trip is moved after reminders have gone out, should they be sent a reminder straight away or for the new time (with places kept)?

**A.** Someone who gets a place after the reminder time is sent the reminder at once, one time. A trip moved after reminders have gone I haven't thought about. Your call.

**Q28.** Is cancelling a trip final, or do you need to be able to reinstate one cancelled by mistake with its sign-ups intact?

**A.** I haven't thought about that. Your call.

**Q29.** After a member is removed, should their name, contact details and past attendance be erased or kept, and how long should past trips and attendance lists be kept at all?

**A.** Kept. A removed member is switched off, not deleted, and past trips still show them, because the club wants its trip history. How long to keep things I haven't thought about.

**Q30.** Do you need a record of who actually turned up, no-shows or late drop-outs?

**A.** I haven't thought about that. Your call.

**Q31.** Do you expect the service to hold any sensitive information beyond name, email and phone, such as emergency contacts or medical notes?

**A.** I haven't thought about that. Your call.

**Q32.** Should organisers be able to edit a member's name, email or phone, or members update their own, for example after a typo?

**A.** I haven't thought about that. Your call.

**Q33.** Should the trip list show past and cancelled trips (marked as such), or only upcoming ones?

**A.** Soonest first, with past trips left out unless asked for. Cancelled trips stay in the list marked cancelled.

**Q34.** Should sign-up open as soon as a trip is created or at a set date and time, and should members be emailed when a new trip opens?

**A.** I haven't thought about that. Your call.

**Q35.** Should organisers be able to attach a short message to a change or cancellation, to be included in the email?

**A.** I haven't thought about that. Your call.

**Q36.** What does the club call things (trip or walk, organiser or leader, sign up or book, drop out or cancel), so the service and emails use your words?

**A.** I haven't thought about that. Your call.

**Q37.** Do organisers need a record of who did what and when (e.g. who removed a member or cancelled a trip) to settle disputes?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q38.** If something fails, should a reminder missed during server downtime be sent late (if the trip hasn't started), and is it better for a member to occasionally get an email twice or occasionally miss one?

**A.** Each reminder is sent exactly once, even if the server restarts or the clock jumps past the reminder time.

**Q39.** How will you judge after a few trips that this is working for you?

**A.** No seat goes empty on a full trip, and nobody turns up thinking they're going when they weren't told otherwise.

**Q40.** When a member with a guest needs two places but only one is free (at sign-up, or when a place frees up and they are first in the queue), should the member take it alone with the guest waiting, should both be passed over for the next person who fits, or should the place be held until two are free?

**A.** Neither waits alone, and the place isn't held. The next person behind them who needs one place gets it, and the pair stays first in line. An empty seat is worse than a skipped turn.

**Q41.** In the last 24 hours, while a freed place is on offer to the waiting list, can a member who isn't on the list sign up and take it, either straight away or after some time if nobody accepts, or is it reserved for those waiting?

**A.** If nobody accepts, the offer stays open until the trip starts. If the place is still empty a set number of hours before the start, the organisers are emailed. Make that a setting, `empty_place_alert_hours`, 6 unless changed. Whether someone not on the waiting list can grab it I haven't thought about. Your call.

**Q42.** Can a member who has a place or is waiting add or drop just their guest later without losing their own place or position, and if the trip is full, should an added guest wait behind everyone already on the waiting list?

**A.** Adding a guest is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full, it's refused with a plain message and the booking stays as it was. A guest never waits alone. Dropping just the guest I haven't thought about. Your call.

**Q43.** When an organiser signs someone up (for example, someone who phones in) and the trip is full or has people waiting, should that member join the back of the waiting list, get a place even if it goes over the limit, or should the organiser be able to choose?

**A.** Same as anyone else: if the trip is full, they join the waiting list and are told their position.

**Q44.** When a trip's date, start time or title changes, who should be emailed (those going, those waiting, both or nobody), and after a date or time change does everyone keep their place and waiting position or must they confirm again?

**A.** I haven't thought about that. Your call.

**Q45.** Should people still waiting be sent a clear "you are not going" email before the trip (for instance when the reminders go out, 2 days before), so nobody turns up assuming they got in, and if so when?

**A.** I haven't thought about that. Your call.

**Q46.** What should members without a place, and those with one, see of guests: is a guest listed in `going` like a member (first name and initial), just counted, or shown as "guest of Mary O."?

**A.** I haven't thought about that. Your call.

**Q47.** Should the log record members' own sign-ups, drop-outs and accepts, and automatic move-ups (with who and when), as well as what organisers do, so that "I never dropped out" can be checked?

**A.** What I decided is that anything an organiser does for someone else, or to a trip, goes in `GET /log` with who and when. Members' own actions and automatic move-ups I haven't thought about. Your call.

**Q48.** Can an organiser bring back a switched-off or removed member (for example after a lapsed subscription or a removal by mistake), and should re-adding the same email address switch the old record back on with its history or be refused as a duplicate?

**A.** I haven't thought about that. Your call.

**Q49.** Should the trip's contacts be emailed when a member drops out late or a freed place is still unclaimed, so they can phone someone and stop the seat going empty?

**A.** If a freed place is still unclaimed a set number of hours before the start, the trip's contacts are emailed. Make that `empty_place_alert_hours`, 6 unless changed. A separate email for a late drop-out I haven't thought about.

**Q50.** Can organisers still add or drop people after a trip has started, for example to correct who came, or is the list then frozen for everyone?

**A.** Once a trip has started, nobody signs up and nobody drops out. Organisers correcting who actually came I haven't thought about. Your call.

**Q51.** Trip emails need replies to reach the trip's contacts, so is it all right for members to see those organisers' names and email addresses in emails and trip details?

**A.** Yes. Mail should come from a named person, and members reply to emails, so a person has to get the reply. Each mail carries `reply_to` with the contacts' addresses.

**Q52.** Should emails about a trip include a web link to that trip on the future screens (such as https://club.example/trips/{id}) so members can accept or drop out from it, and if not, what should the email tell them to do?

**A.** I haven't thought about that. Your call.

**Q53.** If a member asks for their personal data to be erased, should an organiser be able to do that (keeping an anonymous entry in past trips), or is switching them off enough for now?

**A.** I haven't thought about that. Your call.

**Q54.** Anyone can request login links for a member's address over and over, so is it acceptable to limit it to a few emails per address per hour while still giving the same reply?

**A.** Yes, at most 3 links per address per hour, and the reply stays the same. Requests for addresses that aren't members count too. It stops someone filling a member's inbox.
