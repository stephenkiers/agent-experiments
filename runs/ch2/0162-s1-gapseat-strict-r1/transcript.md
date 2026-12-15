# Questions put to the client, and the client's answers

**Q1.** When a place opens up (someone drops out, or an organiser raises the number of places), should the first person on the waiting list be moved to 'going' automatically in strict first-come order and emailed straight away, or should they have to confirm the place first? Might the club later want other rules (organiser picks, an offer-and-confirm window, priority for certain members)?

**A.** Automatically, to the first person waiting, and they're emailed. That's fair and it's no work for the organiser. The same applies when an organiser raises the places: people move up by the normal rules, with mail. In the last 24 hours it works differently, because then a freed place isn't handed out automatically. I haven't thought about other rules beyond that.

**Q2.** If an organiser reduces a trip's places below the number of people currently going, what should happen: refuse the change, keep everyone and just stop new signups until it falls under the limit, or move the last people to sign up onto the waiting list?

**A.** Keep everyone. Nobody is removed. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q3.** Can members sign up or drop out right up until the trip starts, or is there a cutoff (e.g. no changes in the last 24 hours)? Should a cancelled trip or one that has already started refuse signups and dropouts?

**A.** There's no cutoff before the start. Nobody can sign up once a trip has started. Dropping out after the start is refused too, with a plain message saying the trip has started, and they still show as going. For a cancelled trip I haven't thought about it. Your call.

**Q4.** Can anyone sign up for a trip themselves, or only members the organiser has added?

**A.** Only people an organiser has added as members can log in or sign up. Nobody registers themselves. The club knows its members, and open sign-up invites strangers onto trips.

**Q5.** Should members only ever sign up or drop out for themselves, or may organisers also sign other members up or drop them out on their behalf?

**A.** Organisers can sign a member up or drop them out on their behalf, by passing `member_id`, and the member is emailed. Some members phone. A member can't do it for someone else.

**Q6.** Can organisers also sign up for trips as walkers, and do they take a place like anyone else?

**A.** I haven't thought about that. Your call.

**Q7.** How long should a login link stay valid, and should it be single-use? If a member requests several links in a row, should the earlier ones stop working or can several be valid at once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing. As for earlier links when several are requested, I haven't thought about that. Your call.

**Q8.** How long should a session last, should it end when the member is deleted, and should logging in again end older sessions?

**A.** Ninety days. Members aren't deleted, though. A removed member is switched off, and from then on they can't log in. Whether logging in again ends older sessions, I haven't thought about. Your call.

**Q9.** When someone requests a login link for an email that isn't a member, should the reply look identical to a known email (200, nothing sent) so nobody can discover who is a member, or should it return an error?

**A.** Identical, with the same status and the same body. Otherwise anyone can find out who's in the club.

**Q10.** Should the server limit repeated login requests per email and per client, to stop someone flooding a member's inbox or guessing tokens?

**A.** At most three login links per email address per hour, and addresses that aren't members count too. The reply stays the same either way. That stops someone filling a member's inbox. I haven't thought about per-client limits. Your call.

**Q11.** When an organiser deletes a member, should their signups and waiting-list places be removed (freeing places and promoting waiting people), and should their sessions and pending login links stop working immediately? Should past trips keep their name in the record (anonymised or not)?

**A.** Don't delete them. Switch them off. They can't log in. Their places on future trips are freed and passed on by the normal rules, and past trips still show them as they were. They don't get an email about it. The club wants its trip history.

**Q12.** Which events should trigger an email, and to whom: signed up, joined the waiting list, promoted from the waiting list, dropped out, trip cancelled, trip time changed, removed as a member? Should people also be emailed when their waiting-list position improves, and should organisers be emailed when a trip fills up or someone drops out shortly before the trip? Anything to leave out?

**A.** The thing that matters most is that every mail is plain text and replies go to a real person: the trip's contacts, in `reply_to`. No 'no-reply'. Members reply to emails, and a person must get them. Ask me about specifics.

**Q13.** When a trip is cancelled or its start time is changed, should everyone going or waiting be emailed, and should reminders be rescheduled to the new time? Should organisers be able to edit the email wording later?

**A.** On a cancellation, yes. Everyone signed up or waiting is emailed, and the trip stays in the list marked `cancelled: true`. A trip that vanishes makes people phone. I haven't thought about a changed start time or rescheduling reminders. Your call. The wording should be editable: one file per kind of mail under `templates/`, so the secretary can reword them without touching code.

**Q14.** How long before a trip should the reminder go out (e.g. 24 or 48 hours), and should it go only to people who are 'going' or also to those waiting? Might the club later want several reminders or per-member/per-trip lead times?

**A.** One reminder, two days before, at 09:00 club time, only to people with a place. It should say how to drop out. Two days gives time to fill a freed place before the 24-hour rule kicks in. Put the numbers in the config as `reminder_days` and `reminder_hour`, because they'll be argued about.

**Q15.** If the reminder time has already passed (the trip was created or its start time changed late, or a member signs up after that moment), should a reminder go out immediately or be skipped?

**A.** Send it to them at once, one time.

**Q16.** If the server restarts (crash, deploy, reboot), must everything survive exactly as it was — trips, signups, waiting lists, sessions, pending login links and reminders already sent? Is it acceptable for a reminder to be sent twice or missed if the restart happens around the reminder time?

**A.** A sign-up that was confirmed must survive the server being killed. A lost sign-up strands someone. Each reminder goes out exactly once, so not twice and not missed, even if there's a restart or the clock jumps around the reminder time.

**Q17.** Can organisers make other members organisers or remove organiser rights via the API after the first one, or is that only set through POST /members for now? Can an organiser delete themselves or the last remaining organiser?

**A.** I haven't thought about that. Your call.

**Q18.** If ORGANISER_EMAIL's member is later deleted or demoted, should the server recreate them as organiser on the next start? What name and phone should that first organiser have, since only an email is given?

**A.** I haven't thought about that. Your call.

**Q19.** Should members be able to see who else is going or waiting on a trip (names only), or only the counts? Should members see their own status (going/waiting/position) when they view a trip?

**A.** A member who has a place sees the others going as first name and initial, like `going: [{"name": "Mary O."}]`. A member without a place sees only how many are going. Nobody but organisers sees the waiting list or its length. Yes, they see their own state in `me`: going, waiting with their `position`, offered, or none.

**Q20.** Members' phone numbers and emails are personal data: should only organisers ever see them, and should emails to members contain only what that member needs (e.g. trip title and time) and never other members' details?

**A.** Yes. Phone numbers and full names are for organisers only, because phone numbers must not get around. On what goes in the emails, I haven't thought about that. Your call.

**Q21.** If a member signs up twice for the same trip, should it be a harmless repeat returning their current status, or an error? If someone drops out and signs up again, should they go to the back of the waiting list?

**A.** A harmless repeat. Return 200 with their current state, the same place or position, and take no second place. They click twice, and an error makes them phone. If someone on the waiting list drops out and signs up again, they go to the back.

**Q22.** If a member who is not signed up (or not on the waiting list) calls dropout, should that be an error or a harmless 200?

**A.** A harmless 200 with their current state. An error just makes them phone the organiser.

**Q23.** What time zone should the times in emails be shown in (e.g. 'Saturday 4 May, 08:00 Europe/London'), given the API itself uses UTC?

**A.** The club's own time zone, set once in the config as `timezone` (Europe/London if it's not set), written as 24-hour HH:MM. Everyone's in one place, so '9:00' must mean 9:00.

**Q24.** Should two members be allowed to share one email address (e.g. a couple), or must emails be unique and compared case-insensitively? If an organiser adds a member with an email already in use, should I refuse?

**A.** Every member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same address.

**Q25.** Can members change their own name, phone or email, or only organisers? Does an organiser need endpoints to list or edit members (the contract only has create and delete)?

**A.** I haven't thought about that. Your call.

**Q26.** Can a cancelled trip be edited or un-cancelled, and should cancelling twice be an error?

**A.** I haven't thought about that. Your call.

**Q27.** Should I validate email addresses, non-empty names and phone number formats, or accept anything non-empty? Should there be a limit on trip places (e.g. minimum 1), and can a trip be created with a start time in the past?

**A.** I haven't thought about that. Your call.

**Q28.** Should a trip carry any other details besides title, start time and places (description, meeting point, end time) that the screens will need now?

**A.** I haven't thought about that. Your call.

**Q29.** Should cancelled and past trips still appear in GET /trips, and should the list be ordered by start date?

**A.** Soonest first, with past trips left out unless someone asks for them. Cancelled trips stay in the list, marked cancelled, so nobody wonders where they went.

**Q30.** Is a single server process handling all requests sufficient (about 200 members, low concurrency), with changes applied one at a time so two simultaneous signups for the last place cannot both succeed?

**A.** How many processes is up to you. What matters is that two people asking for the last place at once never both get it. Exactly one does, and the other goes on the waiting list in order.

**Q31.** Is it fine to keep the data as plain JSON files under DATA_DIR with owner-only permissions and no encryption at rest? Is the club expected to stay at about 200 members and a handful of trips, or could it grow to multiple clubs or much larger volumes so that storage might later need to be swapped for a database?

**A.** That's up to you.

**Q32.** If the outbox or data folder is not writable, should a request fail with a 5xx and change nothing? Is a simple log of failures to stdout/DATA_DIR fine?

**A.** I haven't thought about that. Your call.

**Q33.** Should the server record an audit log of organiser actions (creating or deleting members, cancelling trips) for the club's own review, with no tokens in it?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who, what and when, and organisers can read it at `GET /log`. When a member says 'I never dropped out', someone has to be able to check.

**Q34.** Should the system keep past trips and their signup history indefinitely, or may old data be removed after some time?

**A.** Keep them. The club wants its trip history.

**Q35.** Is plain HTTP on 127.0.0.1 acceptable, with HTTPS provided by something in front of it when deployed?

**A.** That's up to you.

**Q36.** Might notifications later go through other channels (SMS, push, WhatsApp), so the sending side should be pluggable?

**A.** How mail is sent should be swappable by a setting, `MAIL_SENDER`, naming a Python module with `send(message)`. The default writes to the outbox. The club will move to a mail service later. Other channels I haven't thought about.

**Q37.** Do you expect other kinds of signup limits or rules later (signup deadlines, member-only/level restrictions, guests, max trips per member), or is it purely 'places' for now?

**A.** Guests, yes. A member may bring one named guest per trip, sent as `guest_name`, and the guest takes a place. Partners come along, but more than one would crowd members out. The other rules I haven't thought about.

**Q38.** Will the member record likely grow more fields later (emergency contact, dietary needs, membership expiry), so that members should be stored in an extensible way?

**A.** I haven't thought about that. Your call.

**Q39.** In the last 24 hours before a trip, a freed or newly added place is not handed out automatically. What happens to it? Does it stay open for whoever signs up next, does an organiser pick someone from the waiting list (and through which call, e.g. `POST /trips/{id}/offer` with `member_id`), or is the first waiting person made an offer (the `offered` state in `me`) that they must accept? If it is an offer, how long does it last before it expires?

**A.** Nobody gets moved and the organiser doesn't pick. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before may never see it, and then the seat goes empty. The offer stays open until the trip starts.

**Q40.** If a member signs up with a guest and only one place is left, should member and guest be treated as one request (both go on the waiting list, and a waiting member with a guest needs two free places)? Or may the member take the last place and the guest wait? When a freed place opens and the first person waiting has a guest, do they need two places, or does the next person get it?

**A.** One booking: the member and the guest go together, so if only one place is left they both wait. The guest never holds a place alone. When one place frees and the first booking waiting is a pair, the next single person gets it and the pair stays first in line. An empty seat is worse than a skipped turn.

**Q41.** Which events should send an email, and to whom? Proposal: to the member for signed up, put on the waiting list, promoted or offered a place, dropped out, and any of these done by an organiser on their behalf. To everyone going or waiting for a cancellation and for a changed start time. None for member removal and none when a waiting position merely improves. Should organisers also be emailed, for example when a trip fills up or when someone drops out in the last 24 hours (when the place isn't handed on automatically), and to which address? What should be added or removed?

**A.** What matters most is that every mail is plain text and replies go to a real person, the trip's contacts, in `reply_to`. No 'no-reply'. Members reply to emails, and a person has to get them. Ask me about specifics.

**Q42.** Who are the 'trip's contacts' that go in `reply_to`? Should each trip carry one or more contact emails set by the organiser (e.g. a `contacts` list in POST /trips), defaulting to the organiser who created it if none are given? Or should it be the organisers' own addresses, or one fixed club-wide address in the config (e.g. ORGANISER_EMAIL)? Members would see these addresses, so is that OK?

**A.** Each trip has a list of `contacts` chosen from the organisers. It starts as the organiser who made the trip and can be changed with `PATCH /trips/{id}`. Replies go to all of them. If none is left, replies go to `club_contact` in the config.

**Q43.** If an organiser moves a trip's start time, should the reminder be rescheduled to two days before the new time? Should everyone going get a fresh reminder if one was already sent (my default: resend only if the new reminder time hasn't passed yet), or does 'exactly once' mean never again for that trip? If a trip is already inside the 2-day window when someone gets a place later (e.g. is promoted), should their reminder be sent at once?

**A.** Moving the start time and rescheduling, I haven't thought about. Your call. If someone gets a place after the reminder time has passed, send them the reminder at once, one time.

**Q44.** Can a cancelled trip still be edited? Should sign-ups and drop-outs on a cancelled trip be refused with a 4xx and a plain message, and should cancelling an already cancelled trip simply return 200? (My default: refuse both, return 200 on repeat cancel, and no un-cancel.)

**A.** I haven't thought about that. Your call.

**Q45.** When an organiser signs someone up or drops them out for a member inside the last 24 hours, does the organiser bypass the lock? Can they assign a place directly even when the trip is full?

**A.** I haven't thought about that. Your call.

**Q46.** If sending an email fails (outbox not writable, or the mail service down later), should the sign-up or drop-out still stand with the mail retried later, or should the whole request fail and change nothing? I would keep the change and retry the mail. Is that right?

**A.** Yes, the sign-up or drop-out still stands. It mustn't be lost because the mail is down. Keep the failed mail and let organisers list failures at `GET /mail/failures`. Retrying I haven't thought about.

**Q47.** Can a member add, change or remove their guest after signing up? When a member drops out, does their guest always leave with them?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. Changing or removing one I haven't thought about. When the member drops out, the guest always goes with them, because a guest never holds a place alone.

**Q48.** Should the guest's name be visible only to organisers, or also to the members who are going, shown like other names as first name and initial?

**A.** I haven't thought about that. Your call.

**Q49.** May organisers sign up for trips as walkers and take a place like anyone else? (My default: yes.)

**A.** I haven't thought about that. Your call.

**Q50.** What can organisers do with members through the API? Should they be able to list members (e.g. GET /members) and edit a member's name, phone or email, while members cannot edit their own details? Should they be able to promote and demote other organisers via PATCH /members/{id}, with the last organiser unable to be removed or demoted? (My default: yes to all.)

**A.** I haven't thought about that. Your call.

**Q51.** Should `GET /log` also record members' own sign-ups and drop-outs (who, what, when), not just organiser actions? Your 'I never dropped out' example suggests yes. Should it also show automatic actions such as promotions and reminders, and should it be limited or paged?

**A.** What I need is anything an organiser does for someone else, or to a trip, with who, what and when. Members' own actions, automatic ones and paging I haven't thought about. Your call.

**Q52.** Once a member is switched off, may an organiser later add a new member with the same email address, or switch the old one back on? Or does the old record keep that address for good?

**A.** I haven't thought about that. Your call.

**Q53.** Because only three login links per address per hour are sent, someone could use up a real member's three and leave them unable to log in for that hour. Is that acceptable, or should organisers have a way to send a member a link regardless of the limit?

**A.** I haven't thought about that. Your call.
