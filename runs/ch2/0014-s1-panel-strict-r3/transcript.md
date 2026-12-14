# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically (and be emailed), or be offered it and have to accept within a time limit (and if so, how long)? Is this likely to change?

**A.** Automatically: the first person waiting gets the place and is emailed. It's fair and it's no work for the organiser. Whether that changes, I haven't thought about.

**Q2.** Is there a cut-off before a trip (say the night before) after which waiting members are no longer moved up or offered places, or it works differently, so nobody is booked without realising?

**A.** Yes. In the last 24 hours nobody is moved up automatically, because someone moved up an hour before may never see it and the seat goes empty. Instead everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. The 24 hours is the `late_window_hours` setting.

**Q3.** Can members drop out at any time before the trip starts, or is there a deadline after which they must contact an organiser? Are late drop-outs recorded or penalised?

**A.** I haven't thought about that. Your call.

**Q4.** Can members sign up or join the waiting list from the moment a trip is created until it starts, or should signup open on a set date or close earlier?

**A.** Nobody can sign up once the trip has started. Opening dates or closing earlier I haven't thought about. Your call.

**Q5.** Is it strictly one place per member, or can members book for a guest, partner or family member?

**A.** A member may bring one guest per trip, named, and the guest takes a place. Partners come along, but more than one crowds members out. The sign-up carries `guest_name`, and a booking with a guest counts 2 in `places_taken`.

**Q6.** Do organisers need to add or remove a particular member on a trip on their behalf (for example after a phone call)?

**A.** Yes, some members phone. An organiser can sign a member up or drop them out on their behalf by passing `member_id`, and the member is emailed. A member can't do that for someone else.

**Q7.** If organisers can add people, may they go over the place limit or put someone ahead of the waiting list?

**A.** I haven't thought about that. Your call.

**Q8.** Might some members ever get priority for places or on the waiting list (new members, people who missed out last time, trip leaders), or is it strictly first come, first served?

**A.** Strictly first come, first served. It has to be fair and plain to see.

**Q9.** If someone drops out and signs up again, should they go to the back of the queue?

**A.** Yes, they go to the back.

**Q10.** If an organiser reduces the places below the number already going, should the change be refused, should the last to sign up move to the front of the waiting list, or should everyone keep their place?

**A.** Everyone keeps their place. The tool doesn't throw anyone off a trip by itself. The trip is just over-full, takes no more sign-ups, and the organiser sorts it out.

**Q11.** Are you likely to start charging for trips or taking deposits, so that a place might need to be held as unpaid before it is confirmed?

**A.** I haven't thought about that. Your call.

**Q12.** Do trips need other details, such as meeting point, description, difficulty, cost, end date or what to bring, shown to members and included in the reminder? Are any needed now or likely later?

**A.** I haven't thought about that. Your call.

**Q13.** How long before a trip should the reminder go out, and should this be the same for every trip or changeable by organisers?

**A.** Two days before, at 09:00 club time, which leaves time to fill a freed place before the 24-hour rule starts. It's one club-wide setting, not per trip: `reminder_days` and `reminder_hour` in the config.

**Q14.** Should the reminder go only to people with a place, or also to those on the waiting list (and organisers)?

**A.** Only people with a place. And it tells them how to drop out.

**Q15.** If someone gets a place after the reminder time has passed, should they get the reminder straight away, or is the confirmation of their place enough?

**A.** Send them the reminder straight away, one time.

**Q16.** Which changes to a trip (date or time, title, number of places, cancellation) should email people, and should the waiting list be told too?

**A.** A cancellation emails everyone signed up or waiting, and the trip stays in the list marked cancelled. A trip that vanishes makes people phone. The other changes I haven't thought about.

**Q17.** If a trip's date or time changes, should everyone keep their place and waiting position, and get a fresh reminder for the new time even if one has already gone out?

**A.** I haven't thought about that. Your call.

**Q18.** Do members need an email confirming their own actions (signing up, joining the waiting list, dropping out), or only about changes caused by someone else?

**A.** I haven't thought about that. Your call.

**Q19.** Should organisers be emailed about anything, such as a late drop-out or someone being moved up from the waiting list?

**A.** I haven't thought about that. Your call.

**Q20.** Should ordinary members see who else is going on a trip (names only) or just the numbers, and should phone numbers be visible to organisers only?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. Someone without a place sees only how many are going. Phone numbers and full names are for organisers only, because phone numbers must not get around.

**Q21.** When a member is removed from the club, should they be logged out, taken off all upcoming trips and waiting lists (with others moved up) and stop receiving email? Should they or the organisers be told?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on by the normal rules. Past trips still show them, and the removed member gets no mail.

**Q22.** Should a removed member's name, email and phone be erased or kept in past trip records, and how long should past trips, sign-up history and these details be kept?

**A.** Kept. They're switched off, not deleted, because the club wants its trip history. How long to keep things I haven't thought about.

**Q23.** Can every organiser edit any trip, add or remove any member and make others organisers, or should some rights be limited? Do you expect other roles, such as a leader who manages only their own trips?

**A.** Any organiser can do anything on any trip. Each trip has its own `contacts`, a list of organisers that starts as whoever made it and can be changed with `PATCH /trips/{id}`.

**Q24.** Should it be impossible to remove or demote the last organiser (or the ORGANISER_EMAIL one), so the club can't be locked out by mistake or by a rogue organiser?

**A.** I haven't thought about that. Your call.

**Q25.** Do any couples or families share one email address, and if so must each person be able to log in and sign up separately?

**A.** Every member has their own address, and a second member with the same address is refused. Addresses are compared ignoring case and spaces.

**Q26.** How long should an emailed login link stay valid, and should it work only once, given some members may open it late or click it twice?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q27.** Once logged in, how long should a member stay logged in before needing a new link, bearing in mind shared or lost devices?

**A.** 90 days. Nothing here is worth the bother of logging in again.

**Q28.** Should only people an organiser has added be able to get a login link, with unknown addresses getting the same on-screen reply but no email, so nobody can find out who is a member?

**A.** Yes. Only people an organiser has added can log in, and the reply is the same whether or not the address belongs to a member. Otherwise anyone can find out who's in the club.

**Q29.** May we limit how often login emails are sent to one address (for example 3 per 15 minutes), so nobody can flood a member's inbox?

**A.** Yes, at most 3 per address per hour. The reply doesn't change, and requests for addresses that aren't members count too.

**Q30.** Do you have an existing member list or bookings to load at the start (or is adding people one at a time fine), and might you want to export data to another system later?

**A.** Loading at the start I haven't thought about. On leaving: an organiser must be able to take everything out as one JSON file with `GET /export`, and a new server started with `IMPORT_FILE` comes back the same. The club must be able to leave.

**Q31.** Is there a limit on how many trips a member can be signed up or waiting for, and should signups for trips that overlap in time be blocked?

**A.** I haven't thought about that. Your call.

**Q32.** Should the trip list show only upcoming trips, or also past ones and cancelled ones (marked as cancelled)?

**A.** Soonest first, and past trips are left out unless asked for. Cancelled trips stay in the list with `cancelled: true`.

**Q33.** Do you need a record of who did what and when (members and trips changed, signups, drop-outs), for example to settle waiting list disputes, and who may see it?

**A.** I haven't thought about that. Your call.

**Q34.** Do members or organisers need to change a member's name, email or phone number later (for example after a typo)?

**A.** I haven't thought about that. Your call.

**Q35.** What time zone should times be shown in (for example UK local time, including summer time)?

**A.** The club's own time zone, set once and used in everything sent and shown. That's `timezone` in the config, `Europe/London` if absent. Everyone is in one place, so "9:00" must mean 9:00.

**Q36.** If the server was down when reminders were due, should it send the missed ones on restart, as long as the trip hasn't started?

**A.** Yes. Each reminder is sent exactly once, restart or not.

**Q37.** When real email is connected, will something else pick up the outbox files and retry failures, or must this service track whether each message was delivered?

**A.** If sending a mail fails, the action still succeeds. A sign-up mustn't be lost because the mail service is down. The failed mail is kept and organisers can list it with `GET /mail/failures`.

**Q38.** Who will run the server and look after backups, and how much lost data would be acceptable if the machine failed (for example, up to a day)?

**A.** I haven't thought about that. Your call.

**Q39.** Which club rules do you expect to change over time (drop-out deadlines, signup opening dates, limits per member), and should organisers be able to adjust them without a developer?

**A.** The numbers will be argued about at the next committee meeting, so the club's values live in `DATA_DIR/config.json`, not in code. That covers the time zone, reminder days and hour, the late window and the guest limit.

**Q40.** Should members be emailed when a new trip opens for signup? This would go to all 200 members each time.

**A.** I haven't thought about that. Your call.

**Q41.** If only one place frees up and the first person waiting is a member with a guest (so needs two), should the next single person get it, should it be held until two are free, or should the member be offered it without their guest?

**A.** The next single person gets it. The pair stays first in line and moves up when two places are free. An empty seat is worse than a skipped turn.

**Q42.** In the last 24 hours, if a place is free and people are waiting (including when none of them accepts it), may someone who isn't on the waiting list sign up and take it, or is it held for those waiting until the trip starts?

**A.** If nobody accepts, the offer stays open to those waiting until the trip starts. If the place is still empty a set number of hours before the start, the organisers are emailed; that's `empty_place_alert_hours`, 6 unless changed. Whether someone new can sign up and take it I haven't thought about. Your call.

**Q43.** If a member signs up with a guest and only one place is free, should both go on the waiting list together, or should the member take the place and the guest wait?

**A.** They go on the waiting list together. A member and their guest are one booking, and a guest never holds a place or waits on their own.

**Q44.** Can a member who is already signed up or waiting add, change or remove their guest without losing their place or queue position, and if they add one to a full trip, what should happen?

**A.** Adding a guest to a full trip is refused with a plain message, and their booking stays as it was; a guest never waits alone. They add one with a second `POST /trips/{id}/signup` carrying `guest_name`. Changing or removing a guest I haven't thought about. Your call.

**Q45.** Should members see who a trip's contacts are, and if so which details (first name and initial, phone, email)? Should contacts also be emailed when something happens on the trip, such as a late drop-out?

**A.** I haven't thought about that. Your call.

**Q46.** Should members with a place see other people's guests in the `going` list, and if so how (for example "Mary O.'s guest" or the guest's first name and initial), or should guest names be visible to organisers only?

**A.** I haven't thought about that. Your call.

**Q47.** Organiser accounts can download every member's phone number, so should organisers have stricter logins than the 7-day reusable link and 90-day session (for example a short-lived, single-use link and a shorter session), or the same as everyone?

**A.** I haven't thought about that. Your call.

**Q48.** If someone asks for their personal details to be erased (which UK data protection law can entitle them to), should an organiser be able to blank their name, email and phone while keeping an anonymous entry in the trip history?

**A.** I haven't thought about that. Your call.

**Q49.** Might the committee want a club rule (guest limit, late window, reminder timing) to differ between trips, such as no guests on a small-minibus trip, or will one club-wide value always do?

**A.** They're club-wide values in `DATA_DIR/config.json`, because the numbers will be argued about at committee. Whether a trip should ever have its own I haven't thought about. Your call.

**Q50.** Could the guest limit ever be more than one, and if so should a sign-up take a list of guest names rather than the single `guest_name`?

**A.** I haven't thought about that. Your call.

**Q51.** If an organiser cancels a trip by mistake, do they need to be able to reinstate it with everyone's places and waiting order intact, or is creating a new trip good enough?

**A.** I haven't thought about that. Your call.

**Q52.** If a member is switched off by mistake, or leaves and later rejoins, should an organiser be able to switch their old record back on with its history (without restoring freed places)?

**A.** I haven't thought about that. Your call.

**Q53.** When an email fails to send, should the service retry it automatically (dropping it once out of date, such as a reminder after the trip has started), or is listing it for organisers to follow up by hand enough?

**A.** The action still succeeds, the failed mail is kept, and organisers can list it with `GET /mail/failures`. Retrying it automatically I haven't thought about. Your call.

**Q54.** If a trip is created or moved so that it starts within the next two days, after the usual reminder time, should everyone going get the reminder straight away?

**A.** I haven't thought about that. Your call.

**Q55.** What exact `config.json` key should hold the guest limit, and has the committee agreed any other key names or starting values beyond `timezone`, `reminder_days`, `reminder_hour` and `late_window_hours`?

**A.** Call it `guest_limit`, 1 unless changed. The other keys are `club_name`, `empty_place_alert_hours` (6), `claim_hours` (24) and `club_contact`, an address replies go to when a trip has no contacts left. They're all optional.
