# Questions put to the client, and the client's answers

**Q1.** When a going member drops out and the waiting list is non-empty, should the first waiting person be promoted automatically and emailed ("you're now going"), and what if that person has since been deleted as a member?

**A.** Yes. The place goes to the first person waiting, automatically, and they're emailed, so it's fair and the organiser has nothing to do. As for removed members, we don't delete anyone; they're switched off, and their places on future trips are freed and passed on the same way.

**Q2.** If an organiser raises `places` on a trip with people waiting, should waiting people be promoted automatically, in order, to fill the new places and be emailed?

**A.** Yes. They move up by the normal rules, in order, and each gets an email.

**Q3.** If an organiser lowers `places` below the number already going, should the change be refused (4xx), should the most recent sign-ups be moved to the waiting list (and emailed, and where in the list), or should everyone stay going and only new signups stop?

**A.** Nobody gets removed. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** Should signup and dropout be refused for a cancelled trip or one whose starts_at has passed? If so, when exactly does signup close (at starts_at or earlier)?

**A.** Sign-up closes at the start time, not earlier. Dropping out after the start is refused with a plain message saying the trip has started, and they still show as going. Money and reservations are the organiser's business. Cancelled trips I haven't thought about. Your call.

**Q5.** When a trip is cancelled, should every going and waiting member get a cancellation email, and should pending reminders for it be dropped?

**A.** Yes, everyone signed up or waiting gets an email. A trip that just goes quiet makes people phone. The reminders I haven't thought about. Your call.

**Q6.** Should cancelled trips still appear in GET /trips (with a `cancelled` flag) or be hidden? Should past trips remain visible, or only upcoming ones?

**A.** It stays in the list marked cancelled, `"cancelled": true`, because a trip that vanishes makes people phone. Past trips are left out unless someone asks for them.

**Q7.** How long before the trip starts should the reminder be sent (e.g. 24 hours)?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the last 24 hours. Put it in config as `reminder_days` and `reminder_hour`, because the committee will argue about it.

**Q8.** Should reminders go only to members who are going, or also to those on the waiting list?

**A.** Only people with a place. Waiting members don't get one.

**Q9.** If someone signs up or is promoted from waiting after the reminder time has passed but before the trip starts (or a trip is created or moved so the reminder time is already past), should a reminder be sent immediately or skipped?

**A.** If someone gets a place after the reminder time has passed, send them the reminder straight away, once. Trips created or moved past the reminder time I haven't thought about. Your call.

**Q10.** Should reminders be sent exactly once per person per trip (never duplicated, never lost) even if the clock jumps forward past several reminder times, the server restarts, or the clock in now.txt moves backward?

**A.** Yes, exactly once per person, whatever the clock or the server does.

**Q11.** When an organiser changes starts_at or the title (including to a time after a reminder was already sent, or into the past), should going and waiting members get a 'changed' email, and should the reminder be rescheduled for the new time?

**A.** I haven't thought about that. Your call.

**Q12.** When an organiser deletes a member, should their places on trips be released (promoting and emailing waiting people), should they be removed from waiting lists, and should their active sessions and unused login links stop working immediately?

**A.** They're switched off, not deleted, and they can't log in any more. Their places on future trips are freed and passed on by the normal rules, with mail to whoever moves up.

**Q13.** When a member is deleted, should their data be fully erased, or should past trips keep their name and phone in attendance records? Should the deleted member get an email?

**A.** Not erased. They're switched off, and past trips still show them, because the club wants its trip history. The removed member gets no email.

**Q14.** How long should a login link stay valid, and should it be single-use? What status code should POST /login return for an expired, already-used, or unknown token?

**A.** Seven days, and it can be used more than once. They open mail days late and click twice, and nothing here is worth stealing. The status code I haven't thought about. Your call.

**Q15.** How long should a session last before the member must log in again?

**A.** 90 days.

**Q16.** Should POST /login/request for an email that doesn't belong to any member (or a deleted one) return 200 and send nothing, to avoid revealing membership, or return an error?

**A.** Give exactly the same reply, same status and same body, whether or not the address is a member's, and send nothing to a non-member. Otherwise anyone can find out who's in the club.

**Q17.** Should requesting a new login link invalidate earlier unused links? Should repeated login requests be rate-limited per email or client (e.g. max 5 per hour)?

**A.** Don't kill the earlier links; each one is good for its seven days. Limit it to 3 links per address per hour, counting addresses that aren't members too. After that, send nothing but give the same reply.

**Q18.** Can organisers create other organisers (POST /members with organiser: true) and promote or demote existing members, or is the organiser list fixed to the one set by ORGANISER_EMAIL? Who may do this?

**A.** Only an organiser can add members, with `POST /members`, and nobody registers themselves. Making or unmaking organisers I haven't thought about. Your call.

**Q19.** Can an organiser delete or demote themselves, and should deleting or demoting the last remaining organiser be refused?

**A.** I haven't thought about that. Your call.

**Q20.** Validation: for places (zero, negative, non-integer), empty title, malformed or missing starts_at, or a starts_at in the past at creation or edit, should we refuse with 400, or are any allowed (e.g. places = 0 meaning everyone waits)?

**A.** I haven't thought about that. Your call.

**Q21.** If a member signs up for a trip they are already going on or waiting for, should we return 200 with their current status unchanged, or a 4xx error?

**A.** Return 200 with their current state, the same as the first time, including waiting and position if they're waiting. They click twice, and an error makes them phone.

**Q22.** If a member who is not signed up (or is only waiting) calls dropout, should that be a 200 no-op or a 4xx? Should dropping out while waiting remove them and renumber others' positions, and should anyone be emailed about it or about moving up?

**A.** A 200 that returns their current state, not an error. Someone waiting who drops out comes off the list, and the positions close up with no gaps. Emails about that I haven't thought about. Your call.

**Q23.** Should a member who dropped out and signs up again go to the back of the waiting list (or get a place if one is free), with no priority for earlier membership?

**A.** Yes, they go to the back of the waiting list. No priority for having been there before.

**Q24.** When two signups arrive at nearly the same time for the last place, is it expected that they are serialised so only one gets 'going' and the other waits?

**A.** Yes. Exactly one gets the place, the other waits, and the order of arrival is kept. A double-booked seat strands someone.

**Q25.** Should email addresses be matched case-insensitively, and should creating a member with an email that already exists (in any case) be refused with 409?

**A.** Yes, compare addresses ignoring case and spaces. A second member with the same address is refused, because every member has their own address. The exact status code is your call.

**Q26.** What status codes do you want for unknown trip or member ids (404), missing or invalid session (401), and a non-organiser calling organiser endpoints (403)?

**A.** I haven't thought about that. Your call.

**Q27.** Should cancelling an already-cancelled trip, or PATCHing a cancelled trip, be refused with 4xx or treated as a harmless no-op?

**A.** I haven't thought about that. Your call.

**Q28.** Should `places_taken` count only going members, and should it be 0 for a cancelled trip?

**A.** It counts the places taken by people going, and a booking with a guest counts as 2. For cancelled trips I haven't thought about it. Your call.

**Q29.** What should GET /trips/{id} show a regular member: only basic fields, with no going/waiting lists, but their own going/waiting status (and position)? Should organisers see something different? Should members ever see other members' names, phones or emails?

**A.** A member sees their own state in `me`: going, waiting with their own `position`, offered, or none. They never see the waiting list or how long it is. A member with a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers and full names are for organisers only, and organisers see everything.

**Q30.** What should a member receive by email right after signing up (a 'you're going' confirmation, or a separate 'waiting list at position N' email), and should someone who drops out get a confirmation email?

**A.** I haven't thought about that. Your call.

**Q31.** Should organisers be able to sign up or remove a member on a trip on that member's behalf (e.g. someone without email access), or can members only sign themselves up and drop themselves out?

**A.** Yes, an organiser can sign someone up or drop them out by passing `member_id`, because some members phone. The member gets an email. A member trying to do it for someone else is refused.

**Q32.** Does each trip have an owning organiser (its creator) with special rights, or can any organiser edit and cancel any trip? If the creator is deleted or demoted, do their trips stay and become manageable by any other organiser?

**A.** Any organiser can do anything on any trip. Each trip has `contacts`, a list of organisers that starts as whoever made the trip and can be changed with `PATCH /trips/{id}`. Replies go to the contacts, and if none are left they go to the club contact in the config.

**Q33.** Can an organiser also sign up for trips as a regular member?

**A.** I haven't thought about that. Your call.

**Q34.** Can a member change their own email, name or phone, and can an organiser change them for someone else? If an email changes, should existing sessions and pending login links be invalidated?

**A.** I haven't thought about that. Your call.

**Q35.** Which organisers, if any, should be emailed about trip events (a trip becoming full, a member dropping out, cancellations), or is no organiser email needed?

**A.** I haven't thought about that. Your call.

**Q36.** Should a new member added by an organiser get a welcome email (e.g. noting they can log in by email link), and should the login email mention expiry or 'ignore this if you didn't ask'?

**A.** I haven't thought about that. Your call.

**Q37.** What wording, club name, contact details and sign-off do you want on emails, and in what format and timezone should trip date and time appear (stored times are UTC)?

**A.** The wording goes in files under `templates/`, one per kind of mail, so the secretary can reword them without touching code. The club name and contact go in config as `club_name` and `club_contact`. Times are shown in the club's own zone from `timezone`, as 24-hour HH:MM, because '9:00' has to mean 9:00 here.

**Q38.** Should emails about changes (promotion, cancellation, time change) go only to the affected member, with no other members' details in the body?

**A.** I haven't thought about that. Your call.

**Q39.** Is it acceptable that phone numbers and emails are stored unencrypted in files under DATA_DIR, with file permissions restricted to the server user (0600/0700), and that login tokens and sessions are stored only as hashes?

**A.** That's up to you.

**Q40.** What are the club's timezone (IANA name, e.g. Europe/London), default club_name and club contact (address or phone)? The 09:00 reminder time, displayed times and email sign-offs depend on them.

**A.** The time zone goes in config as `timezone`, and it's `Europe/London` if nobody sets it, because everyone here is in one place. The actual club name and contact I haven't settled. Put them in config as `club_name` and `club_contact` and we'll fill them in.

**Q41.** Your answer on `me` mentions an 'offered' state, but freed places go straight to the first person waiting. Is there any offer step that must be accepted (with an expiry), or is promotion immediate so that `me` only shows going, waiting or none?

**A.** There is an offer step, in the last 24 hours before a trip. Then a freed place isn't handed out automatically. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` and `{}` gets it, with the reply `{"status": "going"}`. Someone moved up an hour before the start may never see the email, and then the seat goes empty.

**Q42.** How does a member book a guest (which field in the signup body, e.g. `guests: 0` or `1`), and can they add or remove the guest later without losing their place?

**A.** Put the guest's name in `guest_name` on the sign-up. One guest per trip, named, and the guest takes a place, so the booking counts 2 in `places_taken`. Adding or removing the guest later I haven't thought about. Your call.

**Q43.** If a booking needs 2 places but only 1 is free, should it wait as a whole, or should the member take the single place without the guest?

**A.** It waits as a whole. A member and their guest move up together, only when two places are free.

**Q44.** If the first person waiting needs 2 places and only 1 is free, should the next person who fits be promoted, or should the queue hold the place and wait in strict order?

**A.** The next person who fits goes ahead, and the pair stays first in line. An empty seat is worse than a skipped turn.

**Q45.** If the club ends up with no organiser able to log in (the only organiser is switched off or demoted, or the ORGANISER_EMAIL person leaves), how does the club regain control: refuse removing the last organiser, or restart with a different ORGANISER_EMAIL? And if ORGANISER_EMAIL changes on a later start, should the new person also become an organiser, or does the setting count only on the first start?

**A.** I haven't thought about that. Your call.

**Q46.** Can an organiser make another member an organiser or take that right away (e.g. via POST /members with organiser true, or by changing an existing member), and may they do it to themselves?

**A.** I haven't thought about that. Your call.

**Q47.** When a trip's starts_at is edited or a trip is cancelled, how should reminders behave: reschedule to the new time and re-remind those going once, drop unsent reminders on cancellation, send immediately once if the reminder time (2 days before, 09:00) is already past but the trip hasn't started, and never repeat for the same person and trip if the clock moves backwards unless starts_at itself is edited?

**A.** Each person gets the reminder exactly once, whatever the clock or the server does, so moving the clock backwards mustn't repeat it. Rescheduling when the start time is edited, dropping reminders on cancellation, and trips moved past the reminder time I haven't thought about. Your call.

**Q48.** Which signup and edit actions are refused: signup on a cancelled trip (409?), a past starts_at on create or edit (400?), and may an organiser sign up or drop out a member after the trip has started, or does the same start-time cutoff apply to organisers?

**A.** Cancelled trips and past start times when a trip is created or edited I haven't thought about. Your call. The start-time cutoff is the same for everyone. Nobody joins part-way, and dropping out after the start is refused, so the record still shows them going.

**Q49.** When an organiser lowers a trip's places below the number going and people then drop out, should waiting people be promoted only once going falls below the new places?

**A.** Yes. Nobody moves up until the number going falls below the new number of places. The organiser sorts out the over-full part.

**Q50.** Login and session rules: is the 7-day link expiry counted from when the email was sent, should expired, unknown and deactivated-member tokens all return 401 on POST /login, is the 90-day session fixed from login rather than extended on use, and is the 3-links-per-hour limit a rolling 60 minutes on the now.txt clock (not stricter if the clock moves backwards)?

**A.** A link works for seven days and can be used more than once, and a session lasts 90 days. A switched-off member can't log in at all. The status codes, whether the session extends on use, and how the hour is counted for the 3-per-hour limit I haven't thought about. Your call.

**Q51.** What do you mean by replies going to the trip's contacts: a `reply_to` field on each trip email in the outbox file, or also emailing the contacts about changes on their trip? Also: may `contacts` include someone who isn't an organiser or is switched off (refuse or drop quietly), may contacts be an empty list (replies go to the club contact), should a contact who is switched off or demoted be removed from all trips automatically, and can an organiser's trips be moved to another organiser in one step for a handover?

**A.** I mean a `reply_to` list on each trip email, holding the contacts' addresses, so a member's reply reaches a person. If the contacts list is empty, replies go to the club contact. Emailing contacts about changes, odd entries in `contacts`, removing contacts automatically, and handing trips over in one step I haven't thought about. Your call.

**Q52.** When a member is switched off, what happens to: their open sessions and unused login links (stop at once, including for organisers), their places on trips that have already started (keep as going for history, only future trips change), and a guest booking they held alone (freed with them)?

**A.** They can't log in any more. Only their places on future trips are freed, so a trip that has already started still shows them. Their guest goes with them, because a guest never holds a place alone.

**Q53.** Can a switched-off member be added again (POST /members with the same email) or switched back on: should that reactivate them with the same id and history, or be refused as a duplicate, and should their old places on trips come back or stay freed?

**A.** I haven't thought about that. Your call.

**Q54.** Should trips have an optional `location` or `description` field (meeting point) shown in emails, or are title and time enough? And does 'past trips are left out unless someone asks' mean a query parameter such as `GET /trips?include_past=true`, with a trip being past once starts_at has passed?

**A.** A location or description field I haven't thought about. Your call. Past trips are left out of the list unless asked for. The parameter name and the exact moment a trip counts as past are up to you.
