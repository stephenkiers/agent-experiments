# Questions put to the client, and the client's answers

**Q1.** When a place opens up on a full trip (someone drops out), should the first person on the waiting list be promoted automatically and emailed, or should an organiser confirm it, or should it be an offer that the person must accept within a deadline (and how long)?

**A.** Promote automatically. The first person waiting gets the place and is emailed. It's fair and it's no work for the organiser.

**Q2.** When an organiser lowers a trip's places below the number already going, should everyone going keep their place (the trip just shows as over-full and takes no new signups), or should the most recent signups be moved back to the waiting list (and emailed), or should the change be refused?

**A.** Everyone keeps their place. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q3.** When a member is deleted or removed, should they be taken out of all trips they are going on or waiting for (freeing places and promoting the next waiting person with an email), should their sessions and login links stop working immediately, and should the removed member be emailed?

**A.** Switch them off rather than delete them. Their places on future trips are freed and passed on in the normal way, and past trips still show them. They can't log in any more. The removed member gets no email.

**Q4.** How long should a login link stay valid, should it be usable only once, and how long should a session last before the member must ask for a new link (e.g. 15-30 minutes single-use, 30 days)? Should sessions be revocable (e.g. lost device)?

**A.** Seven days, and it can be used more than once. Staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing. I haven't thought about revoking sessions. Your call.

**Q5.** Can an organiser create other organisers (organiser: true on POST /members) or promote/demote members later (and should that be recorded)? May an organiser delete themselves, and should the last remaining organiser be protected from removal?

**A.** I haven't thought about that. Your call.

**Q6.** When a trip is cancelled, should everyone going or waiting be emailed, should reminders stop, and should signups be closed for good (no reopening)?

**A.** Yes, email everyone who was going or waiting. The trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone. I haven't thought about reminders or reopening. Your call.

**Q7.** Should past and cancelled trips still appear in GET /trips (with cancelled trips clearly marked in the trip data), or should the list show only upcoming active trips?

**A.** Past trips are left out unless someone asks for them, and the list runs soonest first. Cancelled trips stay in the list marked `cancelled: true`, so nobody wonders where theirs went.

**Q8.** When someone requests a login link for an email that is not a member, should the reply still be the same 200 as for a member (with no email sent) so outsiders cannot discover who belongs, or do you want a clear error?

**A.** The same reply either way, with no mail sent to the stranger. Otherwise anyone can find out who's in the club.

**Q9.** Can members see who else is going on a trip (names, phones, emails), or only counts such as places_taken? Should personal details be visible to organisers only, with members seeing just their own details?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list of `{"name": ...}`. A member without a place only sees how many are going. Phone numbers and full names are for organisers only, because phone numbers must not get around.

**Q10.** How long before a trip should the reminder go out (e.g. 24 hours), should it go to waiting-list people as well as those going, should it be one reminder or several with a lead time that is configurable (or per member), and if the server was down or the clock jumped past that point should a late reminder still be sent as long as the trip has not started?

**A.** One reminder, 2 days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days leaves time to fill a freed place. The days and hour are settings, `reminder_days` and `reminder_hour` in the config. I haven't thought about per-member timing. Across restarts or clock jumps, each reminder goes out exactly once.

**Q11.** Should members be allowed to sign up for trips that have already started or been cancelled, or should those be refused?

**A.** Refuse trips that have started. I haven't thought about cancelled ones. Your call.

**Q12.** When an organiser raises a trip's places, should waiting people be promoted automatically in order and emailed?

**A.** Yes. They move up by the normal rules, and each one is emailed.

**Q13.** If a trip's start time is changed by an organiser, should everyone going or waiting be emailed, and should the reminder move to the new time?

**A.** I haven't thought about that. Your call.

**Q14.** Should a member see on GET /trips/{id} whether they themselves are going or waiting, and their own waiting position, without seeing other people's details?

**A.** Yes. They see their own state in `me` with a `status` of going, waiting, offered or none, plus their `position` when waiting. They aren't shown how long the list is or who's on it. Organisers see all of it.

**Q15.** Should members be able to see all the trips they are going on or waiting for (e.g. a 'my trips' call or a flag on each trip in the list)?

**A.** I haven't thought about that. Your call.

**Q16.** If a member signs up for a trip they are already going on or waiting for, should that be an error or should they just see their current status unchanged? If a member drops out and later signs up again, should they go to the back of the waiting list rather than get their old place back?

**A.** Not an error. It succeeds with a 200 and shows them where they already stand, because they click twice and an error makes them phone. Yes, someone who drops out and signs up again goes to the back.

**Q17.** If a member drops out very close to the trip start (e.g. within 24 hours), should it be allowed normally, blocked after some cutoff time, or flagged to organisers?

**A.** I haven't thought about that. Your call.

**Q18.** If the server is stopped, restarted or crashes, must all trips, signups, waiting lists, sessions, pending login tokens and not-yet-sent reminders survive, so that nothing is lost or sent twice?

**A.** A sign-up that was confirmed must survive the server being killed, because a lost sign-up strands someone. Each reminder goes out exactly once, even across a restart. I haven't thought about sessions and pending links. Your call.

**Q19.** Is it acceptable for a few requests to arrive at once (e.g. two people taking the last place), with the server handling them one at a time so places are never over-allocated?

**A.** What matters is that exactly one of the two gets the last place and the other waits in order. How you handle it is up to you.

**Q20.** Which events should trigger an email to a member (signup confirmed, waitlisted, promoted, dropout confirmed, trip cancelled, trip time changed, removed from club, places reduced)? Are there others you expect to add later?

**A.** The one that matters most to me: whoever gets a freed place is emailed. Ask me about specifics.

**Q21.** Should login requests be rate-limited per email and per client (e.g. 5 per hour per address, rejected calls getting 429) to stop email flooding and token guessing?

**A.** At most 3 links per email address per hour. That count includes addresses that aren't members. Past that, no mail is sent, but the reply stays the same rather than a 429, so it gives nothing away. I haven't thought about limits per client. Your call.

**Q22.** When a member is deleted, should their past signups, attendance history and sent emails be kept on record (so organisers can look back or report later) or erased entirely? Do you have privacy obligations (e.g. GDPR requests) so personal data must be easy to find, export and delete per member?

**A.** Keep them. A removed member is switched off, not deleted, and past trips still show them, because the club wants its trip history. I haven't thought about privacy requests. Your call.

**Q23.** What limits apply to places: can a trip have zero places, negative or non-integer values (I'd require a whole number of at least 1)? Should places_taken count only people going, not those waiting?

**A.** I haven't thought about limits on places. Your call. `places_taken` counts places held by people going, and a guest counts as a second place.

**Q24.** Should email addresses be unique across members and compared case-insensitively, with duplicates refused? Will members ever need to change their email address or have more than one, while keeping their history?

**A.** Yes. Every member has their own address, compared ignoring case and spaces, and a second member with the same address is refused. I haven't thought about changing addresses. Your call.

**Q25.** Can organisers create a trip with a start time in the past (I plan to refuse it)?

**A.** I haven't thought about that. Your call.

**Q26.** Should members be emailed when their waiting position changes or only when they get a place? Should organisers also get an email when someone signs up or drops out, or just see it on the trip page?

**A.** I haven't thought about that. Your call.

**Q27.** Do you need logs or a way to see failures (e.g. an email that could not be written), and should a failed email write block the signup or just be retried later?

**A.** A failed mail must not block the action. The sign-up still succeeds, the failed mail is kept, and organisers can list failures at `GET /mail/failures`. A sign-up mustn't be lost because the mail service is down.

**Q28.** Should I keep an audit log of organiser actions (who created, changed or cancelled trips, changed places, added or removed members, changed organiser status) for the club's own review or future disputes?

**A.** Yes. Anything an organiser does for someone else or to a trip is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q29.** Is it acceptable that data files (members, sessions, outbox with login tokens) are stored unencrypted under DATA_DIR with owner-only permissions, or do you have other retention needs (e.g. how long to keep outbox emails and data of deleted members)?

**A.** I haven't thought about that. Your call.

**Q30.** Will real email sending (SMTP, a mail service, or SMS/push) replace the outbox files later, so the outbox should be one pluggable delivery channel with a queue and retry?

**A.** Yes, we'll move to a mail service later. The way mail is sent should be swappable by a setting, `MAIL_SENDER`, naming a Python module with `send(message)`. The default writes to the outbox.

**Q31.** Should emails be stored with enough detail (member, trip, kind) to show a member their message history and to avoid duplicates after a restart? Might members later want to opt out of some kinds of email (per-member, per-kind preferences)?

**A.** I haven't thought about that. Your call.

**Q32.** Should the email wording (subjects and bodies) be easy for you to edit, e.g. templates in a file under DATA_DIR rather than in code?

**A.** Yes. The secretary will want to reword them. Put one file per kind of mail in a `templates/` folder beside `server.py`, not under DATA_DIR, and read them at start.

**Q33.** Will trips need more fields later (description, location, meeting point, price, difficulty, signup or dropout deadlines), and should unknown extra fields be stored and returned as-is without breaking existing clients?

**A.** I haven't thought about that. Your call.

**Q34.** Is a simple JSON-file store under DATA_DIR acceptable for now, or do you want something easy to back up and export (e.g. a single SQLite file) that can migrate to a bigger database later, with storage kept behind a replaceable layer?

**A.** The store is up to you. What I need is that an organiser can take everything out as one JSON file with `GET /export`, and a new server can start from it with `IMPORT_FILE`. The club must be able to leave.

**Q35.** Will other roles be needed later (e.g. trip leaders who manage or see only their own trips), so permissions should be per-trip rather than just member or organiser?

**A.** No. Any organiser can do anything on any trip. Each trip has a list of `contacts` chosen from the organisers, and replies go to them.

**Q36.** Might you later want paid trips, guests/plus-ones, or one signup covering more than one place, so a signup should be its own record with a count?

**A.** Guests, yes. A member may bring one named guest per trip, sent as `guest_name`, and the guest takes a place. More than one crowds members out. I haven't thought about paid trips. Your call.

**Q37.** Will the club grow beyond about 200 members or need several clubs or organiser groups on one service, or can I assume a single club with a few organisers?

**A.** Assume one club of about 200 members with half a dozen organisers.

**Q38.** Should the API be versioned (e.g. a /v1 prefix) or promise not to change existing fields, for the screens-builder's stability, while still serving the tests' unversioned paths?

**A.** That's up to you.

**Q39.** When a member signs up with a guest and only one place is left, should the member take the place and the guest wait, should both go on the waiting list (as a two-place request), should the member sign up without the guest, or should the signup be refused?

**A.** Both go on the waiting list together as one two-place booking. A guest never holds a place or waits on their own.

**Q40.** When a place frees up and the first person on the waiting list needs two places (member plus guest) but only one is free, should they be skipped in favour of the next person who fits, or should the place be held until two are free so the order is strictly kept?

**A.** Skip them. The next person who needs only one place gets it, and the pair stays first in line until two places are free. An empty seat is worse than a skipped turn.

**Q41.** Can a member add or remove their guest after signing up (separate call, or only at signup), without losing their own place? Does a guest-only drop free just one place and promote the next person, and does the guest always go if the member drops out?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`, and the member keeps their own place. I haven't thought about removing just the guest, or what a guest-only drop frees. Your call. Yes, the guest always goes when the member drops out.

**Q42.** What time zone is 'club time' for the 09:00 reminder (an IANA name such as Europe/London), should the reminder stay at 09:00 local time across daylight saving changes, and should the zone be a config setting?

**A.** The club's own zone, set once in the config as `timezone`, an IANA name, with `Europe/London` if it's not set. Yes, 09:00 stays 09:00 local all year, because everyone is in one place and 9:00 must mean 9:00.

**Q43.** Reminder edge cases: if someone gets a place (signup or promotion) after the reminder time has passed but before the trip starts, should they get the reminder immediately or none? If the server was down or the clock jumped past several reminder times, should each missed reminder for trips not yet started be sent once, immediately? If a trip's start time is moved, should the reminder be re-sent for the new time and should going/waiting people be told about the change?

**A.** Someone who gets a place after the reminder time gets the reminder straight away, once. After a restart or a clock jump, each reminder still goes out exactly once. I haven't thought about a trip's start time being moved. Your call.

**Q44.** Trip contacts: must a trip have at least one contact on creation, or default to the organiser creating it? How are they set (list of member ids in POST/PATCH /trips)? Does 'replies go to them' mean a Reply-To on every email about the trip, or their addresses in the body? Should their email/phone be visible to ordinary members, or only their names?

**A.** A trip has `contacts`, a list of organiser member ids. It starts as the organiser who made it and can be changed with `PATCH /trips/{id}`. Every mail about the trip has `reply_to` listing their addresses, and if no contacts are left it falls back to the `club_contact` in the config. I haven't thought about showing contacts' details to members, beyond phone numbers being for organisers only.

**Q45.** Should an organiser be able to sign a member up or drop a member on their behalf? If so, what call and body should be used?

**A.** Yes, because some members phone. The organiser uses the same sign-up or drop-out call with `member_id` in the body, plus `guest_name` if wanted. The member is emailed.

**Q46.** When a trip is cancelled, is it fine to stop its reminders and refuse new signups for good? Should members be able to see cancelled trips' going lists, or are going names shown only for active trips the member holds a place on?

**A.** I haven't thought about that. Your call.

**Q47.** Deactivated (removed) members: should a login request for them get the same generic 200 reply with no mail sent, and should deactivation instantly invalidate all their login links and sessions? Should their email stay reserved or may an organiser reactivate them via POST /members with the same address? Should organisers still see them in going/waiting lists of past trips?

**A.** They can't log in any more, so their links and sessions stop working, and a link request gets the same reply anyone else gets with no mail sent. I haven't thought about reserving the address or reactivating them. Your call. Yes, past trips still show them, because the club wants its trip history.

**Q48.** In the going list that members with a place see, should guests appear as their own entries (e.g. 'Tom S. (guest of Mary O.)') or as 'Mary O. +1' or not at all? Is a guest's name personal data visible only to organisers beyond that? Should organisers see phone numbers only per trip (GET /trips/{id}), with no members-list endpoint exposing all phones, or do you want a member directory for organisers?

**A.** I haven't thought about how guests show in the members' list, or about a member directory. Your call. Organisers see the guest as `guest_name` on the entry in their `going` and `waiting` lists, and phone numbers are for organisers only.

**Q49.** Can an organiser deactivate or demote another organiser, and should the last active organiser (and the ORGANISER_EMAIL one) be protected from removal or demotion so the club cannot lock itself out?

**A.** I haven't thought about that. Your call.

**Q50.** Export and import: is GET /export organiser-only, and should it exclude session tokens and unused login tokens so a leaked export cannot be used to log in? Should IMPORT_FILE apply only when DATA_DIR is empty (refused otherwise), discard old sessions and login links, and include the sent-reminder records so nothing is re-sent?

**A.** Organisers only. Everything comes out as one file, including the organiser log and the failed mail, and a server started with `IMPORT_FILE` and an empty `DATA_DIR` loads it. I haven't thought about tokens and sessions in the export. Your call.

**Q51.** Log and mail failures: which roles can read GET /log and GET /mail/failures? Do you agree that login tokens and full login-mail bodies are never written there (only kind and recipient)? Are these records kept forever, or should a removed member's name, phone and email be anonymisable on request while keeping history counts? Should failed mails be retried once the sender recovers, or only be recorded?

**A.** Organisers only, for both. I haven't thought about what goes in them, how long they're kept, anonymising, or retrying. Your call.

**Q52.** Security hardening: should tokens be random 128-bit or longer values, stored hashed (login and session tokens), with the same generic error for expired and unknown tokens, and failed attempts throttled per client IP? Should request body size, field lengths (names, titles, guest_name) be limited and control characters/newlines rejected to prevent mail header injection? Should the server bind only to 127.0.0.1, trust no forwarded-IP headers (TLS terminated by a proxy), and send no-store cache headers?

**A.** That's up to you.

**Q53.** API details: can I treat the 'offered' status in `me` as never used, since promotion is automatic? For GET /trips, how are past trips requested (e.g. ?include_past=true), and is 'past' judged by starts_at before now?

**A.** No, 'offered' is used. In the last 24 hours before a trip a freed place isn't given out automatically. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before might never see it. I haven't thought about how past trips are requested. Your call.
