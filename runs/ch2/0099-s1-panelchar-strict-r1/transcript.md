# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting be given it automatically, or be offered it and have to accept within a time limit (and if so, how long)? Has the committee disagreed about this?

**A.** Given automatically to the first person waiting, and they're emailed. It's fair and no work for the organiser, so there's no accept-within-a-time-limit step. As for the committee disagreeing, I haven't thought about that.

**Q2.** Is there a cut-off close to the trip (say the night before) after which people are no longer moved up from the waiting list automatically and the organiser sorts it out instead?

**A.** Yes. In the last 24 hours a freed place isn't handed out automatically. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`, because someone moved up an hour before may never see it. The 24 is a setting, `late_window_hours`.

**Q3.** Can members sign up or drop out right up to the start, or is there an earlier deadline (how long before, and might it differ by trip)? Once a trip has started, should all sign-ups, dropouts, edits, cancellations and promotions be refused?

**A.** Nobody can sign up once the trip has started. I haven't thought about an earlier deadline or one that differs by trip. Your call. Dropping out after the start is refused with a plain message that the trip has started, and they still show as going, and nobody joins part-way either. Edits and cancellations after the start I haven't thought about. Your call.

**Q4.** If an organiser cuts the places below the number already going, should the change be refused, the last to sign up be moved to the front of the waiting list, or everyone keep their place? If places are added, should waiting people move in immediately in list order?

**A.** Everyone keeps their place. Nobody is removed, the trip is over-full and takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself. If places are added, the people waiting move up by the normal rules and are emailed.

**Q5.** Which trip changes (date or time, title, number of places, cancellation) should be emailed, and to those going, those waiting, or both? After a date change, do people keep their places or re-confirm, and get a fresh reminder? Is cancellation permanent?

**A.** A cancelled trip stays in the list marked `cancelled: true`, and everyone signed up or waiting is emailed, because a trip that vanishes makes people phone. I haven't thought about date, title or place changes, re-confirming, a fresh reminder, or whether cancelling is permanent. Your call.

**Q6.** How long before a trip should the reminder go out, should those still waiting get one (or a 'you didn't get a place' note), and will organisers want to change the timing for the club or per trip?

**A.** One reminder, 2 days before at 09:00 club time, only to people with a place, saying how to drop out. Two days leaves time to fill a freed place before the 24-hour rule starts. Nothing to those waiting, and I haven't thought about a 'you didn't get a place' note. The timing is set for the club in the config as `reminder_days` and `reminder_hour`. I haven't thought about per trip.

**Q7.** If someone gets a place after the reminder time has passed, or reminders fell due while the server was down, should they be sent straight away as long as the trip hasn't started, or skipped?

**A.** Send it straight away, once. If they get a place after the reminder time, they get the reminder at once. After a restart or a clock jump, each reminder still goes exactly once.

**Q8.** Can organisers add or remove a member on their behalf (for example, someone who phones in), or can only the member do that?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, and the member is emailed. Some members phone. The organiser's call carries `member_id`. A member can't do it for someone else.

**Q9.** Do any members share an email address, such as couples, and if so does each need a separate account and place?

**A.** Every member has their own address. A second member with the same address is refused. Addresses are compared ignoring case and spaces.

**Q10.** Can members bring guests or sign up someone else, such as a partner or non-member, and does a guest take a place?

**A.** A member may bring one guest per trip, named, and the guest takes a place. Partners come along, but more than one crowds members out. Put it on the sign-up as `guest_name`.

**Q11.** Do trips involve payment or deposits, now or in the next year or two, and does a place depend on having paid?

**A.** No. Money and reservations are the trip organiser's business, not the tool's.

**Q12.** What must members see or be told about a trip beyond title, start time and places, such as meeting point, description, difficulty, cost, what to bring, leader or who to phone on the day?

**A.** I haven't thought about that. Your call.

**Q13.** Can ordinary members see who else is going or waiting (names, or phone numbers too), or only the counts and their own status?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.", in a `going` list. Phone numbers and full names are for organisers only, because phone numbers mustn't get around. A member without a place sees only how many are going. Nobody but organisers sees who's waiting or how many.

**Q14.** Can every organiser see and manage every trip and receive the same notices, or should each trip have its own leader with control over only that trip? Do you foresee other roles, such as treasurer or walk leader?

**A.** Any organiser can do anything on any trip. Each trip has its own `contacts`, chosen from the organisers. It starts as whoever made it, can be changed with `PATCH /trips/{id}`, and replies go to all of them. Other roles I haven't thought about.

**Q15.** Do you need to appoint or remove organisers after setup? Who may do so (any organiser, or only the first), and should removing or demoting the last organiser be blocked?

**A.** I haven't thought about that. Your call.

**Q16.** When a member is removed from the club, should they be logged out and their unused links cancelled at once, be taken off future trips with the waiting list moving up, and be emailed about it?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on to whoever is waiting. Past trips still show them. They get no email about it.

**Q17.** How long should past trips, attendee lists and member details be kept? Should a removed member's details be erased or stay in trip history, and if re-added with the same email, do they return as a brand new member?

**A.** A removed member stays in past trip history. They're switched off, not erased, because the club wants its trip history. How long to keep things, and what happens if they're re-added, I haven't thought about. Your call.

**Q18.** How long should a login link stay usable, and should it work only once, given that some people open email hours later, tap twice, or have scanners that open links first?

**A.** Seven days, and it works more than once. Members open mail days late and click twice, and there's nothing here worth stealing.

**Q19.** How long should a member stay logged in before needing a new link, and do you need a log-out button or a way for organisers to end someone's sessions (shared or lost devices)?

**A.** 90 days. A log-out button or ending someone's sessions I haven't thought about. Your call.

**Q20.** What time zone should emails show trip times in (for example UK time, including summer time)?

**A.** The club's own time zone, set once and used everywhere. Everyone's in one place, and "9:00" must mean 9:00. It's `timezone` in the config, `Europe/London` if not set, and times are written as 24-hour `HH:MM`.

**Q21.** Should organisers be emailed when someone drops out or moves up from the waiting list, and for every trip or only close to the date?

**A.** I haven't thought about that. Your call.

**Q22.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only for things that happen without their doing anything?

**A.** I haven't thought about that. Your call.

**Q23.** Is the waiting list always first come, first served (including for someone who drops out and wants back in), or should organisers be able to override the order or squeeze in an extra person, now or later?

**A.** First come, first served. Someone who drops out and signs up again goes to the back. Organisers overriding the order I haven't thought about. Your call.

**Q24.** Should sign-up open as soon as a trip is created or on a set date (and close when), and should all members be emailed about new trips?

**A.** I haven't thought about that. Your call.

**Q25.** Is there a limit on how many trips or waiting lists one member can be on, such as no overlapping trips or a cap on popular ones?

**A.** I haven't thought about that. Your call.

**Q26.** Do organisers need a record of who did what and when (sign-ups, dropouts, member and trip changes), for instance to settle 'but I was on that trip' disputes, and who may read it?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, so someone can check when a member says "I never dropped out". Organisers can read it at `GET /log`.

**Q27.** Should late dropouts or no-shows be recorded or face any consequence, and will you want attendance history?

**A.** I haven't thought about that. Your call.

**Q28.** Do organisers or leaders take up a place on a trip like anyone else?

**A.** I haven't thought about that. Your call.

**Q29.** If someone asks for a login link for a non-member address, is it acceptable to send nothing and show the same reply (or must non-members be able to join this way)? Would a limit of a few login emails per address per hour ever get in a member's way?

**A.** Yes, send nothing and give exactly the same reply, otherwise anyone can find out who's in the club. Only people an organiser has added can log in, and nobody joins this way. Three links per address per hour is the limit, and that's fine.

**Q30.** Should emails ever name or give contact details of other people, such as an organiser's phone or email for when something's wrong, or only concern the recipient and the trip?

**A.** Mail is plain text, and replies go to the trip's contacts by name, never a no-reply address. Members reply to emails and a person must get them. Each mail carries a `reply_to` list of those addresses.

**Q31.** Do you need to record more than name, email and phone (such as emergency contact or medical notes), and are any members or trips sensitive (under-18s, vulnerable adults) so that extra restrictions apply?

**A.** I haven't thought about that. Your call.

**Q32.** Can members view or correct their own name, phone and email, or only organisers? A changed email address changes who can log in.

**A.** I haven't thought about that. Your call.

**Q33.** Are trips always a single date and time, or might you run multi-day or regularly repeating ones?

**A.** I haven't thought about that. Your call.

**Q34.** Might the club later run trips with different rules, such as members-only levels or guest places, and if so which is most likely?

**A.** I haven't thought about that. Your call.

**Q35.** Should cancelled and past trips still appear in members' trip list, or only upcoming ones?

**A.** Cancelled trips stay in the list, marked cancelled. Past trips are left out unless asked for.

**Q36.** How much data could you afford to lose if the disk dies, and should the service make its own backups or will whoever hosts it handle that?

**A.** I haven't thought about that. Your call.

**Q37.** Who will look after the service after it's built, and will they be comfortable editing settings in a file?

**A.** Who looks after it I haven't thought about. The club's numbers do live in a file, `DATA_DIR/config.json`, not in code, because they'll be argued about at the next committee meeting.

**Q38.** Will the club need to edit the wording of emails without a developer?

**A.** Yes. Every email's wording is in its own file under `templates/`, changed without touching code. The secretary will want to reword them.

**Q39.** Might you want to notify members by text message or another channel as well as email?

**A.** I haven't thought about that. Your call.

**Q40.** Could this ever serve more than one club or branch?

**A.** I haven't thought about that. Your call.

**Q41.** If the first person on the waiting list has a guest and only one place frees up, should we skip to the next person who fits (the first keeping their position), hold the place until two are free, or offer the first person the place without their guest?

**A.** Skip to the next person who needs just one place. The pair stays first in line and moves up when two places are free, because an empty seat is worse than a skipped turn.

**Q42.** In the last 24 hours, while a freed place is on offer to the waiting list and nobody has accepted, can someone not on the list sign up and take it, or is it reserved for those waiting (and if so, until when)?

**A.** The offer stays open to those waiting until the trip starts. Whether someone not on the list can come in and take it I haven't thought about. Your call.

**Q43.** Can a member add, swap or drop a guest later without losing their own place, and when there isn't room for both (at sign-up or afterwards), can the member take or keep a place while just the guest waits?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full it's refused with a plain message and their booking stays as it was, because a guest never waits on their own. Swapping or dropping a guest I haven't thought about. Your call.

**Q44.** At go-live, is there an existing member list or half-filled trips (with waiting-list order) to load without emailing everybody by accident, and should newly added members get a welcome email, given that loading 200 members would send 200 at once?

**A.** I haven't thought about that. Your call.

**Q45.** Who will pick up the files in the outbox and send them, and is there anything they can't cope with, such as old files being left there or 100 arriving at once?

**A.** I haven't thought about that. Your call.

**Q46.** Where will this run, and is it a machine that stays on day and night or one that gets switched off or restarted now and then?

**A.** I haven't thought about that. Your call.

**Q47.** The screens don't exist yet, so what should emails tell people to click to accept a place or drop out: a link like https://club.example/trips/<id> that the screen builder will handle, or something else?

**A.** I haven't thought about that. Your call.

**Q48.** When a member views who else is going, should other people's guests appear, and if so as what: first name and initial (e.g. "Sam (guest of Mary O.)"), just "plus one", or nothing?

**A.** I haven't thought about that. Your call.

**Q49.** If an organiser cancels the wrong trip after everyone has been emailed, do you need a way to undo it with the lists intact?

**A.** I haven't thought about that. Your call.

**Q50.** When a member says "I never dropped out", it may have been their own tap or the system moving someone up, so should the log record those too, not just what organisers do?

**A.** What an organiser does for someone else, or to a trip, is recorded in `GET /log`. Recording members' own taps and the system moving people up I haven't thought about. Your call.

**Q51.** When someone says "I never got the email", do organisers need to see in the tool what was written to whom and when?

**A.** I haven't thought about that. Your call.

**Q52.** If a former member formally asks for their details to be erased, as UK data protection law allows, should an organiser be able to blank their name, email and phone while keeping an anonymous entry in trip history?

**A.** I haven't thought about that. Your call.

**Q53.** Replies and reply_to will show the trip contacts' own email addresses to members, so are the organisers content with that, or is there a club address that should be used instead?

**A.** Replies go to the trip's contacts, because a real person has to get them. The `club_contact` address in the config is only used when a trip has no contacts left. Whether the organisers mind their addresses showing I haven't thought about. Your call.

**Q54.** If something breaks quietly, say an email can't be written or a settings file has a typo, which person should hear about it?

**A.** If the settings file has a typo, the server refuses to start and prints one plain line, and it never quietly falls back. If an email can't be sent, the action still goes through, the mail is kept, and organisers can list the failures at `GET /mail/failures`. Which particular person should hear about it I haven't thought about. Your call.

**Q55.** Besides late_window_hours, reminder_days and reminder_hour, which rules do you expect the committee to argue about and want as settings (such as guests per member or login link days), and might any differ between trips, for example no guests on some walks?

**A.** The number of guests per member is a setting too, `guest_limit` in `config.json`, along with the club name and time zone. Making login link days a setting, or having rules that differ between trips, I haven't thought about. Your call.
