# Questions put to the client, and the client's answers

**Q1.** What goes wrong today with sign-ups that you most want this to fix (no-shows, unfairness over places, organiser admin, people missing changes), and how would you judge after a few trips that it worked?

**A.** The worst thing is an empty seat on a full trip. Next worst is someone who thinks they're going and was never told otherwise. If after a few trips no seat has gone empty and nobody has been stranded, it worked. Ask me about specifics.

**Q2.** When a place frees up on a full trip, should the first person waiting get it automatically and be emailed, or be offered it and have to accept within a time limit (and if so, how long, before it passes to the next person)?

**A.** The first person waiting gets it automatically and is emailed. It's fair, and it's no work for the organiser.

**Q3.** Is there a cut-off after which members can no longer sign up or drop out (for example the day before, or when the trip starts), and what should happen to someone who drops out late or doesn't turn up?

**A.** Nobody can sign up once the trip has started, and dropping out after the start is refused too, with a plain message saying the trip has started. They stay on the record as going. I haven't thought about penalties for late drop-outs or no-shows. Your call.

**Q4.** Close to the start of a trip, should the waiting list still move people up automatically, given they may not see the email in time, and if not, how close to the start should it stop?

**A.** No. In the last 24 hours a freed place isn't given automatically. Everyone waiting is emailed, and the first to accept gets it with `POST /trips/{id}/accept`. Someone moved up an hour before may never see the email, and the seat goes empty. The 24 hours is `late_window_hours` in the config.

**Q5.** If an organiser reduces the number of places below the number already going, should the change be refused, should the latest sign-ups move to the front of the waiting list (and be emailed), or should everyone keep their place? And if places are added, should people move up from the waiting list immediately and in order?

**A.** Everyone keeps their place, because the tool doesn't throw anyone off a trip by itself. The trip is just over-full, takes no more sign-ups, and the organiser sorts it out. If places are added, people waiting move up straight away by the normal rules and get an email.

**Q6.** Can organisers add or remove a particular person on a trip on their behalf (for example someone who phones in), should that person be emailed, and may an organiser go over the limit or move someone up the waiting list?

**A.** Yes. An organiser can sign a member up or drop them out on their behalf by sending `member_id`, and the member is emailed, because some members phone. I haven't thought about going over the limit or jumping someone up the waiting list. Your call.

**Q7.** Can members bring guests or sign up someone else (partner, child), taking more than one place, or is it always one place per member for themselves?

**A.** A member may bring one guest per trip. The guest is named with `guest_name` and takes a place. Partners come along, but more than one guest would crowd members out.

**Q8.** Do any members share an email address (couples or families, for instance) who each need to book their own place, bearing in mind that anyone with that inbox could act as either of them?

**A.** Every member has their own address. A second member with the same address is refused.

**Q9.** Is it strictly first come, first served, or do some members get priority? And should sign-ups open as soon as a trip is created, or on a set date so everyone gets a fair chance?

**A.** Strictly first come, first served, and a member can see where they stand. I haven't thought about when sign-ups open. Your call.

**Q10.** If someone drops out and then signs up again (perhaps after dropping out by mistake), do they go to the back of the queue, or can their old place be restored?

**A.** They go to the back. First come, first served.

**Q11.** Can ordinary members see who else is going or waiting, or only the number of places taken? Who may see names and phone numbers: only organisers, or also others such as a walk leader who isn't an organiser?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because the committee doesn't want phone numbers getting around. I haven't thought about a walk leader who isn't an organiser. Your call.

**Q12.** Which events should email a member (signing up, joining the waiting list, getting a place, dropping out, a change of date, time, title or places, cancellation), and should people on the waiting list be told about trip changes and cancellations too?

**A.** If a trip is cancelled, everyone signed up or waiting gets an email, and the trip stays in the list marked `cancelled: true`. A trip that just vanishes makes people phone. Ask me about specifics.

**Q13.** How long before a trip should the reminder go out, is one reminder enough, and should people on the waiting list get anything at that point?

**A.** One reminder, 2 days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days leaves time to fill a freed place before the 24-hour rule starts. The days and hour are `reminder_days` and `reminder_hour` in the config.

**Q14.** If someone gets a place after the reminder has already gone, or the trip's date is moved after it, should they get a reminder straight away or again for the new date?

**A.** If they get a place after the reminder time has passed, the reminder goes to them straight away, once. I haven't thought about a trip being moved after the reminder. Your call.

**Q15.** Should organisers be emailed when someone drops out (especially at short notice), moves up, or a trip becomes full, and if so which organisers?

**A.** I haven't thought about that. Your call.

**Q16.** What do members need to know about a trip beyond title, date, start time and places (meeting point, distance or difficulty, cost, description, what to bring), and does any of it affect who may sign up?

**A.** I haven't thought about that. Your call.

**Q17.** Should anything limit who can sign up or how much, such as unpaid subscriptions, a cap on upcoming trips, two trips at the same time, or a maximum waiting list length?

**A.** I haven't thought about that. Your call.

**Q18.** When a member is removed from the club (left or banned), should they be logged out at once, have their login links voided, be taken off all upcoming trips and waiting lists so others move up, and be emailed about it?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on to the people waiting, and past trips still show them. They don't get an email about it.

**Q19.** Once a trip has started, should sign-ups, drop-outs and organiser edits all be refused, so records of who attended can't be altered?

**A.** Sign-ups and drop-outs are refused once it's started, with a plain message, and the record still shows who was going. I haven't thought about organiser edits after the start. Your call.

**Q20.** Is cancelling a trip permanent, or might an organiser need to reinstate it with the same sign-ups?

**A.** I haven't thought about that. Your call.

**Q21.** Does each trip have a particular leader who alone manages it and hears about drop-outs, or is it acceptable that any organiser has full power over all trips and members?

**A.** Any organiser can do anything on any trip. Each trip has `contacts`, a list of organisers set with `PATCH /trips/{id}`, which starts as the organiser who made the trip. Replies go to all of them. If none are left, replies go to the `club_contact` in the config.

**Q22.** Does an organiser who goes on a trip sign up like any other member and take up one of the places?

**A.** I haven't thought about that. Your call.

**Q23.** If someone asks for a login link for an email that isn't a member's, should we send nothing and give the same reply (so nobody can discover who is in the club), with no self-registration, or send a note telling them to contact an organiser?

**A.** Send nothing and give exactly the same reply, so nobody can find out who's in the club. Nobody registers themselves: only people an organiser has added can log in.

**Q24.** How long should an emailed login link stay usable and should it work only once (suggested: 15 minutes, single use), and how long should a member then stay logged in (suggested: 30 days)? Bear in mind members may open a link late, click it twice or use another device.

**A.** The link works for 7 days and can be used more than once, and staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing.

**Q25.** How will your existing 200 members get into the system: will organisers add them one at a time, or do you need a bulk import from a list you already have?

**A.** I haven't thought about that. Your call.

**Q26.** When an organiser adds a new member, should that person get a welcome email with a way to log in?

**A.** I haven't thought about that. Your call.

**Q27.** Should members be able to update their own name, phone or email, or only organisers, and how is a mistyped email corrected?

**A.** I haven't thought about that. Your call.

**Q28.** Can any organiser make an existing member an organiser or remove that role, and must there always be at least one (or should the first organiser be protected) so a mistake or hijacked account can't lock the club out?

**A.** I haven't thought about that. Your call.

**Q29.** Should the trip list include past and cancelled trips or only upcoming ones, and should it show each member their own status (going, or waiting and at what position)?

**A.** Trips are listed soonest first, and past trips are left out unless asked for. Cancelled trips stay in, marked `cancelled: true`. A member sees their own state in `me` (going, waiting with their `position`, offered, or none), but not how long the waiting list is.

**Q30.** What time zone and date wording should the site and emails use for trip times (for example UK local time)?

**A.** Everything uses the club's own time zone, set once as `timezone` in the config, with `Europe/London` if it isn't set. Times are written as 24-hour HH:MM. Everyone is in one place, so "9:00" must mean 9:00.

**Q31.** What do members and organisers call these things, for example "trip" or "walk", "organiser" or "leader", "waiting list" or "reserve list", "drop out" or "cancel"?

**A.** I haven't thought about that. Your call.

**Q32.** Do members pay for trips, and does anything about payment need to be tracked in the first version?

**A.** I haven't thought about that. Your call.

**Q33.** Do you collect or plan to collect anything more sensitive than name, email and phone, such as emergency contacts or medical notes?

**A.** I haven't thought about that. Your call.

**Q34.** When a member is removed, should their name, phone and email be erased or kept in club records and past trips, and how long should attendee lists for past or cancelled trips be kept?

**A.** They're kept, switched off rather than deleted, and past trips still show them, because the club wants its trip history. I haven't thought about how long to keep the lists. Your call.

**Q35.** If someone who left or was removed is added again with the same email, should they come back as the same member with their old history, or as a new one?

**A.** I haven't thought about that. Your call.

**Q36.** Do organisers need a record of who did what and when (members added or removed, trips changed or cancelled, drop-outs) to settle disputes or investigate misuse?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q37.** Should repeated login-link requests for one address be limited so nobody can flood a member's inbox (for example 3 per 15 minutes)?

**A.** Yes, at most 3 links per address per hour, counting addresses that aren't members too. The reply stays the same either way.

**Q38.** If a reminder can't be sent properly, what would you prefer: should one missed while the server was down be sent late if the trip hasn't started, and if we can't tell whether an email went out, is it worse to get it twice or not at all?

**A.** Each reminder goes out exactly once, even if the server restarts or the clock jumps past the reminder time.

**Q39.** Should email addresses be treated as the same regardless of capital letters and surrounding spaces?

**A.** Yes. Addresses are compared ignoring capitals and spaces.

**Q40.** A member with a guest needs two places. If only one is free, whether at sign-up or when the waiting list moves up, should they take that one and wait for the other, keep waiting for two while the next person who fits goes ahead, keep waiting for two with the place held (holding up everyone behind), or something else?

**A.** They keep waiting for two, and anyone behind them who needs only one place goes ahead and takes it. They stay first in line for when two are free. An empty seat is worse than a skipped turn.

**Q41.** In the last 24 hours, when a freed place has been offered to the waiting list and nobody has accepted it yet, can a member who isn't on the list take it with an ordinary sign-up, or is it held for those waiting (and if so, until when, for example the trip start)? Should anyone who joins the list after the offer went out also be offered it and be able to accept straight away?

**A.** The offer stays open until the trip starts. I haven't thought about whether someone outside the list can take it with an ordinary sign-up, or whether people who join the list later get the offer. Your call.

**Q42.** Can a member who already has a place or is waiting add, change or remove their guest later without losing their own place or position? If a guest is added when the trip is full, does only the guest join the waiting list, and where in the queue?

**A.** If the trip is full, adding a guest is refused with a plain message and their own booking stays as it was. A guest never waits alone. Adding a guest later is just a second `POST /trips/{id}/signup` with `guest_name`. I haven't thought about changing or removing a guest. Your call.

**Q43.** If an organiser changes a trip's date or start time, should people keep their place or waiting spot automatically and just be emailed, or must they confirm they can still come? Should those on the waiting list be emailed as well as those with a place?

**A.** I haven't thought about that. Your call.

**Q44.** If someone is moved up from the waiting list automatically but can't go, is dropping out enough, or must they actively confirm so that a silent non-reply doesn't leave an empty seat?

**A.** Dropping out is enough. Nobody has to confirm. A freed place goes to the first person waiting automatically, and they're emailed.

**Q45.** Besides cancellations, date or time changes and getting a place, what must email members so nobody is left unsure? For example: confirmation each time they sign up, join the waiting list or drop out; other trip edits such as a new title or a change in the number of places; or being still on the waiting list when the trip starts.

**A.** I haven't thought about that. Your call.

**Q46.** Who should see a guest's name, given that guests aren't members and may not expect to be listed: only organisers and the member who brought them, or also the others going? If others see guests, how should they appear (for example "guest of Mary O." or a shortened name like the guest's first name and initial)?

**A.** Organisers see the guest's name, as `guest_name` on the entry in their `going` and `waiting` lists. I haven't thought about whether other members see guests, or how. Your call.

**Q47.** What happens if an organiser's email account or phone falls into the wrong hands? Their 7-day link and 90-day login expose every member's phone number, so may organiser links and logins be shorter-lived than ordinary members'?

**A.** I haven't thought about that. Your call.

**Q48.** Replies to trip emails go to the contacts, which puts organisers' personal email addresses in front of members. Is that acceptable, or should members only ever see the `club_contact` address?

**A.** That's fine. Replies go to all the trip's `contacts`, because members reply to emails and a person has to get them. It only falls back to `club_contact` when no contacts are left.

**Q49.** Once someone accepts a freed place, should the others who were offered it be emailed that it's gone, and do they keep their original order on the waiting list?

**A.** Yes. As soon as the place is taken, everyone else who was offered it gets an email saying it's gone. I haven't thought about whether they keep their order. Your call.

**Q50.** If a member loses a phone or forwards a login email by mistake, do you need a way to sign out all their devices and cancel their outstanding links, either by the member or by an organiser?

**A.** I haven't thought about that. Your call.

**Q51.** For "I never dropped out" disputes, should `GET /log` also record what members do for themselves (sign-ups, drop-outs, accepting a place), not just what organisers do?

**A.** I haven't thought about that. Your call.

**Q52.** If the server was down, or the clock jumped, past both the reminder time and the trip's start, should that reminder still be sent late or be skipped?

**A.** I haven't thought about that. Your call.

**Q53.** Where does the config you mention (`timezone`, `late_window_hours`, `reminder_days`, `reminder_hour`, `club_contact`) live, in what file and format, so that whoever sets it finds it where you expect, and must changes take effect without a restart?

**A.** It's in `DATA_DIR/config.json`, and every key is optional. It's read when the server starts, so a change needs a restart. The numbers will be argued about at committee, so they shouldn't be in the code.

**Q54.** You said replies go to the trip's contacts: should each outgoing email file carry this as an extra `reply_to` field listing their addresses, or do you expect something else?

**A.** Yes. Each mail file gets a `reply_to` field holding a list of the contacts' addresses.
