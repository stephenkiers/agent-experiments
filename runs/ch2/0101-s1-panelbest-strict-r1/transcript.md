# Questions put to the client, and the client's answers

**Q1.** What goes wrong with trips today that you most want this to fix (for example no-shows, late drop-outs, unfair queueing or organiser admin time)?

**A.** An empty seat on a full trip. That's the worst outcome. Next worst is someone who thought they were going and nobody told them otherwise.

**Q2.** When a place frees up on a full trip, should the first person waiting get it automatically, or be offered it and have to accept within a time limit? If offered, how long do they have, and what happens to the place and their queue position if they don't answer?

**A.** It goes automatically to the first person waiting, and they get an email. That's fair, and it's no work for the organiser. Inside the last 24 hours it's different: everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets the place. Someone moved up an hour before may never see it.

**Q3.** Is there a cut-off before a trip (or at its start) after which members can't sign up, drop out or edit, or the waiting list stops moving up? If so, how long before, and should late drop-outs be treated differently (for example recorded as a late cancellation or referred to an organiser)?

**A.** Nobody can sign up once the trip has started. Dropping out after the start is refused with a plain message, and they still show as going. In the last 24 hours (`late_window_hours` in the config) a freed place isn't handed out automatically, it goes to whoever accepts first. I haven't thought about recording late cancellations. Your call.

**Q4.** Can organisers add or remove a particular member on a trip themselves (for example for someone who phones in or doesn't use email), and should they be able to reorder the waiting list or restore someone's old place?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, and the member gets an email. Some members phone. The body carries `member_id`. I haven't thought about reordering the waiting list or restoring an old place. Your call.

**Q5.** If someone drops out and signs up again, even after dropping out by mistake, is it right that they go to the back of the queue?

**A.** Yes, they go to the back.

**Q6.** Should ordinary members see who else is going or waiting, or only the numbers and their own status, given that names and phone numbers are personal data?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list of `{"name": ...}`. Phone numbers and full names are for organisers only. A member without a place sees only how many are going. Phone numbers must not get around.

**Q7.** If an organiser reduces the number of places below the number already going, what should happen: refuse the change, move the latest sign-ups to the front of the waiting list, or let everyone keep their place with the trip over-full?

**A.** Everyone keeps their place and the trip is over-full. It takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q8.** If an organiser increases the number of places, should waiting members be moved up immediately, in order, and emailed?

**A.** Yes. They move up by the normal rules, in order, and get an email.

**Q9.** Besides title, start time and places, do members need anything else on a trip before this is useful, such as meeting point, description, distance, difficulty, cost or notes?

**A.** I haven't thought about that. Your call.

**Q10.** Is there any payment or deposit involved in holding a place?

**A.** Not in the tool. Money is the trip organiser's business, not the product's.

**Q11.** Are there any eligibility rules for signing up, such as paid-up membership, fitness grade or an emergency contact on file?

**A.** Only people an organiser has added as members can sign up. Beyond that I haven't thought about it. Your call.

**Q12.** Can members bring guests or book a place for someone else, such as a partner, or is it strictly one place per member?

**A.** A member may bring one guest per trip. The guest is named and takes a place. Send it as `guest_name` on the sign-up. Partners come along, but more than one guest crowds members out.

**Q13.** Is there any limit on how many upcoming trips or waiting lists one member can be on, or a rule against trips on the same day or overlapping in time?

**A.** I haven't thought about that. Your call.

**Q14.** How are members added, corrected (name, phone, email) and removed, and should anyone not on the member list ever be able to get a login link or see anything?

**A.** Only people an organiser has added can log in or sign up, through `POST /members`. Nobody registers themselves. Open sign-up invites strangers on to trips. Ask me about specifics.

**Q15.** How will you get your existing 200 members in: will organisers add them one by one, or do you need to import a list?

**A.** I haven't thought about that. Your call.

**Q16.** Can two members share one email address, such as a couple in the same household, and if so how should each log in and sign up?

**A.** No. Every member has their own address, and a second member with the same address is refused. Addresses are compared ignoring case and spaces.

**Q17.** When a member is removed from the club, should they be taken off all upcoming trips and waiting lists (moving the next person up), be logged out with their login links disabled immediately, and be emailed about it?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on to the people waiting. They don't get an email about it.

**Q18.** How long before a trip should the reminder go out, and should people on the waiting list get one too or only those going?

**A.** One reminder, two days before at 09:00 club time, set as `reminder_days` and `reminder_hour` in the config. It goes only to people with a place, and it says how to drop out. Two days gives time to fill a freed place before the 24-hour rule starts.

**Q19.** If someone signs up or is moved up after the reminder time has already passed, should they get a reminder straight away or none?

**A.** Straight away, once.

**Q20.** Which changes to a trip should email people (date or time, title, number of places), and should waiting members be told as well as those going?

**A.** I haven't thought about that. Your call.

**Q21.** If a trip's date or time changes, does everyone keep their place or must they confirm again, and should a new reminder be sent if one has already gone out?

**A.** I haven't thought about that. Your call.

**Q22.** When a trip is cancelled, who should be emailed (going, waiting or both), should it still appear in the trip list marked as cancelled, and can it be reinstated with its sign-up list intact?

**A.** Everyone signed up or waiting gets an email. The trip stays in the list marked `"cancelled": true`, because a trip that vanishes makes people phone. I haven't thought about reinstating it. Your call.

**Q23.** Should signing up, joining the waiting list or dropping out each send a confirmation email, or only changes someone else causes, such as being moved up or a trip being cancelled?

**A.** I haven't thought about that. Your call.

**Q24.** Should organisers be emailed about anything, such as a late drop-out or someone moving up close to the trip? If so, which events and which organisers?

**A.** I haven't thought about that. Your call.

**Q25.** How long should an emailed login link stay valid, and is it acceptable that it works only once, given some members may open it hours later or click it twice?

**A.** Seven days, and it can be used more than once. Members open their mail days late and click twice. Nothing here is worth stealing.

**Q26.** How long should a member stay logged in before needing a new link (days or months), and do they need to log out, or sign out all devices if a phone is lost or an email account is compromised?

**A.** Ninety days. I haven't thought about logging out or signing out other devices. Your call.

**Q27.** Can any organiser manage every trip and see every member's phone number, or does each trip have a particular organiser or leader with its own access?

**A.** Any organiser can do anything on any trip. Each trip has `contacts`, a list of organisers set with `PATCH /trips/{id}`. It starts as the organiser who made the trip, and replies to trip mail go to all of them. If none is left, replies go to the club contact in the config.

**Q28.** Can organisers make other members organisers or demote them (including themselves), must at least one always remain, and should the ORGANISER_EMAIL organiser be protected or recreated at startup if removed or changed?

**A.** I haven't thought about that. Your call.

**Q29.** Do organisers take places on trips like any other member, including trips they lead, and do they count towards the limit?

**A.** I haven't thought about that. Your call.

**Q30.** When a member is removed, should their name, phone and email be erased, or kept in past trip records, and if kept, for how long?

**A.** Kept. A removed member is switched off, not deleted, and past trips still show them. The club wants its trip history. I haven't thought about how long. Your call.

**Q31.** If a removed member is added again, should their old history come back, or should they start fresh?

**A.** I haven't thought about that. Your call.

**Q32.** Should members be able to see at a glance which trips they are going on or waiting for, including their place in the queue?

**A.** A member reading a trip sees their own state under `me`: going, waiting with their own `position`, offered, or none. They aren't shown how long the waiting list is or who's on it.

**Q33.** What time zone is the club in, so that pages and emails show the date and time members expect?

**A.** Every time is in the club's own zone, set once as `timezone` in the config, and it's `Europe/London` if left out. Everyone's in one place, so "9:00" must mean 9:00.

**Q34.** Do sign-ups open as soon as a trip is created, or do you need an opening date or a draft stage so organisers can fix mistakes first?

**A.** I haven't thought about that. Your call.

**Q35.** Should members see past trips or only upcoming ones, and how long should past trips and their attendee lists be kept before being deleted?

**A.** Trips are listed soonest first, and past ones are left out unless asked for. I haven't thought about how long to keep them. Your call.

**Q36.** Do you need a record of who changed what and when (sign-ups, drop-outs, promotions, removals, cancellations, role changes) to settle queue disputes or trace misuse?

**A.** I haven't thought about that. Your call.

**Q37.** May the reply to a login request look identical whether or not the email belongs to a member, so outsiders can't discover who is in the club, even though a member who mistypes gets no error?

**A.** Yes, the same reply either way. Otherwise anyone can find out who's in the club.

**Q38.** Roughly how often will login links be requested at once, and is it acceptable to limit repeat requests (such as a few per address per hour) so nobody's inbox can be flooded?

**A.** I don't know how often. Limiting it is fine: at most three links per address per hour, so nobody can fill a member's inbox.

**Q39.** If the server is down or crashes, should unsent emails and overdue reminders be sent after restart (reminders only if the trip hasn't started), and is an occasional duplicate better than a missed one?

**A.** Each reminder goes out exactly once, even across a restart or the clock jumping.

**Q40.** What words does the club use for a place on a trip and for the people in each state (such as 'going', 'reserve' or 'walkers'), and how will you judge after a few months that this has worked?

**A.** We say "going" and "waiting", and someone offered a place is "offered". I haven't thought about how to judge it after a few months. Your call.

**Q41.** When a member wants to bring a guest but only one place is free (at sign-up, or when they are first in the waiting list), what should happen: the member goes and the guest waits, both wait for two places (and if so, may the next single person go ahead or is the place held), or the member is asked to choose?

**A.** A member and their guest go and wait together. They need two places, so they wait for two to be free. If one place frees and a single person is behind them, the single gets it and the pair stays first in line, because an empty seat is worse than a skipped turn.

**Q42.** In the last 24 hours, if a freed place is unclaimed while people are waiting, can a member who isn't on the waiting list sign up and take it, or is it reserved for those waiting? Can people who join the list after the offer email also claim it, and if so, are they told in the sign-up reply or by email?

**A.** I haven't thought about that. Your call.

**Q43.** Can a member add, remove or rename their guest after signing up without losing their own place or queue position (including dropping just the guest), and if they add a guest to a full trip, where does the guest wait?

**A.** Adding a guest to a full trip is refused with a plain message, and the booking stays as it was. A guest never waits alone. They'd add the guest with a second `POST /trips/{id}/signup` carrying `guest_name`. I haven't thought about removing or renaming a guest. Your call.

**Q44.** Can an organiser override the normal rules when signing someone up (for example someone on the phone), putting a member or guest on a full trip over the limit or ahead of the waiting list, or must they join the list as usual?

**A.** I haven't thought about that. Your call.

**Q45.** Should other members who are going see guests in the `going` list, and if so in what form (for example "Tom B. (guest of Mary O.)", just "guest of Mary O.", or counted without a name), or should guests be visible only to organisers?

**A.** I haven't thought about that. Your call.

**Q46.** After a trip has started, may organisers still change who is on its list (for example to record who really came) or edit or cancel the trip, or is it frozen?

**A.** I haven't thought about that. Your call.

**Q47.** How should a member's name, phone or email be corrected: only by an organiser (for example `PATCH /members/{id}`), or can members change their own name or phone? If an email address changes, should the old login links and sessions stop working?

**A.** I haven't thought about that. Your call.

**Q48.** In the last 24 hours, once someone accepts a freed place, should the others who were emailed be told it has gone?

**A.** Yes. As soon as the place is taken, everyone else who was offered it gets an email saying it's gone. Otherwise they think they're still in with a chance.

**Q49.** If a trip's start time moves so that it is now inside, or back outside, the last 24 hours while places are free and people are waiting, should the rules for the new time apply straight away (offer to all, or move people up automatically)?

**A.** I haven't thought about that. Your call.

**Q50.** Should members be able to see who a trip's organiser contacts are, including their email addresses (for example as the reply-to on trip emails), or should replies go only to the shared club address?

**A.** Replies go to the trip's contacts, the organisers listed on the trip, through `reply_to` on the mail. They should reach a person, not a shared box. The club contact address is only used when a trip has no contacts left.

**Q51.** If a member or former member asks for their personal data to be erased, should an organiser be able to anonymise their name, phone and email, including in past trip records, even though the club wants to keep its history?

**A.** I haven't thought about that. Your call.

**Q52.** Will the service sit behind a web server or host that provides HTTPS, and who besides your organisers will be able to read the server's files and backups, which hold members' phone numbers and login emails?

**A.** That's up to you. I haven't thought about who else reads the files.

**Q53.** What exact formats should trip contacts use: in `contacts` on `PATCH /trips/{id}` and in the trip reply, member ids or email addresses? In each outbox file, should replies be set by a `reply_to` field, and is it a list of addresses or one comma-separated string?

**A.** On the trip, `contacts` is a list of organiser member ids, set with `PATCH /trips/{id}`. In each outbox file `reply_to` is a list of addresses, not one string.

**Q54.** The config holds `timezone`, `late_window_hours`, `reminder_days` and the club contact: what file, location and format should it be, and what is the exact key for the club contact?

**A.** It's `DATA_DIR/config.json`, plain JSON, every key optional and read at start. The club contact key is `club_contact`, an email address.

**Q55.** Should emails such as place offers and reminders include a link to the trip page as well as any login link (and what address format will the screens use, e.g. `https://club.example/trips/{id}`), and should someone who has already had a reminder, drops out and then gets a place again receive a second one?

**A.** I haven't thought about either of those. Your call.
