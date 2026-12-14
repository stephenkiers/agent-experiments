# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting be moved in automatically (and emailed), or offered it and asked to confirm within some time limit?

**A.** Move them in automatically and email them. It's fair, and it's no work for the organiser.

**Q2.** If people are offered a place rather than moved in automatically, or if a place frees up very close to the trip, is there a cut-off after which the waiting list stops being promoted?

**A.** Yes. In the last 24 hours before a trip, a freed place isn't handed out automatically. Everyone waiting is emailed and the first to accept gets it, by `POST /trips/{id}/accept`. Someone moved up an hour before might never see the email, and then the seat goes empty. The 24 is `late_window_hours` in the config.

**Q3.** Is there a deadline after which members can no longer drop out on their own, and if so, what should happen when someone needs to pull out late?

**A.** I haven't thought about that. Your call.

**Q4.** Is there a time after which new sign-ups close, such as when the trip starts or a set number of hours or days before?

**A.** Nobody can sign up once the trip has started.

**Q5.** How long before a trip should the reminder be sent, and should there be more than one?

**A.** One reminder, two days before, at 09:00 club time, and it says how to drop out. Two days leaves time to fill a freed place before the 24-hour rule starts. Put the numbers in the config as `reminder_days` and `reminder_hour`.

**Q6.** Should people on the waiting list get a reminder too, or only those with a place?

**A.** Only people with a place. The waiting list doesn't get one.

**Q7.** If someone gets a place after the reminder time has already passed, should they get a reminder straight away?

**A.** Yes, send it to them at once, and only once.

**Q8.** If an organiser moves a trip to a new date after reminders have gone out, should a fresh reminder be sent before the new date?

**A.** I haven't thought about that. Your call.

**Q9.** If an organiser reduces the number of places below the number already going, should the latest sign-ups be moved to the top of the waiting list, should everyone keep their place, or should the change be refused?

**A.** Everyone keeps their place. Nobody is removed. The trip is just over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q10.** If an organiser increases the number of places, should waiting members be moved in automatically in order?

**A.** Yes. They move up by the normal rules, in order, and each one gets an email.

**Q11.** Which trip changes should email people (title, date/time, number of places), and should those on the waiting list be told as well as those going?

**A.** I haven't thought about that. Your call.

**Q12.** When a trip is cancelled, should everyone going and waiting be emailed, and should the trip still appear in the trip list marked as cancelled?

**A.** Yes to both. Everyone going or waiting is emailed, and the trip stays in the list with `cancelled: true`. A trip that vanishes makes people phone.

**Q13.** When an organiser removes a member, should they be dropped from all upcoming trips, with waiting people moved up, and should the removed person get any email?

**A.** Yes. Their places on future trips are freed and passed on to people waiting by the usual rules. The removed member gets no email.

**Q14.** Should we keep a removed member's name and history on past trips, or erase their personal details entirely?

**A.** Keep them. A removed member is switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q15.** If a removed member's email is added again later, should it restore their old record or create a fresh one?

**A.** I haven't thought about that. Your call.

**Q16.** Should members get a confirmation email for their own actions, such as signing up, joining the waiting list or dropping out, or only for changes made by others or by the system?

**A.** I haven't thought about that. Your call.

**Q17.** Should organisers be emailed about anything, such as a late drop-out or a trip filling up?

**A.** I haven't thought about that. Your call.

**Q18.** Should organisers be able to add a member to a trip or take them off it on their behalf, for example someone who phones in?

**A.** Yes. Some members phone. The organiser's sign-up or drop-out call carries `member_id`, plus `guest_name` if wanted, and the member gets an email. A member can't do that for someone else.

**Q19.** Should organisers be able to override the limit or reorder the waiting list, for instance to give priority to a particular person?

**A.** I haven't thought about that. Your call.

**Q20.** Is there any limit on how many trips a member can sign up for, or any check against being on two trips that overlap or fall on the same day?

**A.** I haven't thought about that. Your call.

**Q21.** Can organisers sign up for trips as ordinary participants, taking up a place like anyone else?

**A.** I haven't thought about that. Your call.

**Q22.** Can any organiser manage any trip and see its list, or only the organiser who created it (or a named leader)?

**A.** Any organiser can do anything on any trip. Each trip has `contacts`, a list of organisers set with `PATCH /trips/{id}`. It starts as the organiser who made the trip, and replies to trip mail go to all of them.

**Q23.** Should ordinary members be able to see who else is going or waiting on a trip, or just the numbers?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Nobody but organisers sees full names or phone numbers, because phone numbers must not get around.

**Q24.** Should each member be able to see their own status and waiting position when viewing trips?

**A.** Yes. A member looking at a trip gets `me` with their status: going, waiting, offered or none. If they're waiting it includes their own `position`. They aren't shown how long the waiting list is or who's on it.

**Q25.** Should the trip list show past and cancelled trips, or only upcoming ones?

**A.** Soonest first, with past trips left out unless asked for. Cancelled trips stay in, marked cancelled.

**Q26.** Do trips need any other details, such as description, meeting point, end time, difficulty or cost?

**A.** I haven't thought about that. Your call.

**Q27.** Do you need to collect anything per trip or per member for safety, such as an emergency contact or a car-share offer?

**A.** I haven't thought about that. Your call.

**Q28.** Do members pay for trips, and if so does payment affect whether they hold a place?

**A.** I haven't thought about that. Your call.

**Q29.** Can members bring guests or sign up someone else, such as a partner or child, or is it strictly one place per member?

**A.** One guest per member per trip. The guest is named with `guest_name` and takes a place, so the booking counts as two. Partners come along, but more than one guest crowds members out.

**Q30.** After a trip, do you need to record who actually turned up, or penalise no-shows or repeated late drop-outs?

**A.** I haven't thought about that. Your call.

**Q31.** Should times in emails be shown in your local time, and if so which time zone is the club in?

**A.** Yes, every time is in the club's own zone, set once as `timezone` in the config. It's `Europe/London` if nothing's set. Everyone's in one place, so 9:00 has to mean 9:00.

**Q32.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q33.** How long should a member stay logged in before needing a new link?

**A.** Ninety days.

**Q34.** Should organisers be able to make another member an organiser, or remove that role, after the member has been added?

**A.** I haven't thought about that. Your call.

**Q35.** Do members need to update their own name, phone or email, or do organisers handle all changes?

**A.** I haven't thought about that. Your call.

**Q36.** How will the existing 200 members get into the system: added one at a time, or do you need a bulk import from a spreadsheet?

**A.** I haven't thought about that. Your call.

**Q37.** Can people who are not yet on the members list register themselves, or is membership strictly added by organisers?

**A.** Strictly added by organisers, with `POST /members`, and nobody registers themselves. The club knows its members, and open sign-up invites strangers on to trips.

**Q38.** Can two members share an email address, for example a couple, or is each address unique to one person?

**A.** Each address belongs to one member. Addresses are compared ignoring case and spaces, so a second member with the same address is refused.

**Q39.** Should an organiser be able to edit a trip once it has started, or restore a cancelled one?

**A.** I haven't thought about that. Your call.

**Q40.** Do you have preferred wording, a club name or a sign-off you want used in the emails?

**A.** The wording of each email goes in its own file under `templates/`, so the secretary can reword them without touching code.

**Q41.** If a booking of two (member plus guest) is first on the waiting list and only one place frees up, should the next person who fits go ahead of them, should the place be held until two are free, or can the booking be split?

**A.** The next person who fits goes ahead and gets the place, and the pair stays first in line. They move up when two places are free. An empty seat is worse than a skipped turn.

**Q42.** In the last 24 hours, if people are waiting and a place is free, can a member who isn't on the waiting list sign up and take it straight away, or must they join the list and accept like everyone else?

**A.** I haven't thought about that. Your call.

**Q43.** If a member with a guest signs up when only one place is left, should both go on the waiting list, or should the member get the place and the guest wait?

**A.** Both go on the waiting list together. A member and their guest are one booking, and the guest never holds a place on their own.

**Q44.** Can a member add, remove or rename a guest on an existing booking without losing their place, and if they add one when the trip is full, what should happen?

**A.** If they add a guest when the trip is full, it's refused with a plain message and their booking stays as it was, because a guest never waits on their own. Adding a guest is just a second `POST /trips/{id}/signup` with `guest_name`. I haven't thought about removing or renaming a guest. Your call.

**Q45.** What file name, location and format should the config use (for `late_window_hours`, `reminder_days`, `reminder_hour` and `timezone`), for example `config.json` in the repository root?

**A.** It's a JSON file at `DATA_DIR/config.json`, not the repository root, and every key is optional. It's read when the server starts. The committee will argue about the numbers, so they don't belong in code.

**Q46.** What exactly should `PATCH /trips/{id}` take for `contacts`, for example a list of organiser member ids, and should replies go to them via a `reply_to` field in the outbox email?

**A.** Yes to both. `contacts` is a list of organiser member ids, set with `PATCH /trips/{id}`, and each mail file has `reply_to` as a list of their addresses. Members reply to emails, so a person has to get the reply.

**Q47.** How should guests appear in the `going` and `waiting` lists, for example as a `guest_name` field on the member's entry or as separate entries, and do other members with places see the guest's name?

**A.** In an organiser's `going` and `waiting` lists, the guest is a `guest_name` field on the member's entry. I haven't thought about whether other members see the guest. Your call.

**Q48.** If a trip is moved from inside the 24-hour window to a later date, should open offers be withdrawn and free places handed out automatically to the waiting list in order again?

**A.** I haven't thought about that. Your call.

**Q49.** When a member on the waiting list turns down or ignores a late offer, should they stay on the list in the same position until the trip starts?

**A.** The offer stays open until the trip starts, so ignoring it doesn't lose them anything there. I haven't thought about their position beyond that. Your call.

**Q50.** After a trip has started, should drop-outs, accepting offers and organiser additions all be refused, so that the list stays as a record of who was booked?

**A.** Yes. Once the trip has started it's too late. A drop-out is refused with a plain message saying the trip has started, and the record still shows them as going. Nobody joins part-way either.

**Q51.** When an organiser signs up a phoned-in member for a full trip, should that member join the end of the waiting list like anyone else?

**A.** Yes. They join the end of the waiting list like anyone else and are told their position. First come, first served.

**Q52.** If an organiser who is the only contact for a trip is removed, who should become the contact?

**A.** Nobody new becomes a contact automatically. Replies go to the club contact address, `club_contact` in the config.

**Q53.** Should the system refuse to remove the last remaining organiser, including when an organiser tries to remove themselves?

**A.** I haven't thought about that. Your call.

**Q54.** In the last 24 hours, should someone who joins the waiting list while a place is already on offer be offered it too, straight away?

**A.** I haven't thought about that. Your call.

**Q55.** If an organiser creates or moves a trip so that it starts less than two days away, should the reminder go to those already going at once, even outside the usual 09:00?

**A.** I haven't thought about that. Your call.
