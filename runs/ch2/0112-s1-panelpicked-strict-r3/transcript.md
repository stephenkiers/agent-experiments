# Questions put to the client, and the client's answers

**Q1.** When a place frees up (someone drops out or is removed, or places are increased) and people are waiting, should the first in line get it automatically and be emailed, or be offered it and have to confirm within a time limit (and if so, how long)?

**A.** The first person waiting gets it automatically and is emailed. That's fair, and it's no work for the organiser.

**Q2.** Is there a cut-off before a trip (for example 48 hours, or because transport has been paid for) after which members can no longer sign up or drop out, or waiting people are no longer moved up automatically? If so, how long before, and what should happen to late drop-outs?

**A.** There's no cut-off for signing up or dropping out until the trip starts. In the last 24 hours, though, a freed place isn't handed out automatically. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before may never see the email. The 24 hours is a setting, `late_window_hours`.

**Q3.** If an organiser reduces the number of places below the number already going, should the change be refused, should the last to sign up be moved to the front of the waiting list (and told), or should the trip stay over-full?

**A.** The trip stays over-full and nobody is removed. It takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** Can organisers add or remove a particular member on a trip for them (for example someone who phones in or doesn't use email), and may they jump the waiting list or go over the limit when doing so?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by passing `member_id`, and the member is emailed, because some members phone. As for jumping the queue or going over the limit, I haven't thought about that. Your call.

**Q5.** Should ordinary members see who else is going on a trip, or only the number of places taken plus their own status and waiting-list position? And should every organiser see the names and phone numbers for every trip?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because phone numbers must not get around. And yes, any organiser can see and do anything on any trip.

**Q6.** Do trips need other details that members need in order to decide and turn up, such as a meeting point, description, difficulty, cost or end time, and should emails include them?

**A.** I haven't thought about that. Your call.

**Q7.** Which events should email a member (signing up, joining the waiting list, dropping out, promotion, being added or removed by an organiser, being added or removed as a member)? In particular, should people be emailed about things they did themselves, and are any of these unwanted?

**A.** The one that matters most is that someone moved up off the waiting list gets an email straight away. Ask me about specifics.

**Q8.** When a trip's title, date, time or number of places changes, or it is cancelled, which changes are worth an email, and should it go to those going, those waiting, or both?

**A.** A cancellation emails everyone, both those going and those waiting, and the trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone. For the other changes, I haven't thought about that. Your call.

**Q9.** How long before a trip should the reminder go out, and should it go only to people with a place or also to those waiting?

**A.** One reminder, two days before, at 09:00 club time, and only to people with a place. It should say how to drop out. Two days gives time to fill a freed place before the 24-hour rule starts. The days and hour are settings, `reminder_days` and `reminder_hour`.

**Q10.** If someone gets a place (late sign-up or promotion), or a trip is created or moved, after the reminder time has already passed, should a reminder be sent straight away, or is the "you have a place" email enough?

**A.** If someone gets a place after the reminder time has passed, send them the reminder straight away, just the once. For trips created or moved late, I haven't thought about that. Your call.

**Q11.** If a trip's date or time is changed, should everyone keep their place, and should a new reminder be sent before the new time even if one already went out?

**A.** I haven't thought about that. Your call.

**Q12.** Is it right that only organisers add members, and that a login-link request from a non-member gets the normal reply but sends nothing (so outsiders can't find out who is a member)? Or do people need to be able to join themselves?

**A.** Yes, that's right. Only organisers add members, through `POST /members`, and nobody registers themselves, because open sign-up invites strangers on to trips. A link request gets the same reply whether or not the address belongs to a member, so nobody can find out who's in the club.

**Q13.** Do any members share an email address (couples, for instance)? Must each member have a unique address, or do both need to sign up separately with the same one, and should capital letters be ignored when matching?

**A.** Every member has their own address, and a second member with the same address is refused. Ignore capitals and spaces when comparing.

**Q14.** Can members bring guests or book a place for someone else, or is it strictly one place per member?

**A.** A member may bring one guest per trip, named in `guest_name`, and the guest takes a place, so that booking counts 2 in `places_taken`. Partners come along, but more than one guest crowds members out.

**Q15.** Is there any limit on who may sign up, when or how much, such as a date when sign-up opens so the quickest don't get everything, or a maximum number of upcoming trips per member?

**A.** I haven't thought about that. Your call.

**Q16.** Should a member be stopped or warned when signing up for two trips that overlap or are on the same day, or is that their own business?

**A.** I haven't thought about that. Your call.

**Q17.** Can organisers go on trips themselves, and if so do they take up a limited place and queue like everyone else?

**A.** I haven't thought about that. Your call.

**Q18.** Once a trip has started, should it be locked, with sign-ups, drop-outs, edits and cancellation all refused?

**A.** Nobody can sign up once it's started. Dropping out after the start is refused with a plain message saying the trip has started, and they still show as going, because money and bookings are the organiser's business, not the tool's. For edits and cancellation after the start, I haven't thought about that. Your call.

**Q19.** When a member is removed from the club, should they be dropped from all upcoming trips (promoting waiting people), logged out at once and sent no further email, or told about the removal?

**A.** They're switched off, not deleted. They can't log in, and their places on future trips are freed and passed on to people waiting by the normal rules. The removed member gets no email.

**Q20.** After a member is removed, should their name, phone number and other details be erased, or kept for the club's records and past trips?

**A.** Kept. They're switched off rather than deleted, and past trips still show them, because the club wants its trip history.

**Q21.** Should organisers get an email when someone drops out or a place changes hands, especially close to the trip? Do all organisers manage every trip and get these, or does each trip belong to one organiser?

**A.** Any organiser can do anything on any trip. Each trip has a list of contacts, `contacts`, set with `PATCH /trips/{id}`, which starts as the organiser who made it. Whether organisers get emailed on drop-outs, I haven't thought about that. Your call.

**Q22.** Who can correct a member's name, phone or email (for example a typo in an address): organisers only, or the member too? Do organisers also need a screen listing all members?

**A.** I haven't thought about that. Your call.

**Q23.** Can organisers make other members organisers or take that away (including the first organiser or themselves), and should the system always keep at least one?

**A.** I haven't thought about that. Your call.

**Q24.** Is there an existing list of the 200 members to import from a spreadsheet at the start, or will organisers add them one at a time?

**A.** I haven't thought about that. Your call.

**Q25.** How long should an emailed login link stay valid, and should it work only once (bearing in mind some people click twice or open it later on another device)?

**A.** Seven days, and it works more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q26.** How long should a member stay logged in before needing a new link (a day, a month, until they log out)?

**A.** Ninety days. Asking them to log in again is just more chances for a phone call.

**Q27.** Should the trip list show only upcoming trips, or also past ones and cancelled ones (marked as cancelled)?

**A.** Upcoming trips, soonest first, and past trips only if asked for. Cancelled trips stay in the list marked `cancelled: true`, because a trip that vanishes makes people phone.

**Q28.** Is cancelling a trip final, or do organisers need to be able to reinstate it with the same sign-ups?

**A.** I haven't thought about that. Your call.

**Q29.** What time zone is the club in, so that trip times in emails read correctly, including across summer time changes?

**A.** Every time is in the club's own zone, set once as `timezone` in `config.json`, and it's `Europe/London` unless changed. Everyone is in one place, so "9:00" must mean 9:00.

**Q30.** If someone drops out and then signs up again, do they go to the back of the queue with no way to reclaim their old place?

**A.** Yes, they go to the back.

**Q31.** Should members be emailed when a new trip opens for sign-up, or do they just find out by looking?

**A.** I haven't thought about that. Your call.

**Q32.** Can a removed member be added again with the same email address, and if so should their old record and history be restored or a new member created?

**A.** I haven't thought about that. Your call.

**Q33.** Are name and phone number both required for every member, and should phone numbers follow any particular format?

**A.** I haven't thought about that. Your call.

**Q34.** Should emails be signed with a particular club name and give a contact person or reply address for questions?

**A.** Plain-text mail, and replies go to the trip's contacts by name through `reply_to`, never a no-reply address, because members reply to emails and a person must get them. If a trip has no contacts left, replies go to `club_contact`. The club's name is `club_name` in the config.

**Q35.** May a trip have zero places or a start time in the past, or should those be refused?

**A.** I haven't thought about that. Your call.

**Q36.** What name and phone number should the first organiser have, or is it fine to leave them blank at first?

**A.** I haven't thought about that. Your call.

**Q37.** If a member with a guest needs two places and only one is free (when signing up, when first in the waiting queue, or when accepting in the last 24 hours), should both wait, or may the member take the place while the guest waits or is left off? If both wait, do we hold the place for them, or let the next single person who fits take it while the pair keeps its position?

**A.** They wait together, and the place isn't held for them. If a single person behind them fits, the single gets it and the pair stays first in line, because an empty seat is worse than a skipped turn. Taking the place without the guest when accepting in the last 24 hours I haven't thought about. Your call.

**Q38.** In the last 24 hours, if a place is free but people are waiting, can someone who isn't on the waiting list take it with an ordinary sign-up, or is it reserved for those already waiting until one of them accepts?

**A.** I haven't thought about that. Your call.

**Q39.** Can a member who has booked or is waiting add, remove or rename a guest later without losing their own place or queue position? If the trip is full and they add a guest, is the guest refused or put on the waiting list while the member stays going?

**A.** If the trip is full, adding a guest is refused with a plain message and their own booking stays as it was, because a guest never waits alone. Adding the guest is just a second `POST /trips/{id}/signup` with `guest_name`. Removing or renaming a guest later I haven't thought about. Your call.

**Q40.** If someone asks for their data to be erased, must an organiser be able to wipe a removed member's name, email and phone (which are currently kept forever) while keeping the trip history as an anonymous entry?

**A.** I haven't thought about that. Your call.

**Q41.** How should guests appear in the who's-going list: should other members see a guest's name (first name and initial, as a separate person beside the member who brought them), only "Mary O. + 1", or nothing, and should organisers see the guest's full name on the member's entry? Do organisers need anything besides the name, such as a phone number or email?

**A.** Organisers see the guest's name as `guest_name` on the member's entry in the `going` and `waiting` lists, and the name is all I've asked for. What other members see of a guest I haven't thought about. Your call.

**Q42.** Besides emails about things that happen to them (such as moving up the list), do members want confirmation emails for things they do themselves, such as signing up, joining the waiting list or dropping out?

**A.** I haven't thought about that. Your call.

**Q43.** The screens don't exist yet, so what should emails tell people to do to drop out or accept a place: a web address for the trip (if so, what is it, e.g. https://club.example/trips/12), or to contact the named trip contacts?

**A.** I haven't thought about that. Your call.

**Q44.** Must a trip's contacts be active organisers, or can an ordinary member such as a walk leader be named (without organiser powers)? And should each entry in `contacts` be a member id or an email address?

**A.** Contacts are chosen from the organisers, so not an ordinary member. Each entry in `contacts` is an organiser's member id.

**Q45.** What should `reply_to` contain: email addresses only or names with addresses, and may all the trip contacts' addresses appear there where every recipient can see them? Is `club_contact` a single email address, used for mail not about a trip, such as login links?

**A.** `reply_to` is a list of email addresses, and it goes to all the trip's contacts, because a person must get the reply. `club_contact` is a single address, used when a trip has no contacts left. Whether it's also used for login links I haven't thought about. Your call.

**Q46.** If the server is off when a reminder is due, should it send the reminder late when it restarts, provided the trip hasn't started yet?

**A.** Yes. Each reminder is sent exactly once, however the restart or the clock falls.

**Q47.** What computer will this run on (Linux, Mac or Windows) and which Python 3 version? Standard-library UK time-zone handling needs 3.9 or later, and on Windows the time-zone data is missing.

**A.** That's up to you.

**Q48.** Where should `config.json` live: in `DATA_DIR` so your settings survive software updates, or next to `server.py`? If it is missing or has a bad value, should the server use the defaults or refuse to start with a clear message?

**A.** In `DATA_DIR/config.json`, so the numbers can be changed without touching code. Every key has a default, but a bad value or an unknown time zone means it refuses to start with one plain line, never falling back silently.

**Q49.** Should the API always accept and return `starts_at` in UTC (the tests send UTC), with `timezone` used only for email wording and the reminder hour?

**A.** That's up to you, as long as every time a member is sent or shown is in the club's own zone. "9:00" must mean 9:00.

**Q50.** How will the screens ask for past trips, for example `GET /trips?past=true`, or is the exact form my call?

**A.** That's up to you.
