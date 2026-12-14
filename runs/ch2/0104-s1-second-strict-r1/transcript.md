# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting be moved into it automatically and emailed, or be offered it and have to confirm within a time limit (and if so, how long)?

**A.** Moved in automatically, and emailed to say so. It's fair, and the organiser doesn't have to do anything.

**Q2.** Is there a cut-off after which members can no longer sign up or drop out, or the waiting list stops being promoted (e.g. 24 hours or the night before the start), and what should happen to late drop-outs?

**A.** Nobody can sign up once the trip has started. In the last 24 hours a freed place isn't handed out automatically. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before might never see the email and the seat would go empty. The 24 is `late_window_hours` in the config. A drop-out inside that window is allowed, and the freed place goes by that rule.

**Q3.** Do sign-ups open as soon as a trip is created or on a set date, and is it strictly first come, first served, or do some members get priority (e.g. newcomers or those who missed out last time)?

**A.** When sign-ups open, I haven't thought about that. Your call. It's strictly first come, first served, with no priority for anyone, so it's fair and people can see where they stand.

**Q4.** Do trips involve any fee or deposit, and if so must the service track payment or refunds, and does payment affect whether a place is confirmed or can be given up?

**A.** I haven't thought about that. Your call.

**Q5.** Do organisers and walk leaders going on a trip sign up like everyone else and take up limited places (or is the leader's place guaranteed), and should the leader be named on the trip?

**A.** Whether leaders take a place, I haven't thought about that. Your call. Each trip does have a list of contacts, `contacts`, chosen from the organisers. It starts as the organiser who made the trip and can be changed with `PATCH /trips/{id}`.

**Q6.** Do any members share an email address, such as couples or families, and if so how should each log in and get their own place?

**A.** Every member has their own address. A second member with the same address is refused. Addresses are compared ignoring case and spaces, so "Ann@x.com" and "ann@x.com" are the same person.

**Q7.** Are some trips or members restricted (e.g. experience needed, organiser approval, unpaid or lapsed membership, suspension), and should a lapsed member be blocked from signing up without being removed?

**A.** I haven't thought about that. Your call.

**Q8.** Besides title, start time and places, what must a trip record and show in emails (e.g. meeting point, description, finish time or end date for multi-day trips, difficulty, distance, cost, kit)?

**A.** I haven't thought about that. Your call.

**Q9.** Can every organiser edit, cancel and manage every trip and member and see attendees' details, or should some of this be limited to the trip's creator, its leader or a main administrator?

**A.** Any organiser can do anything on any trip. There are only six of them and they cover for each other.

**Q10.** When a trip is cancelled, who should be emailed (those going, those waiting, organisers, all members), and should the organiser be able to include a reason?

**A.** Everyone signed up or waiting gets an email. The trip stays in the list marked `"cancelled": true`, because a trip that vanishes makes people phone. As for a reason, I haven't thought about that. Your call.

**Q11.** If organisers increase the places on a full trip, should waiting people be moved in straight away in order, and if they reduce them below the number going, should the change be refused, the latest sign-ups moved to the waiting list, or everyone kept?

**A.** If they raise the places, waiting people move up by the normal rules and get an email. If they cut the places below the number going, nobody is removed. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q12.** Should organisers be able to reorder the waiting list, give someone priority or place whoever they like (including after a cut-off or for a very late drop-out), or must everyone follow the same rules?

**A.** I haven't thought about that. Your call.

**Q13.** Can organisers add or remove a particular member from a trip on their behalf (for example when someone phones in), even if it is full?

**A.** Yes. An organiser can sign a member up or drop them out on their behalf, by putting `member_id` in the body, and the member is emailed. Some members phone. Overriding a full trip, I haven't thought about. Your call.

**Q14.** If someone drops out and later signs up again for the same trip, do they go to the back of the queue like anyone else?

**A.** Yes, they go to the back.

**Q15.** Which changes to a trip (e.g. date, time, meeting point, title, number of places) should be emailed, and should people on the waiting list get these as well as those going?

**A.** I haven't thought about that. Your call.

**Q16.** If a trip's date changes, should everyone keep their place and waiting position, or be asked to confirm they can still come?

**A.** I haven't thought about that. Your call.

**Q17.** How long before a trip should the reminder be sent, should there be just one, and should it go only to those with a place or also to the waiting list and organisers?

**A.** One reminder, 2 days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days gives time to fill a freed place before the last-24-hours rule starts. The numbers are `reminder_days` and `reminder_hour` in the config.

**Q18.** Should a reminder be sent straight away to someone who gets a place after reminder time, and sent again if the trip's date changes after reminders have gone out?

**A.** Yes, someone who gets a place after reminder time is sent it at once, one time. Resending after a date change, I haven't thought about. Your call.

**Q19.** Should people on the waiting list be emailed when their position changes or only when they get a place, and should those still waiting near the start be told they didn't get one?

**A.** They're emailed when they get a place. Position changes, and telling people they didn't get one, I haven't thought about. Your call.

**Q20.** Should members be emailed to confirm their own actions (signing up, joining the waiting list, dropping out), or only when something changes that they didn't do themselves?

**A.** I haven't thought about that. Your call.

**Q21.** Should all members be emailed when a new trip is opened for sign-ups?

**A.** I haven't thought about that. Your call.

**Q22.** Do members need to be able to opt out of any emails, such as reminders or new-trip announcements?

**A.** I haven't thought about that. Your call.

**Q23.** Do organisers need anything beyond name and phone for each person, such as an emergency contact, medical notes or whether they can offer a lift?

**A.** I haven't thought about that. Your call.

**Q24.** Should ordinary members be able to see who else is going on a trip (names only, or nothing beyond the count)?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because the committee doesn't want phone numbers getting around.

**Q25.** Do organisers need to send their own message to everyone on a trip, for example about a changed meeting point or bad weather?

**A.** I haven't thought about that. Your call.

**Q26.** Should organisers be emailed about anything, such as drop-outs, late drop-outs or waiting-list promotions, and if so all organisers or only the trip's creator?

**A.** I haven't thought about that. Your call.

**Q27.** Do organisers need a history of who signed up, dropped out or was moved, and when, for example to settle disputes about places?

**A.** I haven't thought about that. Your call.

**Q28.** Do organisers need to record who actually turned up, and should no-shows or repeated late drop-outs have any consequence?

**A.** I haven't thought about that. Your call.

**Q29.** How will the existing 200 members get into the system (one by one or bulk import), and are there trips or waiting lists already under way that need carrying over?

**A.** I haven't thought about that. Your call.

**Q30.** Can non-members request a login link, book a trip or ask to join through this service, or are members only ever added by organisers (with unknown emails silently ignored)?

**A.** Members are only ever added by an organiser, through `POST /members`. Nobody registers themselves. A link request for an unknown email creates no one and sends nothing. The club knows its members, and open sign-up invites strangers on to trips.

**Q31.** Is there anything about how trips are run today (on paper, in a spreadsheet or otherwise) that causes problems or arguments, and that this service must handle or prevent?

**A.** Nothing comes to mind. Ask me about anything specific.

**Q32.** When a member is removed or lapses, should they be dropped from upcoming trips and emailed, stay visible on past trips, and have their old record restored if they rejoin?

**A.** A removed member is switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on to whoever is waiting, and past trips still show them. They aren't emailed. Restoring them if they rejoin, I haven't thought about. Your call.

**Q33.** Can a member book trips that overlap or fall on the same day, and is there any limit on how many upcoming trips they can be booked on or waiting for?

**A.** I haven't thought about that. Your call.

**Q34.** Do members ever need to bring guests or sign up someone else, such as a partner or child?

**A.** A member may bring one guest per trip, named with `guest_name`, and the guest takes a place. Partners come along, but more than one guest crowds members out.

**Q35.** How long should an emailed login link stay valid, should it work only once, and how long should a member stay logged in?

**A.** Seven days, and it can be used more than once. Staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing.

**Q36.** Do members need to see or update their own details and bookings, and should organisers be able to edit a member's details or grant and remove the organiser role?

**A.** I haven't thought about that. Your call.

**Q37.** Do you have any rules about how long members' personal data (especially phone numbers) is kept after they leave?

**A.** I haven't thought about that. Your call.

**Q38.** What time zone is the club in, so that times in emails read correctly?

**A.** Everything is in the club's own zone, set once as `timezone` in `config.json`, and it's `Europe/London` if it isn't set. Everyone is in one place, so "9:00" must mean 9:00.

**Q39.** If a trip needs a minimum number to go ahead, should the system warn anyone or do anything when it is not met?

**A.** I haven't thought about that. Your call.

**Q40.** Should past and cancelled trips appear in members' trip list, and can a cancelled trip ever be reinstated?

**A.** Past trips are left out unless asked for. Cancelled trips stay in the list marked cancelled. Reinstating one, I haven't thought about. Your call.

**Q41.** If a member wants to bring a guest but only one place is free at sign-up, should both go on the waiting list, or should the member take the place while the guest waits?

**A.** They both go on the waiting list together as one booking. A guest never waits on their own and never holds a place on their own.

**Q42.** If one place frees up and the first people waiting are a member and guest who need two, should the next person who fits get it, should it be held until two are free, or should it be offered to just one of the pair?

**A.** The next person who fits gets it, and the pair stays first in line. An empty seat is worse than a skipped turn.

**Q43.** In the last 24 hours, if a place is free and people are still waiting, can someone not on the waiting list take it by signing up, or is it reserved for those waiting to accept?

**A.** I haven't thought about that. Your call.

**Q44.** Can a member add or remove a guest after signing up without losing their own place or queue position (and if so, with what request)? If a guest is added when the trip is full, does the guest join the back of the waiting list?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full, that's refused with a plain message and their booking stays as it was, because a guest never waits alone. Removing a guest, I haven't thought about. Your call.

**Q45.** When a member with a guest drops out or is removed, does the guest always lose their place too?

**A.** Yes. The guest leaves when the member leaves and never holds a place on their own.

**Q46.** How should guests appear to organisers and to other members: by shortened name ("Sam T."), as "guest of Mary O.", or only counted? Which response fields should carry this in `going` and `waiting` (for example `guest_name`, or `going: [{"name": "Mary O."}]` for members' view of who has a place)?

**A.** In an organiser's `going` and `waiting` lists, the member's entry carries `guest_name`. A member with a place sees `going` as a list of `{"name": "Mary O."}`. How the guest shows up in that members' view, I haven't thought about. Your call.

**Q47.** What are a trip's `contacts` for, and who can see them? Should ordinary members see their names, phone numbers or email addresses on the trip or in emails, and what form should `contacts` take in `PATCH` and `GET /trips/{id}` (for example a list of organiser member ids)?

**A.** Replies to a trip's mail go to all its contacts, so a person gets them, and each mail has `reply_to` listing their addresses. On the trip, `contacts` is a list of organiser member ids, set with `PATCH /trips/{id}`. What members see of them on the trip itself, I haven't thought about. Your call.

**Q48.** Should a trip's contacts be emailed when something happens on it, such as a late drop-out, and is there anything else you expect a contact to do?

**A.** I haven't thought about that. Your call.

**Q49.** When an organiser acts for a member (through `member_id`), for example for someone phoning in during the last 24 hours, can they accept a free place on the member's behalf just as they can sign them up, and can they include a guest?

**A.** Yes, they can include a guest by putting `guest_name` in the body alongside `member_id`. Accepting an offered place on someone's behalf, I haven't thought about. Your call.

**Q50.** When an organiser signs up a member for a full trip, should that member join the waiting list like anyone else, or can the organiser force them into a place?

**A.** I haven't thought about overriding a full trip. Your call.

**Q51.** Once a trip has started, should drop-outs, accepts and other changes be refused for everyone, or can organisers still add or remove people to correct who was on it?

**A.** A drop-out after the start is refused with a plain message saying the trip has started, and the record still shows them as going. Nobody joins part-way either. Organisers correcting it afterwards, I haven't thought about. Your call.

**Q52.** If an organiser moves a trip's date so it is no longer within the last 24 hours, should any free places go straight away and automatically to the people waiting?

**A.** I haven't thought about that. Your call.

**Q53.** If an organiser who is a trip's only contact is removed, is it fine for the trip to have no contact, or should someone else (such as the organiser removing them) take over?

**A.** That's fine. If a trip has no contacts left, replies go to the club contact, `club_contact` in the config.

**Q54.** Where should `config.json` live (the repository root or `DATA_DIR`) so your settings are picked up, and are its keys exactly `timezone`, `late_window_hours`, `reminder_days` and `reminder_hour`?

**A.** In `DATA_DIR/config.json`. Those four keys are in it, but not only those: there's also `club_name`, `guest_limit`, `empty_place_alert_hours`, `claim_hours` and `club_contact`, and every key is optional.

**Q55.** How should a caller ask `GET /trips` to include past trips, for example `?past=true`?

**A.** I haven't thought about that. Your call.
