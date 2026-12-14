# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically, or be emailed an offer they must accept within some time limit (and if so, how long)?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair, and it's no work for the organiser.

**Q2.** Is there a cut-off before a trip after which members can no longer drop out or sign up, or can they do either right up until it starts?

**A.** No earlier cut-off. They can do either right up until the trip starts, and nobody can sign up once it has started.

**Q3.** Do any members share an email address (couples or families, say), or have none at all, and if so how should each of them log in, sign up and get emails?

**A.** Every member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same one. As for members with no email at all, I haven't thought about that. Your call.

**Q4.** Can members bring guests or sign up a partner, child or other non-member, and if so does each person take a place and how are they handled on the waiting list?

**A.** A member may bring one guest per trip. The guest is named and takes a place, so call the field `guest_name`, and a booking with a guest counts as 2 in `places_taken`. A second guest is refused, because partners come along but more would crowd members out. Ask me about specifics on the waiting list.

**Q5.** Is any trip restricted or prioritised for certain people (e.g. new members, those who missed out last time, or an experience or fitness requirement), or is it strictly first come, first served?

**A.** Strictly first come, first served. It has to be fair and plain to see.

**Q6.** Do sign-ups for a trip open as soon as it's created, or do organisers need to prepare it first and open it at a chosen date and time?

**A.** I haven't thought about that. Your call.

**Q7.** Besides title, start time and number of places, what must members know about a trip (e.g. meeting point, end time, difficulty, cost, kit), and which of these should appear in emails?

**A.** I haven't thought about that. Your call.

**Q8.** Does each trip have a named leader, and if so should members be given their contact details and should the leader be the one who gets that trip's notices?

**A.** Each trip has a list of contacts chosen from the organisers. It starts as the organiser who made the trip and can be changed with `PATCH /trips/{id}` on `contacts`. Replies to that trip's mail go to all of them, and if none is left they go to the club contact in the config.

**Q9.** Can every organiser edit, cancel and see contact details for every trip, or only the trips they set up or lead?

**A.** Every organiser can do anything on any trip. Phone numbers and full names are for organisers, all of them.

**Q10.** Do organisers or a trip's leader count towards the number of places when they go on a trip?

**A.** I haven't thought about that. Your call.

**Q11.** Can an organiser override the normal rules, such as moving someone up the waiting list or adding an extra person to a full trip?

**A.** I haven't thought about that. Your call.

**Q12.** Do organisers need to add or remove a particular member on a trip on their behalf (for example someone who phones in)?

**A.** Yes. An organiser can sign a member up or drop them out by sending `member_id` in the body, and the member is emailed. Some members phone.

**Q13.** If an organiser reduces the number of places below the number already going, what should happen: refuse the change, move the latest sign-ups to the top of the waiting list, or let the trip stay over-full?

**A.** Let it stay over-full. Nobody is removed. It takes no more sign-ups and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q14.** Should waiting-list promotion stop at some point before the trip (e.g. nobody gets moved up in the last 24 hours), and if so what happens to the freed place?

**A.** Yes. In the last 24 hours a freed place isn't given automatically. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before may never see it. The hours are `late_window_hours` in the config.

**Q15.** Are any trips longer than one day, so that they need an end date, or different rules for reminders, drop-outs or clashes?

**A.** I haven't thought about that. Your call.

**Q16.** Is there any limit on how many trips a member can be signed up or waiting for, including two trips on the same day?

**A.** I haven't thought about that. Your call.

**Q17.** How will your roughly 200 existing members get into the system: added one at a time by an organiser, imported from a list, or by signing themselves up?

**A.** An organiser adds them with `POST /members`. Nobody registers themselves, because the club knows its members and open sign-up invites strangers.

**Q18.** Are there trips already planned with sign-ups and waiting lists that need to be carried over with their current order?

**A.** I haven't thought about that. Your call.

**Q19.** How should members' name, phone or email be corrected when they change: by organisers only, or by members themselves too?

**A.** I haven't thought about that. Your call.

**Q20.** Do you need to make an existing member an organiser, or take that role away, without removing and re-adding them?

**A.** I haven't thought about that. Your call.

**Q21.** Do members lapse, for instance when an annual subscription runs out, and should they then be blocked from signing up without being removed altogether?

**A.** I haven't thought about that. Your call.

**Q22.** When a member is removed from the club, should they be dropped from all upcoming trips (freeing their places for the waiting list), and should they be emailed about it?

**A.** Yes, their places on future trips are freed and passed on to whoever's waiting by the normal rules. They're switched off, not deleted, and they get no email.

**Q23.** What time zone should dates and times in emails be shown in (for example UK time, including clock changes), and is the club always in that one zone?

**A.** The club's own time zone, set once as `timezone` in `config.json`, `Europe/London` if it's not set. Everyone is in one place, and "9:00" must mean 9:00.

**Q24.** How long before a trip should the reminder be sent?

**A.** Two days before, at 09:00 club time, and only to people with a place. That gives time to fill a freed place before the last-24-hours rule starts. Put it in the config as `reminder_days` and `reminder_hour`.

**Q25.** When a trip's date or time changes, do people keep their places and waiting positions automatically, or must they confirm they can still come?

**A.** I haven't thought about that. Your call.

**Q26.** Which changes to a trip should email members (title, start time, number of places), and should people on the waiting list be told as well as those going?

**A.** I haven't thought about that. Your call.

**Q27.** Should members be emailed when a new trip is announced or opens for sign-ups, and if so should that go to everyone?

**A.** I haven't thought about that. Your call.

**Q28.** Do organisers need to send their own message to everyone on a trip, such as a change of meeting point or a weather warning?

**A.** I haven't thought about that. Your call.

**Q29.** Can a cancelled trip be reinstated, for example after a weather scare, and if so should the previous sign-ups and waiting list come back?

**A.** I haven't thought about that. Your call.

**Q30.** When an organiser cancels or changes a trip, should they be able to include a reason or note in the email to members?

**A.** I haven't thought about that. Your call.

**Q31.** Do trip leaders need any safety information, such as an emergency contact or medical notes, and if so who should be allowed to see it?

**A.** I haven't thought about that. Your call.

**Q32.** Are members' phone numbers visible to all organisers, or only to that trip's leader, and can a leader who isn't an organiser see them for their own trip?

**A.** Phone numbers are for organisers only. Phone numbers must not get around.

**Q33.** Should ordinary members see who else is going on a trip (names only, say), or just the number of places taken?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.", in the `going` list. A member without a place sees only how many are going. Phone numbers must not get around.

**Q34.** Should organisers be emailed about anything, such as a member dropping out, especially close to the trip?

**A.** I haven't thought about that. Your call.

**Q35.** Should the organiser or leader be sent the final list of names and phone numbers automatically before each trip, and if so how long before?

**A.** I haven't thought about that. Your call.

**Q36.** Should people still on the waiting list be told at some point that they have not got a place, so they don't turn up or keep the day free?

**A.** I haven't thought about that. Your call.

**Q37.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only for things that happen to them without their doing it?

**A.** I haven't thought about that. Your call.

**Q38.** Can members choose to stop any of the emails, such as reminders, or must everyone receive all emails that concern them?

**A.** I haven't thought about that. Your call.

**Q39.** Do you need a record of who did what and when (sign-ups, drop-outs, moves up, cancellations, removals), for example to settle disputes about places?

**A.** Yes, for anything an organiser does for someone else or to a trip: who, what and when, readable by organisers at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q40.** Should removed members' names and phone numbers be erased entirely, or kept in the records of past trips?

**A.** Kept. A removed member is switched off, not deleted, and past trips still show them, because the club wants its trip history.

**Q41.** If only one place frees up and the first person waiting has a guest (so needs two), should they keep waiting while the next person who fits takes it, should everyone wait while the place is held until a second frees up, or should the member be offered the place without the guest?

**A.** They keep their turn and stay first in line, and the next person who needs only one place takes it. An empty seat is worse than a skipped turn.

**Q42.** If a member signs up with a guest when only one place is left, should both go on the waiting list together, should the member take the place while the guest waits, or should the booking be refused?

**A.** The member and the guest go on the waiting list together as one booking. A guest never holds a place or waits on their own.

**Q43.** In the last 24 hours, while people are waiting and a freed place is unclaimed, can someone not on the waiting list take it with an ordinary sign-up, or is it reserved for those waiting (even if none of them accepts, and until when)?

**A.** The offer stays open until the trip starts. If the place is still empty a set number of hours before the start, the trip's organisers are emailed; make that `empty_place_alert_hours` in the config, 6 unless changed. Whether someone not waiting can take it with an ordinary sign-up, I haven't thought about that. Your call.

**Q44.** Can a member who is already going or waiting add, remove or rename their guest later without losing their own place or position? If they add a guest when the trip is full, what happens to their place and how does the guest wait? And which call should do this?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full, it's refused with a plain message and their booking stays exactly as it was, because a guest never waits alone. Removing or renaming a guest I haven't thought about. Your call.

**Q45.** In the last 24 hours, if only one place is free, should a waiting member with a guest be offered it to come alone, or be left out of the offer and refused if they try to accept?

**A.** Everyone waiting gets the email in the last 24 hours, so they aren't left out of it. Whether a member with a guest can accept the one place alone, I haven't thought about that. Your call.

**Q46.** If a place is already free and unclaimed when the last 24 hours begin, or an organiser adds places (before or during those 24 hours), should the same rules apply as for a drop-out (automatic move-up before, first to accept during)?

**A.** Yes, the same rules. If an organiser raises the places with people waiting, they move up by the normal rules and get an email, and inside the last 24 hours it's first to accept.

**Q47.** Can organisers sign a member up to a full trip so that they go straight in, taking it over its places, or do they join the waiting list like anyone else?

**A.** I haven't thought about that. Your call.

**Q48.** What should `PATCH /trips/{id}` take for `contacts` (for example organisers' member ids or email addresses), what should a returned trip show, and may ordinary members see contacts' names, email addresses or phone numbers?

**A.** `contacts` is a list of the organisers' member ids. Phone numbers are for organisers only, so members never see those. The rest I haven't thought about. Your call.

**Q49.** Should members see other people's guests in the `going` list, and if so in what form (for example first name and initial, "guest of Mary O.", or just "+1")?

**A.** I haven't thought about that. Your call.

**Q50.** If someone gets a place after the reminder time has passed, should they be sent a reminder straight away or not at all? And if a trip's date moves after its reminder went out, should reminders be sent again?

**A.** Send them the reminder straight away, once. If a trip's date moves after the reminder went out, I haven't thought about that. Your call.

**Q51.** How long should an emailed login link stay valid, can it be used more than once, and how long should a member stay logged in afterwards?

**A.** Seven days, and it can be used more than once; once logged in they stay logged in for 90 days. Members open mail days late and click twice, and nothing here is worth stealing.

**Q52.** Should `GET /log` also record changes to places made by members' own actions and by automatic moves off the waiting list, so that an "I never dropped out" dispute can be checked?

**A.** What I need is anything an organiser does for someone else or to a trip, with who and when. Beyond that, your call.

**Q53.** How should a trip email show that replies go to the contacts: a `reply_to` list of addresses in each outbox file, some other format you have in mind, or may we choose?

**A.** A `reply_to` list of addresses in each mail file. They reply to emails, so a person must get it.

**Q54.** Where should `config.json` live (the repository root next to `server.py`, or inside `DATA_DIR`), and what key and format should the club contact use?

**A.** Inside `DATA_DIR`, as `DATA_DIR/config.json`. The club contact is the key `club_contact`, and it's just an email address.

**Q55.** What fields, format and order do you or the screen-builder expect for `GET /log` entries (for example `{"entries": [{"at", "who", "what", "trip_id", "member_id"}]}`), or may we choose?

**A.** Make it `{"log": [{"at", "by", "action", "member", "trip_id"}]}`, with `by` and `member` as email addresses. The order I haven't thought about. Your call.
