# Questions put to the client, and the client's answers

**Q1.** When a place opens up (a member drops out or an organiser raises places), should the first waiting person be promoted automatically, in strict first-come order, and emailed right away? Or should an organiser approve it, or the person be offered the place with a time limit to accept?

**A.** Automatically, to the first person waiting, and they get an email. It's fair and it's no work for the organiser.

**Q2.** If an organiser lowers a trip's places below the number already going, should everyone stay in (with sign-ups simply closed), should the latest sign-ups move to the waiting list (with emails), or should the change be refused?

**A.** Everyone stays in. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q3.** How long should a login link stay valid, should it be single-use, and how long should a session last before the member must log in again? Should these lifetimes be configurable? (Suggested defaults: 15 minutes single-use, 30 days.)

**A.** Not 15 minutes. A link works for 7 days and can be used more than once, and staying logged in lasts 90 days, because members open mail days late and click twice. Whether those lifetimes are configurable, I haven't thought about that. Your call.

**Q4.** If someone requests a login link for an email that isn't a member, should the server still reply 200 as it does for members and send nothing, so outsiders can't discover who is in the club?

**A.** Yes. The reply should be exactly the same whether or not the address belongs to a member, otherwise anyone can find out who's in the club.

**Q5.** When an organiser deletes a member, should they be removed from all trips and waiting lists (freeing places and promoting others), and should their sessions and login links stop working immediately?

**A.** They aren't deleted, they're switched off. They can't log in any more, their places on future trips are freed and passed on to whoever's waiting, and past trips still show them. They don't get an email about it.

**Q6.** When a member is deleted, should their personal data be erased entirely (privacy-style erasure), or should they only be deactivated and their history kept (attendance, dropouts and when) for later reporting?

**A.** Switched off, not erased. The club wants its trip history kept.

**Q7.** Can organisers make other members organisers or demote them through the API, beyond the first one from ORGANISER_EMAIL? Should the last remaining organiser be protected from deletion, and can an organiser delete themselves?

**A.** I haven't thought about that. Your call.

**Q8.** Should each email address belong to only one member, with duplicates refused with an error and emails matched ignoring upper/lower case?

**A.** Yes. Every member has their own address, compared ignoring case and spaces, and a second member with the same address is refused.

**Q9.** Should GET /trips show past and cancelled trips to ordinary members (with a status field marking cancelled ones), or only upcoming trips?

**A.** Past trips are left out unless someone asks for them. A cancelled trip stays in the list marked `"cancelled": true`, because a trip that vanishes makes people phone.

**Q10.** Should signing up be refused, with a clear error, for trips that have already started or been cancelled? Should dropping out after the start be allowed, and should organiser edits to past trips be refused?

**A.** Yes, nobody can sign up once a trip has started. Dropping out after the start is refused too, with a plain message saying the trip has started, and they still show as going. Sign-ups to cancelled trips and edits to past trips I haven't thought about. Your call.

**Q11.** When an organiser cancels a trip, should everyone going and waiting be emailed, and should the trip stay visible in the list marked as cancelled?

**A.** Yes to both. It stays in the list marked `"cancelled": true`, and everyone signed up or waiting gets an email. A trip that vanishes makes people phone.

**Q12.** If a trip's start time is changed, should going and waiting members be emailed, and should the reminder move to the new time automatically (and be sent again if it was already sent)?

**A.** I haven't thought about that. Your call.

**Q13.** How long before a trip should the reminder go out (e.g. 24 hours), and should it go only to people going or also to those waiting? Might lead times later differ per trip or per member, or be several reminders?

**A.** One reminder, 2 days before at 09:00 club time, and only to people with a place. It should say how to drop out. Two days leaves time to fill a freed place before the last 24 hours. The days and hour go in the config as `reminder_days` and `reminder_hour`. Per-trip or several reminders I haven't thought about.

**Q14.** Which events should trigger an email to a member: sign-up confirmed, put on waiting list, promoted, dropped out, trip cancelled, time changed, removed from the club? Please confirm or adjust this list, and say whether members can opt out of some of them.

**A.** The one that matters most is that anyone given a place gets an email straight away. Ask me about specifics.

**Q15.** Should emails contain only the trip title and time, with no other members' personal details?

**A.** I haven't thought about that. Your call.

**Q16.** Should ordinary members see who else is going on a trip, or only the counts, with names and phone numbers shown to organisers only?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because the committee doesn't want phone numbers getting around.

**Q17.** Should a member see their own status on a trip (going, waiting and position, or not signed up) when viewing it or the trip list?

**A.** Yes. When a member reads a trip they see their own state in `me`: going, waiting with their own `position`, offered, or none. They aren't shown how long the waiting list is or who's on it. Organisers see all of it.

**Q18.** If someone already going or waiting signs up again, should that be an error or just return their current status? Likewise, should dropping out when not signed up be an error or a harmless success?

**A.** Not an error. Both just succeed with a 200 and the current state, same as the first time. They click twice, and an error makes them phone.

**Q19.** If a member drops out and later signs up again, should they go to the back of the waiting list as a new sign-up?

**A.** Yes, back of the queue.

**Q20.** Can an organiser sign a specific member up to a trip, or remove them from one, on their behalf, or can members only act for themselves?

**A.** Yes, an organiser can sign a member up or drop them out by sending `member_id`, and the member gets an email. Some members phone rather than use it. A member can't do it for someone else.

**Q21.** Should there be a sign-up deadline or a cutoff for dropping out (e.g. none within 24 hours of the trip), or can people drop out any time before it starts?

**A.** No deadline. They can drop out any time before the trip starts. The late rule deals with places freed in the last day.

**Q22.** Must all data survive a server restart or crash, including waiting lists and pending reminders? Should a reminder that came due while the server was down be sent on restart, and never sent twice?

**A.** Yes, a confirmed sign-up must survive the server being killed. A lost sign-up strands someone. Each reminder goes out exactly once, restart or not.

**Q23.** Should login requests be rate-limited (e.g. a few per email per hour, plus a per-IP cap) to prevent email flooding and token guessing?

**A.** Yes, at most 3 login links per email address per hour, counting addresses that aren't members too, and the reply looks the same either way. A per-IP cap I haven't thought about. Your call.

**Q24.** Must a trip's starts_at be in the future when created or changed, and should places of zero or less be refused?

**A.** I haven't thought about that. Your call.

**Q25.** Can organisers also sign up for trips like normal members?

**A.** I haven't thought about that. Your call.

**Q26.** Should members be able to view or edit their own profile (name, phone, email), or is that organiser-only for now?

**A.** I haven't thought about that. Your call.

**Q27.** Should members have stable numeric ids separate from email, so an email change doesn't lose their signup history?

**A.** That's up to you.

**Q28.** Should there be a limit on how many trips a member can be signed up for at overlapping times, or any other per-member limit?

**A.** I haven't thought about that. Your call.

**Q29.** Should members be told when their waiting-list position changes because people ahead dropped out, or only when they get a place?

**A.** I haven't thought about that. Your call.

**Q30.** When someone is promoted close to the trip start, should the email say anything special, such as a note that it's too late to drop out?

**A.** In the last 24 hours nobody is moved up automatically. Everyone waiting gets an email and the first to accept gets the place, with `POST /trips/{id}/accept`. Someone moved up an hour before might never see it, and the seat would go empty.

**Q31.** Do you expect to outgrow file-based storage (e.g. to a database, or from 200 to 2,000 members and many trips)? Is it fine to put storage behind a replaceable interface?

**A.** That's up to you.

**Q32.** Will emails later need to go through a real mail service rather than outbox files, and is it fine to keep sending behind a swappable interface?

**A.** Yes, the club will move to a mail service later. Make it a setting: `MAIL_SENDER` names a Python module with `send(message)`, and by default it writes to the outbox.

**Q33.** Will other systems (such as the screens) need to be notified of changes through webhooks or an events feed, or is email enough?

**A.** I haven't thought about that. Your call.

**Q34.** Might there be more roles later (e.g. a trip leader who manages only their own trips, or members in several groups)? Should roles be modelled as a list rather than a single organiser flag?

**A.** For now any organiser can do anything on any trip. How you model roles is up to you.

**Q35.** Will the club want rules that vary per trip later (members-only vs guests, sign-up windows, per-member limits), or guests/plus-ones taking more than one place? Or should every trip work the same way?

**A.** Every trip works the same way. The numbers live in `DATA_DIR/config.json` so the committee can change them. A member brings at most one guest, named with `guest_name`, and that guest takes one place.

**Q36.** Is extra information likely to be added later, for members (emergency contact, dietary needs, membership expiry) or for trips (difficulty, location, cost, meeting point, payment)? May I store these as extensible records?

**A.** That's up to you.

**Q37.** Do organisers need an audit trail of who changed what (trip edits, cancellations, member deletions)?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q38.** Should I add pagination and filters on GET /trips (e.g. upcoming only, past) and version the API (e.g. a /v1/ prefix) now?

**A.** That's up to you.

**Q39.** Will emails need different wording or languages later, and should organisers be able to edit email templates?

**A.** The wording of each kind of mail lives in its own file under `templates/`, so the secretary can reword them without touching code. Other languages I haven't thought about.

**Q40.** Is it okay to log events and errors to stderr only, with no personal data such as emails or tokens, and should outbox files be kept indefinitely?

**A.** Logging is up to you. How long to keep the outbox files I haven't thought about. Your call.

**Q41.** Which time zone is 'club time' for the 09:00 reminder (for example Europe/London), should it follow daylight saving, is it the same for every trip, and should it be a config.json setting?

**A.** One zone for the whole club, set once in `config.json` as `timezone`, an IANA name like `Europe/London`, which is the default if it's left out. Being a proper zone name, it follows the clocks when they change. It's the same for every trip and for everything sent and shown, because everyone is in one place and "9:00" has to mean 9:00.

**Q42.** If a member signs up with a guest and only one place is left, should the request be refused, should both go on the waiting list as a pair, should the member get the place while the guest waits, or should the member get the place without the guest?

**A.** They go on the waiting list together as a pair, with the guest named in `guest_name`. A guest never holds a place or waits on their own, so the member doesn't go ahead without them.

**Q43.** How should a guest be handled after sign-up? Can a guest be added, changed or removed later without the member losing their place or queue position? Can a member on the waiting list bring a guest? If the member drops out, does the guest go too? Does the guest count in places, emails and reminders, and what do organisers and other members see of the guest (full name, 'Firstname I.', or only a count)?

**A.** A member on the waiting list can bring a guest, and the two wait together as one booking. If the member drops out, the guest goes too, because a guest never holds a place alone. A booking with a guest counts 2 in `places_taken`, and in the organiser's `going` and `waiting` lists the entry carries `guest_name`. Adding, changing or removing a guest later, guests in emails and reminders, and what other members see of a guest I haven't thought about. Your call.

**Q44.** In the last 24 hours before a trip, when a place is free and people are waiting, should the 'first to accept gets it' email go to everyone waiting? Should it go out automatically if the trip enters that window with a place already free? Does the offer stay open until the trip starts or the places are filled, with no per-person expiry? Do several free places, places freed by an organiser, and places added by raising capacity follow the same rule? Are remaining people told when it is full? Can someone not on the waiting list, or someone who joins the list during an open offer, take a place?

**A.** Yes, everyone waiting gets the email, and the first to call `POST /trips/{id}/accept` gets the place. The offer stays open until the trip starts, with no per-person expiry. If a place is still empty `empty_place_alert_hours` before the start (6 unless changed), the organisers get an email. Raising the places works by the same normal rules, and as soon as a place is taken, everyone else who was offered it is emailed that it's gone. Someone who isn't waiting is told plainly that the place has gone. A trip entering the window with a place already free, several free places, and people joining during an open offer I haven't thought about. Your call.

**Q45.** When someone calls accept for a place and it has already been taken, or they are not on the waiting list, should the reply be a plain 200 with their current state or an error, and what should `me` show for them?

**A.** Not a 200. They're told plainly that the place has gone, as a refusal with a readable `message`. If the person who won calls accept again, that just succeeds. What `me` shows for them afterwards I haven't thought about. Your call.

**Q46.** If a trip is created or moved, or someone gets a place (sign-up, promotion or accept), after the reminder time has already passed but before the start, should they get the reminder immediately or none? Should a reminder missed while the server was down be sent on restart only if the trip is still in the future? Should cancelled trips never send reminders?

**A.** Someone who gets a place after the reminder time has passed gets the reminder at once, one time. Each reminder goes out exactly once, restart or not. A trip created or moved after the reminder time, the still-in-the-future check, and cancelled trips I haven't thought about. Your call.

**Q47.** If an organiser changes a trip's start time, should going and waiting members be emailed? Should the reminder move to the new time and be re-sent if it has already gone out? Should a trip moved into or out of the 24-hour late window switch mode automatically?

**A.** I haven't thought about that. Your call.

**Q48.** If an organiser signs a member up to a trip that is full, should the member go on the waiting list like anyone else, or be refused?

**A.** They go on the waiting list like anyone else and get their position. A full trip is a full trip, whoever does the signing up.

**Q49.** When a member is switched off, should their login links and sessions stop working immediately, and should a login request for their address behave exactly like an unknown address (same 200, no email)? Does their email address stay reserved forever or can it be reused or the member reactivated? Can a member's email, name or phone be changed later by the member or an organiser, and should old links and sessions survive an email change?

**A.** They can't log in any more once they're switched off. A link request for their address gets exactly the same reply as for any other address. Reusing the address, reactivating them, and changing a member's details or what happens to their links after an email change I haven't thought about. Your call.

**Q50.** Should organisers be able to make other members organisers or demote them through the API (organisers only, audit-logged), should the last remaining organiser be protected from demotion or deactivation, and should roles be modelled as a set of role names so a trip-leader role can be added later?

**A.** Making or demoting organisers, and protecting the last one, I haven't thought about. Your call. How you model roles is up to you.

**Q51.** What may each audience see? Do members who hold a place see 'going' names (first name and initial) while waiting or offered members see only counts? Can organisers see other members' emails and phone numbers beyond the trip lists? Should emails ever include other members' names or phone numbers?

**A.** Yes. A member with a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because the committee doesn't want phone numbers getting around. What organisers see beyond the trip lists, and other members' details in emails, I haven't thought about. Your call.

**Q52.** If sending an email fails (for example MAIL_SENDER raises an error), should the sign-up or drop-out still succeed, and should the email be retried automatically, and how often and for how long?

**A.** The sign-up or drop-out still succeeds. A sign-up mustn't be lost because the mail is down. The failed mail is kept, and organisers can list failures at `GET /mail/failures`. Retrying I haven't thought about. Your call.

**Q53.** Which settings should live in DATA_DIR/config.json beyond reminder_days and reminder_hour (24-hour late window, guest limit, login link and session lifetimes, login rate limit, club timezone), what should the key names be, should changes take effect without a restart and move unsent reminders, and should the server fall back to defaults or refuse to start if the file is missing or invalid?

**A.** The settings are `club_name`, `timezone`, `reminder_days`, `reminder_hour`, `late_window_hours`, `guest_limit`, `empty_place_alert_hours`, `claim_hours` and `club_contact`. They're all optional with defaults, and they're read at start, so a change needs a restart. A broken file or an unknown time zone means the server refuses to start, with one plain line and a non-zero exit, never a silent fallback. Link and session lifetimes, the rate limit, and moving unsent reminders I haven't thought about. Your call.

**Q54.** Should the 3-links-per-hour login limit return a 429 or an identical 200 with no email? Should there also be per-IP caps on login requests and failed-token attempts? Does a new link request invalidate earlier links? May login tokens and sessions be stored only as hashes, and should tokens appear only in the login email body and never in logs?

**A.** The same 200 as always, and no email, so nobody can tell. Per-IP caps and whether a new link cancels the old ones I haven't thought about. Your call. How tokens are stored and kept out of logs is up to you.

**Q55.** What should the audit log (GET /log) contain (actor, time, action, target ids, before/after values), should it be filterable and include members' own actions, and how long should the log, outbox files, past trips and switched-off members be kept? Also, if data on disk is damaged after a crash, should the server refuse to start or use the last good backup, and who handles backups and exports of DATA_DIR?

**A.** The log records who did what to whom and when, at `GET /log`, with `at`, `by`, `action`, `member` and `trip_id`. Someone has to be able to check when a member says "I never dropped out." Before and after values, filtering, members' own actions, how long things are kept, damaged data and who does backups I haven't thought about. Your call.
