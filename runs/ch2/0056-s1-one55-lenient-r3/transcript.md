# Questions put to the client, and the client's answers

**Q1.** When a place frees up and there is a waiting list, should the first person waiting be moved in automatically and emailed, or be offered the place and have to accept within a time limit?

**A.** Moved in automatically and emailed. It's fair, and it's no work for the organiser.

**Q2.** Is there a cut-off before a trip after which members can no longer drop out, and if so how long before the start, and can organisers still remove someone after it?

**A.** There's no cut-off before the start. If someone can't come, we'd rather know so the seat can go to someone else. An organiser can drop a member out on their behalf at any time before then, by sending `member_id` in the body, and the member gets an email about it.

**Q3.** Are there cut-offs for signing up or joining the waiting list (for example, closed once the trip starts, or a set number of hours before)?

**A.** Nobody can sign up once the trip has started. I haven't set any earlier cut-off.

**Q4.** If a place frees up very close to the trip (say the night before), should the next waiting person still be moved in automatically?

**A.** No. In the last 24 hours the place isn't handed out automatically. Everyone waiting gets an email, and the first to accept gets it with `POST /trips/{id}/accept`. Someone moved up an hour before might never see the email, and then the seat goes empty. The 24 hours is `late_window_hours` in the config.

**Q5.** How long before a trip should the reminder be sent, and should there be more than one?

**A.** Just one reminder, two days before at 09:00 club time. That leaves time to fill a freed place before the 24-hour rule starts. Put the days and hour in the config as `reminder_days` and `reminder_hour`, because the committee will argue about them.

**Q6.** Who should get the reminder: only people with a place, or also those on the waiting list and the organisers?

**A.** Only people with a place. It should tell them how to drop out.

**Q7.** If someone gets a place after the reminder time has already passed, should they get a reminder straight away, or is their confirmation email enough?

**A.** Send them the reminder straight away, once.

**Q8.** If an organiser reduces the number of places below the number already going, what should happen: refuse the change, or move the last people to sign up to the front of the waiting list and email them?

**A.** Neither. Nobody is removed. The trip becomes over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q9.** When an organiser changes a trip's title or start time, who should be emailed (going, waiting, or both), and do title-only changes need an email?

**A.** I haven't thought about that. Your call.

**Q10.** If a trip's date changes after reminders have gone out, should a fresh reminder be sent before the new date?

**A.** I haven't thought about that. Your call.

**Q11.** When a trip is cancelled, should both the going and waiting people be emailed, and should the trip stay visible in the list marked as cancelled or be hidden?

**A.** Email everyone, both going and waiting. Keep the trip in the list marked `cancelled: true`. A trip that just vanishes makes people phone.

**Q12.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only for changes made by others or automatically?

**A.** I haven't thought about emails for their own actions. Your call. When an organiser acts for them, they do get emailed.

**Q13.** Should organisers be emailed about anything, such as a late dropout or a trip filling up, and if so which events and which organisers?

**A.** I haven't thought about that. Your call.

**Q14.** Do organisers need to add or remove a member from a trip on their behalf, for people who phone in?

**A.** Yes. Some members phone in. The organiser's sign-up or drop-out carries `member_id`, plus `guest_name` if there's a guest, and the member is emailed. A member can't do that for someone else.

**Q15.** Can an organiser put someone on a trip beyond the place limit or move someone up the waiting list ahead of others?

**A.** I haven't thought about that. Your call.

**Q16.** Should a member who drops out and signs up again go to the back of the waiting list?

**A.** Yes, to the back.

**Q17.** Can a member be signed up for two trips that overlap in time, or should that be blocked or warned about?

**A.** I haven't thought about that. Your call.

**Q18.** Is there any limit on how many upcoming trips or waiting lists one member can be on at once?

**A.** I haven't thought about that. Your call.

**Q19.** Should ordinary members be able to see who else is going on a trip, and if so only names or also phone numbers?

**A.** Only members who have a place see the others going, and only as first name and initial, like "Mary O.", in a `going` list. Phone numbers and full names are for organisers only, because phone numbers mustn't get around. A member without a place sees only how many are going.

**Q20.** Should the trip list include past trips, or only upcoming ones?

**A.** Upcoming only, soonest first. Past trips only when someone asks for them.

**Q21.** Do organisers need to record attendance or no-shows, and should repeated no-shows or late dropouts affect anything?

**A.** I haven't thought about that. Your call.

**Q22.** When a member is removed from the club, should they be taken off all future trips (promoting the waiting list) and have their login ended immediately, and should they be emailed?

**A.** Switch them off rather than deleting them. They can't log in any more, and their places on future trips are freed and passed on by the normal rules. They don't get an email.

**Q23.** Should past trip records keep a removed member's name, or must their personal details be erased entirely?

**A.** Past trips keep showing them. The club wants its trip history.

**Q24.** Can a removed member be added again later with the same email address?

**A.** I haven't thought about that. Your call.

**Q25.** Should people who are not already on the member list get nothing when they request a login link, with the same reply as members so nobody can discover who belongs?

**A.** Yes. Nobody gets created and no mail goes out, and the reply is exactly the same as for a member. Otherwise anyone could find out who's in the club.

**Q26.** How long should an emailed login link remain valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q27.** How long should a member stay logged in before needing a new link?

**A.** Ninety days.

**Q28.** Do you need to limit how often login links can be requested for one address?

**A.** Yes, at most three links per address per hour, and that counts addresses that aren't members too. The reply looks the same either way. It stops someone filling a member's inbox.

**Q29.** Can organisers make other members organisers or remove that role later, and can one organiser delete another?

**A.** I haven't thought about that. Your call.

**Q30.** Should members be able to view or update their own name, phone number or email, or is that only for organisers?

**A.** I haven't thought about that. Your call.

**Q31.** Do organisers need to edit member details after adding them?

**A.** I haven't thought about that. Your call.

**Q32.** Do you need to load the existing 200 members in bulk, for example from a spreadsheet, and should they get a welcome email?

**A.** I haven't thought about that. Your call.

**Q33.** Is a phone number required for every member, and are names and email addresses enough to identify people (no two members sharing one email, such as a couple)?

**A.** I haven't decided whether a phone number is required. Your call. Every member needs their own email address, so a couple can't share one. Compare addresses ignoring case and spaces, and refuse a second member with the same address.

**Q34.** Can members bring guests who take up places?

**A.** Yes, one guest per trip. The guest is named and takes a place. Partners come along, but more than one would crowd members out. Send it as `guest_name` on the sign-up, and it counts as two in `places_taken`.

**Q35.** Should members be emailed when a new trip is announced, and should signup open immediately or at a set date and time?

**A.** I haven't thought about that. Your call.

**Q36.** Do trips need other details such as meeting point, description, end time or walk difficulty?

**A.** I haven't thought about that. Your call.

**Q37.** What timezone is the club in, so that trip times in emails read correctly for members?

**A.** Set it once, as `timezone` in `config.json`. It's an IANA name, and Europe/London if it isn't set. Every time shown or emailed uses that zone, in 24-hour HH:MM. Everyone's in one place, so "9:00" must mean 9:00.

**Q38.** Can a trip be changed or a cancellation undone after the trip has been cancelled or has already started?

**A.** I haven't thought about that. Your call.

**Q39.** Does a trip need a named leader who gets the attendee list, for example emailed to them before the walk?

**A.** Each trip has `contacts`, a list of organisers. It starts as the organiser who made the trip and can be changed with `PATCH /trips/{id}`. Replies to trip mail go to all of them, so a person always gets it.

**Q40.** Is there any payment, waiver, emergency contact or medical information that needs collecting at signup?

**A.** I haven't thought about that. Your call.

**Q41.** If only one place is free and the first person waiting has a guest (so needs two), should we hold the place for them, pass it to the next person who fits, or offer them the place without the guest?

**A.** Pass it to the next person who fits. The pair stays first in line and moves up when two places are free, because an empty seat is worse than a skipped turn. If only pairs are waiting, offer the single place to them one at a time in waiting order. Each has `claim_hours` (24 unless changed) to take it without their guest, and nobody else can take it while it's held.

**Q42.** In the last 24 hours, if a place is free and people are waiting but nobody has accepted yet, can someone not on the list simply sign up and take it, or is it reserved for those waiting?

**A.** I haven't thought about that. Your call.

**Q43.** If a place is already free with people waiting when the 24-hour window begins (say a guest pair couldn't fit), or an organiser adds places during the window, should everyone waiting get the same first-to-accept email?

**A.** Yes. Once the trip is inside the last 24 hours, any free place with people waiting goes to whoever accepts first, and everyone waiting gets that email. That includes a place left over from before and places an organiser adds. Someone that close to the trip might not see an email in time.

**Q44.** Can someone who is already going or waiting add, remove or rename their guest without losing their place or position, and if adding a guest when the trip is full, what should happen?

**A.** Adding a guest on a full trip is refused with a plain message, and the booking stays as it was. A guest never waits alone. Adding a guest later is just a second `POST /trips/{id}/signup` with `guest_name`. I haven't thought about removing or renaming a guest. Your call.

**Q45.** Where should `config.json` live (in `DATA_DIR` or next to `server.py`), and is it enough to read it when the server starts?

**A.** In `DATA_DIR/config.json`, and reading it when the server starts is enough.

**Q46.** For replies to go to all trip contacts, is it right to add a `reply_to` list of their email addresses to each trip email's JSON file, or do you expect a different field or format?

**A.** Yes, that's right. Each mail file gets `reply_to` as a list of the trip contacts' email addresses.

**Q47.** How should `contacts` be sent and returned: as a list of organiser member ids, and should ordinary members also see the contacts' names on a trip?

**A.** Yes, `contacts` is a list of organiser member ids, set with `PATCH /trips/{id}`. I haven't thought about whether ordinary members see the contacts' names. Your call.

**Q48.** If a trip's only contact is switched off or stops being an organiser, who should take over as contact?

**A.** Nobody takes over automatically. If a trip has no contacts left, replies go to the club contact, `club_contact` in the config, so a person still gets them.

**Q49.** Should members with a place see other people's guests in the `going` list, and if so as first name and initial, or as something like "Mary O.'s guest"?

**A.** I haven't thought about that. Your call.

**Q50.** Can members, not just organisers, ask for past trips, and is `GET /trips?past=true` an acceptable way to ask?

**A.** I haven't thought about that. Your call.

**Q51.** Should a member be able to see their own status on a trip (going, waiting and position, guest name) in the trip list and trip details, for the screens to show?

**A.** Yes. When a member reads a trip, they see their own state in `me`: `going`, `waiting` with their `position`, `offered`, or `none`. That's how they see where they stand. I haven't thought about the trip list or the guest name. Your call.

**Q52.** Once a trip has started, should organisers still be able to add or remove people, for example to correct the record of who actually came?

**A.** No. Once a trip has started, nobody drops out and nobody joins part-way, so the record shows who was going. Money and reservations are the trip organiser's business, not the tool's.

**Q53.** When an organiser raises the number of places well before the trip, should waiting people be moved in automatically and emailed, just as when someone drops out?

**A.** Yes. They move up by the normal rules and get an email, the same as when someone drops out.

**Q54.** If a trip is moved so that it is again more than 24 hours away and there are free places and people waiting, should they be moved in automatically in order?

**A.** I haven't thought about that. Your call.

**Q55.** Is there anything that must appear in trip emails beyond the title, date and time (and how to drop out in the reminder), such as the contacts' names or phone numbers?

**A.** I haven't thought about that. Your call.
