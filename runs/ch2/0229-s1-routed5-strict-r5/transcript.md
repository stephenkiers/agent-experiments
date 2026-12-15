# Questions put to the client, and the client's answers

**Q1.** When a member with a place drops out and people are waiting, should the first waiting person be promoted automatically and emailed straight away?

**A.** Yes, the first person waiting gets the place automatically and is emailed. It's fair and it's no work for the organiser.

**Q2.** If an organiser raises `places` on a trip with a waiting list, should enough people be promoted immediately, in order, and should each get a promotion email?

**A.** Yes, they move up by the normal rules, in order, and each gets an email.

**Q3.** If an organiser lowers `places` below the number currently going, should the change be refused, or should the latest signups be moved to the waiting list (with an email to them)?

**A.** Neither. Nobody is removed. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** When a member is deleted, should their places on future trips be released and the next waiting people promoted and emailed? Should the deleted member get an email?

**A.** Yes, their places on future trips are freed and passed on to whoever's waiting, with the usual emails. The removed member gets no email.

**Q5.** When a member is deleted, should their data be erased entirely (signups, waiting entries, tokens, sessions, name in past emails) or may anonymised attendance history be kept? Can the same email re-register later as a fresh person?

**A.** They're switched off, not erased. Past trips still show them, because the club wants its history. As for the same address coming back later, nobody registers themselves, but beyond that I haven't thought about it. Your call.

**Q6.** Should a deleted member's sessions and unused login links stop working immediately? Should the same apply to the old address when an organiser changes a member's email?

**A.** A removed member can't log in any more. I haven't thought about what happens to the old address when an organiser changes a member's email. Your call.

**Q7.** How long is a login link valid, is it single-use, and does requesting a new one invalidate the earlier one?

**A.** Seven days, and it can be used more than once, because members open mail days late and click twice. Whether a new link cancels the earlier one I haven't thought about. Your call.

**Q8.** How long does a session last, and does logging in again end earlier sessions?

**A.** Staying logged in lasts 90 days. Whether logging in again ends earlier sessions I haven't thought about. Your call.

**Q9.** What should POST /login/request return for an email that isn't a member: 200 with no email sent (so membership isn't revealed), or an error?

**A.** The same reply whether or not the address belongs to a member, same status and same body, and no email sent to a stranger. Otherwise anyone can find out who's in the club.

**Q10.** When an organiser cancels a trip, should everyone going or waiting get an email, should reminders stop, and should further signups and dropouts be refused?

**A.** Yes, everyone signed up or waiting gets an email, and the trip stays in the list marked `cancelled: true`. A trip that vanishes makes people phone. Stopping reminders and refusing sign-ups after that I haven't thought about. Your call.

**Q11.** How long before a trip starts should the reminder be sent (e.g. 24 or 48 hours)?

**A.** Neither. Two days before, at 09:00 club time, set in the config as `reminder_days` and `reminder_hour`. Two days gives time to fill a freed place before the last day.

**Q12.** Should reminders go only to members who are going, or to the waiting list as well?

**A.** Only to people with a place, and it says how to drop out.

**Q13.** If a trip is created, rescheduled, or someone signs up or is promoted when the start is already inside the reminder window, should a reminder be sent immediately, skipped, or replaced by the normal confirmation/promotion email?

**A.** If someone gets a place after the reminder time has passed, send them the reminder at once, one time. I haven't thought about trips created or rescheduled inside that window. Your call.

**Q14.** If an organiser changes `starts_at` (or the title) after reminders were scheduled or sent, should the reminder be rescheduled or resent, and should everyone going or waiting be emailed about the change?

**A.** I haven't thought about that. Your call.

**Q15.** Should signups close at the trip's start or at an earlier cutoff, and should dropping out be refused after the start or cutoff? Can members sign up for a cancelled trip?

**A.** Sign-ups close at the start, with no earlier cutoff. Dropping out after the start is refused with a plain message saying the trip has started, and they stay listed as going. I haven't thought about cancelled trips. Your call.

**Q16.** Can organisers create other organisers (POST /members with `organiser: true`) and promote or demote members later? If so, who may do it?

**A.** I haven't thought about that. Your call.

**Q17.** Can an organiser delete or demote themselves, the last remaining organiser, or the first organiser set by ORGANISER_EMAIL? What should happen?

**A.** I haven't thought about that. Your call.

**Q18.** Should an organiser be able to sign up and appear in the going list like any member, and can an organiser sign up or drop out another member on their behalf?

**A.** An organiser can sign a member up or drop them out on their behalf by sending `member_id`, and the member is emailed, because some members phone. Whether organisers sign themselves up like anyone else I haven't thought about. Your call.

**Q19.** If a member signs up for a trip they already have a place on or are waiting for, should it be refused (4xx) or return their current status? What should dropping out of a trip they aren't on, or are only waiting for, do? When a waiting member drops out, should those behind move up and be notified?

**A.** No error. Signing up again succeeds with a 200 and returns their current state, including whether they're waiting and their position. Dropping out of a trip they're not on also succeeds and returns the current state. They click twice, and an error makes them phone. Whether people behind a waiting member get notified when they move up I haven't thought about. Your call.

**Q20.** If a member drops out and later signs up again, do they go to the back of the waiting list or does their earlier position count?

**A.** They go to the back.

**Q21.** If a promoted waiting member cannot be emailed (deleted, or no email on file), should we silently skip to the next person? Is an email always required for members?

**A.** Every member has their own address. I haven't thought about a promoted member who can't be emailed. Your call.

**Q22.** Should the same member signing up twice at once, or two members competing for the last place, be resolved so exactly one wins, with order of arrival deciding?

**A.** Yes, exactly one gets the last place and the rest wait in order of arrival. A double-booked seat strands someone.

**Q23.** Should POST /trips and PATCH refuse a `starts_at` in the past, a badly formatted time, an empty title, or `places` that is 0, negative or non-integer?

**A.** I haven't thought about that. Your call.

**Q24.** Can an organiser edit or cancel a trip that is already cancelled or has already started (including past trips), or should that be refused?

**A.** I haven't thought about that. Your call.

**Q25.** Should GET /trips list cancelled and past trips, include a `cancelled` flag or status field, and show members their own status? Should `places_taken` count only those going, excluding the waiting list?

**A.** Cancelled trips stay in the list with `cancelled: true`, and past trips are left out unless asked for, soonest first. A member sees their own status as `me` on the trip. `places_taken` counts places held, not the waiting list, and a booking with a guest counts as 2.

**Q26.** What status codes should be used for a missing, expired or invalid session, a member attempting an organiser-only action, and an unknown trip or member id (401, 403, 404)?

**A.** That's up to you.

**Q27.** Should login requests be rate-limited per email address (e.g. 5 per hour) to prevent email flooding?

**A.** Yes, but three per address per hour, not five. The reply stays the same either way, and requests for addresses that aren't members count too.

**Q28.** If the server restarts or the clock jumps past several reminder times at once, should every missed reminder still be sent exactly once?

**A.** Yes, each reminder is sent exactly once.

**Q29.** Which emails should members receive for their own actions: a confirmation when they get a place immediately, a position email when they join the waiting list, a confirmation when they drop out, and a welcome email on account creation (and what should it say)?

**A.** I haven't thought about that. Your call.

**Q30.** Should emails be plain-text English signed with the club name (what is it?), include trip title and start date/time, and in which time zone should times be shown (UTC, clearly labelled)?

**A.** Plain text, with the club name from `club_name` in the config. Times go in the club's own time zone, set once as `timezone` (Europe/London if unset), not UTC, written as 24-hour HH:MM. Everyone's in one place, so 9:00 has to mean 9:00.

**Q31.** Should organisers be notified by email (all organisers or only the trip's creator) when someone signs up or drops out, a trip fills up, the waiting list changes, or a member's removal affects trips?

**A.** I haven't thought about that. Your call.

**Q32.** Should trips have a meeting-point/location field, and should the reminder include it along with organiser contact details?

**A.** I haven't thought about that. Your call.

**Q33.** Is each trip owned by its creating organiser, or can any organiser edit, cancel and view attendees of any trip? What happens to trips created by an organiser who is deleted?

**A.** Any organiser can do anything on any trip. Each trip has `contacts`, a list of organisers that starts as whoever made it and can be changed with PATCH. If none are left, replies go to the `club_contact` in the config.

**Q34.** Who can see what: should members see who else is going (names only) or just counts and their own status, should organisers see phone numbers only on upcoming trips, and should there be a GET /members listing or export for organisers, with any restriction or logging?

**A.** Phone numbers and full names are for organisers only, because they mustn't get around. A member with a place sees the others going as first name and initial, like "Mary O.", and a member without a place sees only how many are going. Ask me about specifics.

**Q35.** Should members be able to view, export, edit or delete their own record (e.g. GET /me), or only organisers?

**A.** I haven't thought about that. Your call.

**Q36.** Should the system have data-retention rules: how long to keep past trips and attendee lists, cancelled trips with their signups, outbox email files (which contain names, addresses and login links), and an audit log of organiser actions?

**A.** I haven't thought about that. Your call.

**Q37.** Should creating a member with an email that already exists (ignoring upper/lower case) be refused with 4xx, and is the email the unique identifier for a member?

**A.** Yes, refuse it. Every member has their own address, and addresses are compared ignoring case and spaces.

**Q38.** How does a member add a guest to a booking, given the signup body is just `{}` (for example a `guests` or `guest: true` field)? Can a guest be added or removed after signing up, and do guests count in `places_taken` and appear in the `going` entries that organisers see (for example a `guests` field on each person)?

**A.** A member can bring one named guest per trip by putting `guest_name` in the sign-up body, because partners come along and more than one crowds members out. The guest takes a place, so a booking with a guest counts 2 in `places_taken`, and in the organiser's `going` list the entry has `guest_name`. I haven't thought about adding or removing a guest after signing up. Your call.

**Q39.** If a booking with a guest needs 2 places but only 1 is free, should that booking wait in its turn, or should it take the 1 place and leave the guest waiting? And should a single person behind it be allowed to jump ahead and take the free place?

**A.** The member and guest wait together and keep first place in the line. The guest is never left waiting alone. A single person behind them goes ahead and takes the one free place, because an empty seat is worse than a skipped turn.

**Q40.** When a trip is over-full after places are lowered and someone drops out, should the waiting list stay frozen until places_taken falls below `places`, so nobody is promoted while it is still at or over capacity?

**A.** Yes. Nobody moves up until the number going is below the places, and the organiser sorts out the over-full trip.

**Q41.** What should the reminder tell people to do to drop out: use a particular web address (what is it, and does it have a page per trip?), or contact the trip's organiser by email or phone?

**A.** The reminder has to say how to drop out. Exactly how, whether a web address or a contact, I haven't thought about. Your call.

**Q42.** Should the emails name the trip's contacts and give their details, and if so which of name, email address and phone number may go into a member's email?

**A.** I haven't thought about that. Your call.

**Q43.** Where are the config values (`reminder_days`, `reminder_hour`, `club_name`, `timezone`, `club_contact`) kept (for example `DATA_DIR/config.json` or environment variables), and should they be re-read while the server runs? What are the club's name and contact address to use as defaults, and is `club_contact` just an email address?

**A.** They're kept in `DATA_DIR/config.json` and read when the server starts, not in code, because the numbers will be argued about at the next committee meeting. `club_contact` is just an email address, and `timezone` is Europe/London if it isn't set. I haven't thought about a default club name or contact address. Your call.

**Q44.** Can organisers make other members organisers (POST /members with organiser:true, or a later promote/demote), and may any organiser do so or only the first one from ORGANISER_EMAIL? Can an organiser delete or demote themselves, must the club always keep at least one organiser, and can any organiser edit a trip's contacts (including removing other organisers) or only the organisers listed as its contacts?

**A.** Any organiser can do anything on any trip, and that includes changing its `contacts` with PATCH. Making other members organisers, demoting people, and whether the club must always keep at least one organiser I haven't thought about. Your call.

**Q45.** When an organiser is removed or leaves, should they be taken off every trip's contacts automatically, with their trips passing to the other organisers, replies going to club_contact when no contact is left, and the other organisers emailed about trips left with no contacts?

**A.** When a trip has no contacts left, replies go to the `club_contact` in the config. Any organiser can already act on any trip. Taking a removed organiser off contacts automatically, and emailing the others about it, I haven't thought about. Your call.

**Q46.** Should organisers be emailed when a trip they are a contact for fills up, or when someone drops out, or is it no organiser emails at all?

**A.** I haven't thought about that. Your call.

**Q47.** When a member or organiser is removed or has their email address changed, should the old address stop working for login immediately (old links and sessions dead), and may that address later be reused by a new member? If a removed member's address is added again, should it be a brand-new member with separate history or should the old record be switched back on?

**A.** A removed member can't log in any more. What happens to an old address after an email change, and whether a removed member's address can come back as a new member or a switched-back-on one, I haven't thought about. Your call.

**Q48.** Should a deleted member's personal details (phone number and email) be wiped while their name stays on past trip attendance, or should the full record stay, only switched off? Does a deleted member have a right to full erasure, who handles that request, and should the tool support it (for example replacing their name on past trips with 'Former member')?

**A.** They're switched off, not erased, and past trips still show them, because the club wants its history. I haven't thought about wiping their details or full erasure requests. Your call.

**Q49.** How long should past trips, their attendee lists (names and phone numbers), cancelled trips' signups, and outbox email files (names, addresses, login links) be kept before automatic deletion, or is keeping them forever fine? May login-link emails be deleted sooner once the link has expired?

**A.** I haven't thought about that. Your call.

**Q50.** Who should be able to see phone numbers: should an organiser see them on past trips' attendee lists or should they be hidden once the trip is over, and should organisers be able to export the full member list with phone numbers (e.g. GET /members) or only see them per trip?

**A.** Phone numbers are for organisers only, because they mustn't get around. An organiser can take everything out as one JSON file with `GET /export`, since the club must be able to leave. Hiding phone numbers on past trips or adding a separate member list I haven't thought about. Your call.

**Q51.** Should members be able to see and correct their own stored details (name, phone, email) via a GET/PATCH /me, or is that organiser-only for now?

**A.** I haven't thought about that. Your call.

**Q52.** Should the server keep a record of organiser actions (who added or deleted a member, cancelled a trip, signed someone up on their behalf, viewed attendee phone numbers), and if so how long should it be kept and who may read it?

**A.** Yes. When an organiser acts for someone else or on a trip, such as signing someone up on their behalf or cancelling a trip, record who did what and when, and let organisers read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check. How long to keep it, and logging who viewed phone numbers, I haven't thought about. Your call.
