# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically, or be offered it and have to confirm (and if so, how long do they have)?

**A.** It goes to the first person waiting automatically, and they're emailed. That's fair and it's no work for the organiser.

**Q2.** If a place frees up close to the start, should the waiting list still move up automatically? If not, from what point should it stop, and what happens to the place?

**A.** No. In the last 24 hours, set by `late_window_hours` in the config, nobody is moved up. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before may never see the email, and then the seat goes empty.

**Q3.** Is there a cut-off for signing up or dropping out (e.g. some hours before the start), and what should happen to a late drop-out?

**A.** Nobody can sign up once the trip has started. A drop-out close to the start isn't a problem as such. The freed place goes by the late rule: everyone waiting is emailed and the first to accept gets it.

**Q4.** If someone drops out or leaves the waiting list and later rejoins, do they go to the back of the queue like anyone new, or can they get their old place back?

**A.** They go to the back like anyone else.

**Q5.** Is it strictly first come, first served, or should some people get priority (e.g. newcomers, those who missed out last time, or the trip leader)?

**A.** Strictly first come, first served. That's what's fair, and members can see where they stand.

**Q6.** Should organisers be able to override the normal rules, such as adding someone to a full trip or reordering the waiting list?

**A.** I haven't thought about that. Your call.

**Q7.** Do organisers or leaders going on a trip take up one of its places, and do they sign up like any other member?

**A.** I haven't thought about that. Your call.

**Q8.** Can organisers add or remove a particular member from a trip on their behalf (e.g. for members who phone in)?

**A.** Yes. An organiser can sign a member up or drop them out on their behalf, by putting `member_id` in the body, and the member is emailed. Some members phone. A member can't do this for someone else.

**Q9.** Besides title, start time and places, what should members see on screen and in emails (e.g. meeting point, description, difficulty, finish time, cost, leader and contact details)?

**A.** I haven't thought about that. Your call.

**Q10.** Do any trips run over more than one day, so that they need an end date as well as a start?

**A.** I haven't thought about that. Your call.

**Q11.** Can every organiser see, edit and cancel every trip and get its notices, or does each trip belong to a particular organiser or leader?

**A.** Any organiser can do anything on any trip. Each trip has `contacts`, a list of organisers that starts with whoever made it and can be changed with `PATCH /trips/{id}`, and replies go to all of them. If none are left, replies go to the `club_contact` in the config.

**Q12.** What time zone and date format should trip times use, including across clock changes, and does the club ever go to another time zone?

**A.** Every time is in the club's own time zone, set once as `timezone` in the config (`Europe/London` if absent), and written in 24-hour `HH:MM`. Everyone is in one place, so 9:00 must mean 9:00, clock changes or not.

**Q13.** If an organiser changes the number of places, what happens: when reduced below the number going, is someone moved to the waiting list or is the change refused, and when increased, are waiting people moved up automatically?

**A.** If it's cut below the number going, nobody is removed. The trip is over-full, takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself. If places are raised, people waiting move up by the normal rules and are emailed.

**Q14.** If a trip is moved to a new date or time, does everyone keep their place and waiting position, or must they confirm again?

**A.** I haven't thought about that. Your call.

**Q15.** Which trip changes should email people (title, start time, places, cancellation), and should those on the waiting list get them too?

**A.** A cancellation emails everyone signed up or waiting, and the trip stays in the list with `"cancelled": true`. A trip that vanishes makes people phone. I haven't thought about the other changes. Your call.

**Q16.** Can a cancelled trip be reinstated with its sign-ups and waiting list, or would an organiser create a new one?

**A.** I haven't thought about that. Your call.

**Q17.** Once a trip has started, passed or been cancelled, should it be locked, or do organisers still need to correct the list or details?

**A.** I haven't thought about that. Your call.

**Q18.** How long before a trip should the reminder be sent, and should it go only to those with a place or also to the waiting list?

**A.** One reminder, 2 days before at 09:00 club time, and only to people with a place. Those are `reminder_days` and `reminder_hour` in the config. Two days leaves time to fill a freed place before the 24-hour rule starts.

**Q19.** If someone gets a place after the reminder has gone, or the trip is then rescheduled, should a reminder be sent (again)?

**A.** If someone gets a place after the reminder time, they're sent the reminder at once, one time. I haven't thought about rescheduling. Your call.

**Q20.** Is there anything every reminder should say, such as the meeting point, what to bring, or how to drop out or who to contact?

**A.** It must say how to drop out. A freed place is only any use if someone tells us in time.

**Q21.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only for changes they didn't make?

**A.** I haven't thought about that. Your call.

**Q22.** Should members see their own trips and waiting-list positions, and be emailed when their position changes or only when they get a place?

**A.** Yes. A member sees their own state on the trip under `me`: going, waiting with their own `position`, offered, or none. They're emailed when they get a place. I haven't thought about emailing position changes. Your call.

**Q23.** Should organisers be emailed about anything, such as a late drop-out or a trip filling up?

**A.** I haven't thought about that. Your call.

**Q24.** Should organisers be sent the list of who's coming, with phone numbers, shortly before each trip?

**A.** I haven't thought about that. Your call.

**Q25.** Do organisers need to send their own message to everyone on a trip or its waiting list (e.g. a weather warning), or give a reason when cancelling or changing it?

**A.** I haven't thought about that. Your call.

**Q26.** Should members be emailed when a new trip opens for sign-up?

**A.** I haven't thought about that. Your call.

**Q27.** Should members be able to turn off any emails, such as reminders or new-trip announcements?

**A.** I haven't thought about that. Your call.

**Q28.** Can ordinary members see the names of others going on a trip, or only the number of places taken?

**A.** A member with a place sees the others going as first name and initial, in a `going` list like `{"name": "Mary O."}`. A member without a place sees only how many are going. Full names and phone numbers are for organisers only.

**Q29.** Is a phone number required for every member, and who besides organisers may see it (e.g. for arranging lifts)?

**A.** I haven't thought about whether it's required. Nobody but organisers sees phone numbers, because the committee doesn't want them getting around.

**Q30.** Do any members lack their own email address, share a family one, bring guests, or be under 18?

**A.** No sharing: every member has their own address, compared ignoring case and spaces, and a second member with the same address is refused. A member may bring one named guest per trip with `guest_name`, and the guest takes a place. I haven't thought about members with no email or under 18. Your call.

**Q31.** Is any payment, or extra information (e.g. needing a lift, emergency contact, medical notes), needed at sign-up?

**A.** I haven't thought about that. Your call.

**Q32.** Are some trips restricted, such as harder walks that need an organiser's approval to join?

**A.** I haven't thought about that. Your call.

**Q33.** Can a membership lapse or be suspended (e.g. unpaid subscription) so the person stays on file but cannot sign up?

**A.** I haven't thought about that. Your call.

**Q34.** When a member is removed, should they be taken off future trips (with waiting people moved up) and lose access immediately, and who should be told?

**A.** Yes. They're switched off, not deleted, so they can't log in, and their places on future trips are freed and passed on by the normal rules. Those who move up are emailed as usual. The removed member gets no mail.

**Q35.** When someone leaves, should their name, contact details and trip history be erased or kept (and for how long), and can they later be re-added with that history?

**A.** Kept, not erased: past trips still show them, because the club wants its trip history. I haven't thought about how long, or about re-adding them. Your call.

**Q36.** Do organisers need a record of who signed up, dropped out, was moved up or removed, and when, to settle disputes?

**A.** Yes. Anything an organiser does for someone else or to a trip is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q37.** Can members view and change their own name, phone and email, or must an organiser do it?

**A.** I haven't thought about that. Your call.

**Q38.** Can organisers edit members' details and give or remove the organiser role, including from the last or originally configured organiser?

**A.** I haven't thought about that. Your call.

**Q39.** Do organisers add all members (including loading your existing 200 from a spreadsheet), or can people ask to join or register themselves?

**A.** Organisers add the members with `POST /members`, and nobody registers themselves. The club knows its members, and open sign-up invites strangers on to trips.

**Q40.** If someone requests a login link for an email that isn't on the members list, should they get the same reply as a member, or be told they aren't recognised?

**A.** The same reply as a member. Otherwise anyone can find out who's in the club.

**Q41.** If the first person waiting has a guest (needs two places) and only one frees up, should it be held for them, go to the next person who fits, or be offered to the member without the guest? In the last 24 hours, can they accept it alone (dropping the guest), or must they wait for two places?

**A.** Before the last 24 hours, the place goes to the first waiting person who fits, so a single goes ahead of the pair. The pair stays first in line. If only member-plus-guest bookings are waiting, the place is offered to them one at a time in waiting order. Each has `claim_hours` (24 unless changed) to take it, and may take it without the guest. In the last 24 hours the first-to-accept rule takes over. I haven't thought about whether a pair can accept alone then. Your call.

**Q42.** In the last 24 hours, if a place is free while others are waiting and haven't accepted, can someone not on the waiting list take it by signing up, or must they join the list? If they join, are they emailed the offer at once and able to accept it like the others?

**A.** I haven't thought about that. Your call.

**Q43.** If a member signs up with a guest and only one place is free, do both wait, does the member go (with the guest left waiting or left off), or is the sign-up refused?

**A.** I haven't thought about that. Your call.

**Q44.** Can a member who is already going or waiting add, rename or remove their guest later without losing their own place or queue position? If they add one to a full trip, what happens to the guest, and how should the request look?

**A.** Adding a guest is a second `POST /trips/{id}/signup` with `guest_name`. On a full trip it's refused with a plain message and their booking stays as it was, because a guest never waits alone. I haven't thought about renaming or removing a guest. Your call.

**Q45.** If a place is already free with people waiting when the 24-hour window begins, or a trip is moved into or out of the window, should we simply apply whichever rule matches the current start time and email the waiting list about any free place?

**A.** Yes for the window starting. Once the trip is inside the last 24 hours, the first-to-accept rule takes over from any offer being held. I haven't thought about trips being moved. Your call.

**Q46.** Once a trip has started, should members be blocked from dropping out and accepting offers (including when an organiser does it for them), and can organisers still change who is on the list?

**A.** Yes for members. Dropping out after the start is refused with a plain message that the trip has started, and they still show as going. Offers stay open only until the start, and nobody joins part-way. I haven't thought about what organisers can do after the start. Your call.

**Q47.** How long should an emailed login link stay valid, should it work only once, and how long should a member stay logged in afterwards?

**A.** Seven days, and it can be used more than once. After that they stay logged in for 90 days. Members open mail days late and click twice, and nothing here is worth stealing.

**Q48.** Should the log also record members' own sign-ups, drop-outs and accepts, and automatic move-ups, so that "I never dropped out" disputes can be checked?

**A.** I've only decided that anything an organiser does for someone else or to a trip is recorded, with who and when. I haven't thought about the rest. Your call.

**Q49.** Is it right that "replies go to the contacts" means each outbox email file gets a `reply_to` list of their email addresses (or `club_contact` if there are none), and should every trip email carry it?

**A.** Yes. Each mail file carries `reply_to` as a list of the contacts' addresses, or `club_contact` if there are none. They reply to emails, and a person must get them.

**Q50.** In `PATCH /trips/{id}`, and when a trip is returned, does `contacts` contain organiser member ids, email addresses or something else, and is it shown when a trip is fetched?

**A.** `contacts` is a list of organiser member ids, set with `PATCH /trips/{id}`. I haven't thought about whether it's shown when a trip is fetched. Your call.

**Q51.** How should a guest appear in the `going` and `waiting` lists, for organisers and for other members: as a separate entry with the guest's name, or as a `guest_name` field on the member's entry?

**A.** For organisers, it's a `guest_name` field on the member's entry in the `going` and `waiting` lists. I haven't thought about how other members see it. Your call.

**Q52.** Where should the config (`timezone`, `late_window_hours`, `reminder_days`, `reminder_hour`, `club_contact`) live, in what format and with which key names (e.g. a `config.json` in `DATA_DIR` or the repository root), and is it read only at startup?

**A.** In `DATA_DIR/config.json`, read at start, and every key is optional: `club_name`, `timezone` (`Europe/London` if absent), `reminder_days` (2), `reminder_hour` (9), `late_window_hours` (24), `guest_limit` (1), `empty_place_alert_hours` (6), `claim_hours` (24) and `club_contact`. The numbers will be argued about at the next committee meeting.

**Q53.** What exact JSON shape should `me` have, for example `{"status": "waiting", "position": 2}` with statuses `going`, `waiting`, `offered` and `none`?

**A.** Yes, exactly that. `me` is `{"status": ...}` with `going`, `waiting`, `offered` or `none`, and `position` is there only when waiting.

**Q54.** What exact JSON should `GET /log` return, including field names for who did it, what was done, which member and trip, and when (e.g. `{"entries": [{"at", "by", "action", "trip_id", "member_id"}]}`), or may we choose it?

**A.** `GET /log` returns `{"log": [{"at", "by", "action", "member", "trip_id"}]}`, where `by` and `member` are email addresses.

**Q55.** In API replies, should `starts_at` stay in UTC as the contract sends it (with club-local `HH:MM` used only in emails), or be returned in club time?

**A.** Whatever a member sees or is mailed must be in club time, so 9:00 means 9:00. How the API carries it underneath is up to you.
