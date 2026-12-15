# Questions put to the client, and the client's answers

**Q1.** What goes wrong today with how you run sign-ups (e.g. no-shows, late drop-outs, unfair queueing, organiser workload) that this service most needs to fix?

**A.** The worst thing is an empty seat on a full trip. Next worst is someone who thought they were going and wasn't told otherwise. Ask me about specifics.

**Q2.** When a place opens up on a full trip, should the first person waiting be given it automatically (and emailed), or offered it and asked to confirm within a time limit? If offered, how long do they have, and what happens if they don't answer?

**A.** Given automatically to the first person waiting, and they're emailed. It's fair and it's no work for the organiser, so there's no answer to wait for.

**Q3.** Is there a cut-off before a trip (or at its start) after which members can't sign up, join the waiting list or drop out, or are late drop-outs allowed but flagged? When should the waiting list stop moving, and what should a member do if it's too late to drop out themselves?

**A.** Nobody can sign up once the trip has started. Dropping out after the start is refused too, with a plain message saying the trip has started, and they still show as going. I haven't thought about what they should do instead. Your call.

**Q4.** Is there anything that must be working for the first real trip, and by what date, with everything else able to wait?

**A.** I haven't thought about that. Your call.

**Q5.** If an organiser reduces the number of places below the number already going, should the change be refused, should the latest sign-ups move to the front of the waiting list (and be told), or should everyone stay on with the trip over capacity?

**A.** Everyone stays on and the trip is over-full. It takes no more sign-ups and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q6.** When a member is removed from the club, should they be logged out at once, taken off all future trips and waiting lists (moving the next person up), and emailed about it?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on to whoever's waiting in the usual way. They don't get an email about it.

**Q7.** Do organisers need to add or remove a specific member on a trip on their behalf, for example someone who phones in or doesn't use email?

**A.** Yes. An organiser can sign a member up or drop them out on their behalf by passing `member_id`, and the member is emailed. Some members phone.

**Q8.** Do any members share an email address, such as couples or families? If so, do they need to sign up separately, given that whoever reads that inbox could log in as either?

**A.** Every member has their own address. A second member with the same address is refused, and addresses are compared ignoring case and spaces.

**Q9.** Can members bring guests or book a place for someone else, or is it strictly one place per named member?

**A.** A member may bring one guest per trip. The guest is named, with `guest_name` on the sign-up, and takes a place. Partners come along, and more than one would crowd members out.

**Q10.** Should ordinary members be able to see who else is going (and if so, names only), or only trip details, places taken and their own status?

**A.** Someone with a place sees the others going as first name and initial, like `going` as a list of `{"name": "Mary O."}`. Someone without a place sees only how many are going. Phone numbers and full names are for organisers only, because phone numbers mustn't get around.

**Q11.** Besides title, start time and places, what must members see to decide and turn up, such as meeting point, description, difficulty, distance or cost? If there is a cost, should the service record who has paid, and does payment affect who holds a place?

**A.** I haven't thought about what else to show. Your call. Money is the trip organiser's business, not the tool's.

**Q12.** Can any organiser manage any trip and see its phone numbers, or does each trip have a named leader who alone manages it and gets notices about it? Does a leader automatically take one of the places?

**A.** Any organiser can do anything on any trip, and organisers see the phone numbers. Each trip has `contacts`, a list of organisers that starts as whoever made it and is changed with `PATCH /trips/{id}`. I haven't thought about whether a leader takes a place. Your call.

**Q13.** Are organisers also members who take places like anyone else, and are the limit and waiting-list order strict, or can an organiser move someone up or give a place beyond the limit (e.g. for a walk leader)?

**A.** I haven't thought about that. Your call.

**Q14.** Which changes should email people (date or time, title, places, cancellation, promotion from the waiting list, waiting position moving, or others), and should those waiting be told as well as those going?

**A.** A cancellation emails everyone going and everyone waiting. Someone moved up from the waiting list is emailed. I haven't thought about the others. Your call.

**Q15.** How long before a trip should the reminder go out (e.g. 24 or 48 hours)?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the last day. Put them in the config as `reminder_days` and `reminder_hour`.

**Q16.** Should people on the waiting list get any reminder, or only those with a place?

**A.** Only people with a place.

**Q17.** If someone gets a place after the reminder time has passed, or the server was down when a reminder was due, should it be sent straight away (as long as the trip hasn't started) or skipped?

**A.** If someone gets a place after the reminder time, send it to them straight away, once. If the server was down, each reminder still goes out exactly once.

**Q18.** If an organiser moves a trip's date or start time, do people keep their places, and should a new reminder be sent even if one has already gone out?

**A.** I haven't thought about that. Your call.

**Q19.** When a member signs up, joins the waiting list or drops out themselves, should they get a confirmation email?

**A.** I haven't thought about that. Your call.

**Q20.** Should organisers be emailed when something happens, such as a late drop-out or a trip filling up, and if so which events?

**A.** I haven't thought about that. Your call.

**Q21.** If someone drops out and signs up again, do they go to the back of the queue like a newcomer, or should there be a short window to undo and keep their place?

**A.** They go to the back, like anyone else.

**Q22.** If an organiser increases the number of places, should waiting members be moved up immediately, in order, and emailed?

**A.** Yes. They move up by the normal rules, and they get an email.

**Q23.** Should members see in the trip list whether they are going or waiting, and their position on the waiting list?

**A.** Yes. A member sees their own state: going, waiting with their own position, offered, or none. Put it under `me`, with `status` and `position` when waiting. They aren't shown how long the list is or who's on it.

**Q24.** Is there any limit on how many trips a member can hold or wait for at once, and should overlapping or same-day trips be blocked or warned about?

**A.** I haven't thought about that. Your call.

**Q25.** Should sign-ups for a trip open at a set date and time, or as soon as the organiser creates it?

**A.** I haven't thought about that. Your call.

**Q26.** How will the existing 200 members get into the system: added one by one by organisers, or do you need a bulk import from a spreadsheet?

**A.** Only organisers add members, with `POST /members`, and nobody registers themselves. I haven't thought about a bulk import. Your call.

**Q27.** How long should an emailed login link stay valid, should it work only once (some mail programs open links automatically), and should requests per address be limited?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing. At most 3 links per address per hour, so nobody can fill a member's inbox.

**Q28.** How long should a member stay logged in before needing a new link, and do they need a way to log out or end all sessions, for example after losing a phone?

**A.** Ninety days. I haven't thought about logging out. Your call.

**Q29.** If someone who isn't a member (or has been removed) asks for a login link, should they see the same reply as a member with no email sent, so outsiders can't discover who belongs, or be told to contact an organiser?

**A.** The same reply either way, and no mail goes to a non-member. Otherwise anyone could find out who's in the club.

**Q30.** Can organisers make or unmake other organisers, including the first one, and should removing or demoting the last organiser (or yourself) be refused?

**A.** I haven't thought about that. Your call.

**Q31.** Do organisers need to edit a member's name, email or phone number after adding them, or can members update their own?

**A.** I haven't thought about that. Your call.

**Q32.** Is cancelling a trip permanent, or can it be reinstated? Once a trip is cancelled, started or past, should sign-ups, drop-outs and edits all be refused?

**A.** I haven't thought about reinstating. Once a trip has started, sign-ups and drop-outs are refused with a plain message. For cancelled trips, I haven't thought about it. Your call.

**Q33.** Should past and cancelled trips still appear in the trip list (cancelled ones clearly marked), or only upcoming ones, and for whom?

**A.** A cancelled trip stays in the list, marked with `cancelled: true`, because a trip that vanishes makes people phone. Past trips are left out unless someone asks for them.

**Q34.** When a member is removed, should their details and trip history be erased or kept (and for how long), and can they be added again with the same email?

**A.** Kept. A removed member is switched off, not deleted, because the club wants its trip history. I haven't thought about how long, or about adding them back. Your call.

**Q35.** How long after a trip should we keep the list of who went, with their names and phone numbers?

**A.** I haven't thought about that. Your call.

**Q36.** Do you need to record who actually turned up, or a history of who signed up and dropped out and when, to settle disputes or deal with repeat no-shows?

**A.** I haven't thought about recording who turned up. Your call. Anything an organiser does for someone else is recorded with who and when, readable at `GET /log`, so 'I never dropped out' can be checked.

**Q37.** Should the system record which organiser added or removed members and changed or cancelled trips, so disputes or a misused account can be traced?

**A.** Yes. Anything an organiser does for someone else or to a trip is recorded with who and when, and organisers can read it at `GET /log`.

**Q38.** Emails and screens will show trip times, so which time zone should they be written in, and what do you call an outing and a member's place on it (trip, walk; booking, sign-up)?

**A.** The club's own time zone, set once as `timezone` in the config, everywhere it's sent or shown. Everyone is in one place, so 9:00 must mean 9:00. We call them trips. I haven't thought about the word for the place. Your call.

**Q39.** Should emails ever include other people's details, such as names or phone numbers of fellow walkers?

**A.** I haven't thought about that. Your call.

**Q40.** What would make you say after a few months that this had worked?

**A.** No seat goes empty on a full trip, and nobody turns up thinking they were going when they weren't.

**Q41.** If the first person in the waiting list is a member with a guest (needing two places) and only one frees up, should the next single person get it, should it be held until two are free, or should the member go alone while the guest keeps waiting (or may the member choose)?

**A.** The next single person gets it, and the pair stays first in line. An empty seat is worse than a skipped turn.

**Q42.** When a member wants to bring a guest and only one place is left, should the member take it and the guest wait, should both wait together, or should the member choose?

**A.** I haven't thought about that. Your call.

**Q43.** You listed "offered" as a member's status, but also said freed places are given automatically. Is there any case where someone is offered a place and has to accept it, and if so, when and how long do they have?

**A.** Yes, in the last 24 hours before a trip. A freed place isn't given automatically then. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before might never see it, and the seat would go empty.

**Q44.** A place freed the evening before, the morning of, or an hour before a trip would go automatically to someone who may not see the email in time. Is that still right, or should automatic promotion stop at some point and an organiser phone round instead?

**A.** Automatic promotion stops 24 hours before the start, and that number lives in the config as `late_window_hours`. After that, everyone waiting is emailed and the first to accept gets the place, so it doesn't sit with someone who never saw the mail.

**Q45.** Can someone already going or waiting add, rename or remove just their guest later without losing their own place or queue position? If they add a guest to a full trip, what happens: does their own place stay while the guest joins the back of the queue, or something else?

**A.** If they try to add a guest on a full trip, it's refused with a plain message and their booking stays as it was, because a guest never waits alone. Adding a guest is a second `POST /trips/{id}/signup` with `guest_name`. I haven't thought about renaming or removing a guest. Your call.

**Q46.** What are a trip's `contacts` for: should they receive emails about the trip (such as drop-outs), be shown to members as the people to ring if they need help or can't make it (especially too late to drop out), or both? If shown, on the trip page, in emails or both, and with which details (name, phone, email), given that phone numbers mustn't get around?

**A.** Replies to the trip's emails go to all its contacts, through `reply_to` on each mail, so a person gets them. If no contacts are left, replies go to the `club_contact` in the config. I haven't thought about the rest. Your call.

**Q47.** Are there members who phone because they don't read email, so that an organiser needs to be told to ring them when they're moved up or a trip changes or is cancelled?

**A.** Some members phone, which is why an organiser can sign them up or drop them out on their behalf. I haven't thought about telling an organiser to ring them. Your call.

**Q48.** What will actually send the email files in the outbox, how quickly does a login or promotion email need to arrive, and if sending fails or stalls, who would notice?

**A.** For now mail goes to the outbox, but the club will move to a mail service later, so the sender has to be swappable with the `MAIL_SENDER` setting. If sending fails, the sign-up still goes through and the failed mail is kept for organisers to see at `GET /mail/failures`. I haven't thought about how fast it needs to arrive. Your call.

**Q49.** What should other members with a place see for a guest in the list of who's going (first name and initial like members, just "guest of Mary O.", or nothing), and should the guest's name be visible to anyone besides organisers and the host?

**A.** I haven't thought about that. Your call.

**Q50.** Login links last seven days and can be reused. Is that also acceptable for organisers, whose accounts expose everyone's phone numbers and can change any trip, or should their links be shorter-lived or single-use?

**A.** I haven't thought about treating organisers differently. Your call.

**Q51.** After a trip has started, should organisers still be able to drop someone out or add someone (for example to correct the list), or is that refused for them too?

**A.** I haven't thought about that. Your call.

**Q52.** Where will this run and who looks after it: is there someone who would notice it had stopped and could restore the data from a backup?

**A.** I haven't thought about that. Your call.

**Q53.** If someone asks to have their personal details erased (for example under data protection law), must the service be able to wipe their name, email and phone while keeping anonymous trip history?

**A.** I haven't thought about that. Your call.

**Q54.** Which time zone is the club in, so the `timezone` setting is right and clock changes are handled?

**A.** Set it once in the config as `timezone`, an IANA name. It's `Europe/London` if nothing is set. Everyone is in one place, so 9:00 must mean 9:00.
