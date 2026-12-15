# Questions put to the client, and the client's answers

**Q1.** When a place opens (a member with a place drops out, or an organiser raises places), should the first person on the waiting list be promoted automatically and immediately, in strict order of joining, and emailed? Or should they be offered the place and have to confirm it within some time?

**A.** Automatically, to the first person waiting, and they get an email. It's fair and it's no work for the organiser, and the same goes when an organiser raises the places. The exception is the last 24 hours before a trip: then nobody is moved up, everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before might never see the email.

**Q2.** If an organiser lowers places below the number already going, should we refuse the change, keep everyone going and just allow no new signups, or move the most recent signups back to the waiting list (at the front, with emails)?

**A.** Keep everyone going. Nobody is removed, the trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q3.** If a member signs up for a trip they are already going on or already waiting for, should that be an error (4xx) or just return their current status unchanged?

**A.** Not an error. Return 200 with their current state, the same place or the same waiting position. They click twice, and an error makes them phone.

**Q4.** If a member who dropped out signs up again, do they go to the back of the waiting list or get a place only if one is free (losing any earlier position)?

**A.** They lose any earlier position and go to the back like anyone new. If there's a free place they get it, otherwise they wait at the back.

**Q5.** Should signup, dropout, or edits be refused for a trip that has already started or finished? Should signup close at some point before the start, and is there any cutoff or penalty for dropping out close to the start?

**A.** Nobody can sign up once a trip has started. Dropping out after the start is refused too, with a plain message saying the trip has started, and they stay listed as going. There's no penalty, because money is the trip organiser's business. I haven't thought about closing sign-up before the start or about edits after it. Your call.

**Q6.** When a trip is cancelled, should everyone going and waiting be emailed (with a reason, if any), and should pending reminders be dropped? Can a cancelled trip still be edited or signed up for?

**A.** Yes, everyone going or waiting is emailed, and the trip stays in the list marked `cancelled: true` so it doesn't just vanish and make people phone. I haven't thought about a reason, the reminders, or editing a cancelled trip. Your call.

**Q7.** How long before starts_at should the reminder be sent (e.g. 24 or 48 hours), and should it go only to members who are going, or also to those on the waiting list?

**A.** Two days before, at 09:00 club time, and only to people with a place. It should say how to drop out. Two days gives time to fill a freed place before the 24-hour rule starts. The numbers go in the config as `reminder_days` and `reminder_hour`.

**Q8.** If a trip is created, someone signs up, or someone is promoted after the reminder time has already passed but before the trip starts, should they still get a reminder (immediately, or not at all)?

**A.** Yes, send it to them at once, one time.

**Q9.** Should each person get a reminder exactly once per trip, even if the clock jumps forward past the reminder time, the server restarts, or the clock moves backwards? If DATA_DIR/now.txt is unparseable, should the server fall back to real time?

**A.** Yes, exactly once per person per trip, whatever the clock or the server does. I haven't thought about an unreadable now.txt. Your call.

**Q10.** When an organiser changes starts_at, should going and waiting members be emailed, should reminders move to the new time (and be sent again if already sent, or immediately if the new reminder time has passed), and what if the new time is in the past?

**A.** I haven't thought about that. Your call.

**Q11.** If an organiser changes a trip's title or places, which changes should trigger emails to going and waiting members (e.g. reduced places pushing people to the waiting list)?

**A.** Lowering the places never pushes anyone to the waiting list, so there's nothing to email there. Raising them moves people up by the normal rules, with an email to each. I haven't thought about title changes. Your call.

**Q12.** When an organiser deletes a member, should they be removed from all their trips (with waiting people promoted and emailed, skipping anyone since deleted), have their sessions and login links invalidated immediately, and be told by email?

**A.** They're switched off, not deleted, and they can't log in. Their places on future trips are freed and passed on by the normal rules. They don't get an email.

**Q13.** When a member is deleted, should their personal data (name, email, phone) and past signups be fully erased, or kept anonymised or as-is for records such as past attendance lists?

**A.** Kept as they are. The member is switched off, not deleted, and past trips still show them, because the club wants its trip history.

**Q14.** Should the system refuse to remove or demote the last remaining organiser? Can an organiser delete themselves?

**A.** I haven't thought about that. Your call.

**Q15.** Can organisers create other organisers (POST /members with organiser true), and can an organiser demote or remove another organiser, including the original one from ORGANISER_EMAIL? Do a demoted organiser's existing sessions lose their rights immediately?

**A.** I haven't thought about that. Your call.

**Q16.** If ORGANISER_EMAIL is changed on a later start, should the old first organiser stay an organiser, or should the setting apply only on the very first start?

**A.** I haven't thought about that. Your call.

**Q17.** How long should a login token and a session stay valid? Should a login token be single-use (second use gets 4xx), and does requesting a new link invalidate earlier ones?

**A.** A login link works for 7 days and can be used more than once. Staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing. I haven't thought about whether a new link cancels the old ones. Your call.

**Q18.** What should POST /login/request do for an email that is not a member: return 200 silently with no email (to avoid revealing membership), or return an error?

**A.** Give exactly the same reply as for a member, same status and same body. Don't send any mail and don't create anyone. Otherwise anyone can find out who's in the club.

**Q19.** Should email addresses be matched case-insensitively and trimmed? Should creating a member with an email already in use be refused (409), and is it allowed to create a member with the email of a previously deleted member (as a fresh member with no old signups)?

**A.** Yes, compare addresses ignoring case and spaces. A second member with the same address is refused, because every member has their own address. The status code is your call, as long as the refusal has a plain `message`. I haven't thought about reusing a removed member's address. Your call.

**Q20.** What validation should apply to trips: places a positive integer (is 0 allowed?), title non-empty, starts_at valid ISO UTC, and should a starts_at in the past be refused at creation?

**A.** I haven't thought about that. Your call.

**Q21.** Which status codes do you want for: missing/invalid session (401), member calling an organiser endpoint (403), unknown trip or member id (404), invalid body (400), and conflicts such as signing up to a cancelled trip (409)?

**A.** The exact codes are your call. What matters to me is that every refusal carries a `message` a member could read, a full plain sentence with no code names in it, because the screens will show it as it is.

**Q22.** Can organisers also sign up for trips as ordinary members and appear in the going list? Can an organiser sign up or drop out another member on their behalf (e.g. a member without email)?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, by sending `member_id` in the body, and the member gets an email. Some members phone. A member can't do that for someone else. I haven't thought about organisers going on trips themselves. Your call.

**Q23.** Should GET /trips include past and cancelled trips (with a cancelled/status field), or only upcoming ones?

**A.** Soonest first, and past trips are left out unless asked for. Cancelled trips stay in the list, marked `cancelled: true`.

**Q24.** Is a dropout by someone who isn't going or waiting an error? When a waiting person drops out or someone ahead of them leaves, do positions renumber, and should members be emailed about position changes or only about promotion?

**A.** Not an error. It succeeds and returns their current state. Positions close up with no gaps, and people are emailed only when they get a place.

**Q25.** Is every trip owned by the organiser who created it, or can any organiser edit or cancel any trip? If the creating organiser is removed, do their trips stay and remain manageable by other organisers?

**A.** Any organiser can do anything on any trip. Each trip has a list of `contacts`, set with `PATCH /trips/{id}`. It starts as the organiser who made the trip, and replies go to all of them. If none are left, replies go to the `club_contact` in the config.

**Q26.** Should organisers also be emailed anything, e.g. when someone signs up or drops out, a trip fills up, or a trip is cancelled or changed?

**A.** I haven't thought about that. Your call.

**Q27.** Can a member change their own email, name or phone, or only organisers? Do you want an endpoint for that?

**A.** I haven't thought about that. Your call.

**Q28.** Should members get confirmation emails when they sign up (going or waiting) or drop out, and a welcome email (mentioning the login link) when an organiser adds them?

**A.** I haven't thought about that. Your call.

**Q29.** What should the login email say beyond the link (subject line, link validity period, an ignore-if-not-requested note, club sign-off)?

**A.** The wording lives in a file under `templates/`, one per kind of mail, so the secretary can reword it without touching code. Ask me about specifics.

**Q30.** What club name should emails use, which timezone should times in emails be shown in (UTC or local club time), should emails be plain text only, and should they include organiser contact details?

**A.** The club name comes from `club_name` in the config. Times are in the club's own zone, set by `timezone`, as 24-hour HH:MM, because everyone is in one place. Mail is plain text only. Replies go to the trip's contacts through `reply_to`, no no-reply, because they reply to emails and a person has to get them.

**Q31.** Is it right that only organisers see members' phone numbers (via a trip's going/waiting lists), and that ordinary members must never see other members' names, phones or emails?

**A.** Not quite. A member who has a place sees the others going as first name and initial, like "Mary O." Phone numbers and full names are for organisers only, and a member without a place sees only how many are going.

**Q32.** Should a member be able to see or download all the data held about themselves, or delete their own account, or is deletion only done by an organiser?

**A.** I haven't thought about that. Your call.

**Q33.** Should an organiser be able to export the full member list or attendance history (e.g. CSV), or is viewing a trip's going/waiting lists enough?

**A.** An organiser can take everything out as one JSON file with `GET /export`, and a new server can start from it with `IMPORT_FILE`. The club must be able to leave.

**Q34.** Should the server keep an audit log of who did what (signups, dropouts, organiser actions, deletions), and if so for how long and who may read it?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when. Organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check. I haven't thought about how long to keep it. Your call.

**Q35.** How long should data about past or cancelled trips and their signup lists be kept: indefinitely, or deleted/anonymised after some period (e.g. 12 months)?

**A.** Keep them. The club wants its trip history.

**Q36.** How long may sent emails (outbox files with login links and names) and used or expired tokens and sessions be kept, and should a deleted member's details be removed from existing outbox files and logs?

**A.** I haven't thought about that. Your call.

**Q37.** In the last 24 hours before a trip, when a place opens (including when someone who holds a place drops out) and everyone waiting is emailed, does each newly opened place get its own fresh round of emails, with the first valid accept winning? Should the email give a deadline or say 'first to accept wins, it may already be gone', and should someone who accepts too late be refused with a plain message saying the place is taken?

**A.** Yes, each place that frees up in the last 24 hours goes out to everyone waiting, and the first to accept with `POST /trips/{id}/accept` gets it. Anyone who accepts after it has gone is told plainly that the place has gone. I haven't thought about a deadline or the exact wording of the offer email. Your call.

**Q38.** During the last 24 hours, when a place is free and people who were emailed are still able to accept, and a member who is not on the waiting list signs up, should they get the free place straight away or be put on the waiting list behind those who were emailed?

**A.** I haven't thought about that. Your call.

**Q39.** At the moment the 24-hour window begins for a trip, if there are already free places and people waiting (e.g. an earlier promotion was pending), should the server leave things as they are, or switch to the accept-first-wins rule for those places right then?

**A.** Switch right then. Once the trip is inside the last 24 hours, `late_window_hours` in the config, a free place goes to whoever accepts first, so a seat doesn't sit empty waiting on someone who may not see the email.

**Q40.** If a member who was emailed about a free place in the last 24 hours has since been switched off, or is on the list of someone an organiser signed up or dropped out for, should anything differ, or may I simply skip them and apply the normal rules?

**A.** I haven't thought about that. Your call.

**Q41.** If an organiser changes starts_at, should people who already got a reminder get a new one for the new time, should the 24-hour rule be re-evaluated against the new time (including moving a trip into or out of the first-come window), and should going and waiting members be emailed about the new time (my default: yes)?

**A.** I haven't thought about that. Your call.

**Q42.** Are 'club time' calculations for the reminder and the 24-hour cutoff done in the configured timezone including daylight saving changes? Is 'two days before at 09:00' meant as 09:00 on the calendar day two days before the trip's local date, even if that is less or more than 48 hours before the start (my default: yes)?

**A.** Yes, everything works in the club's own zone, set by `timezone`, because everyone is in one place and 9:00 has to mean 9:00. I haven't thought about whether it's the calendar day or exactly 48 hours. Your call.

**Q43.** Should signup close at some point before the start (for example, no sign-ups in the last hour), or stay open right up to starts_at? Should a cancelled trip refuse signup, dropout, accept and edits with a plain message and have its pending reminders dropped, and should a trip be refused at creation or edit if starts_at is already in the past (my defaults: yes to all)?

**A.** Nobody can sign up once a trip has started. I haven't thought about closing sign-up earlier than that, about cancelled trips beyond keeping them listed and emailing people, or about start times in the past. Your call.

**Q44.** For the reminder sent at once to someone who signs up or is promoted after the reminder time, is it fine to send it immediately as a separate email in addition to the signup or promotion email? Should it be sent only once per person per trip, ever, even if they drop out and later regain a place (my default: yes)?

**A.** Once per person per trip, as I said, whatever happens in between. Whether it goes as its own email or in with the other one is your call.

**Q45.** The reminder has to say how to drop out, but this service has no screens or web address yet. Should it tell people to use the club's app/website (if so, what address, or is there a `club_url` setting I can leave blank for now), or to contact the trip's organisers by replying or phoning?

**A.** I haven't thought about that. Your call.

**Q46.** Can a trip's `contacts` be any member, such as a trip leader who isn't an organiser, or only organisers? If a non-organiser can be a contact, should that give them any extra rights on that trip, such as seeing who is going with phone numbers, or do they only receive replies? Should emails to members include the contacts' names and phone numbers, or only rely on the reply-to address?

**A.** Only organisers. A trip's `contacts` are chosen from the organisers, starting with the one who made the trip. I haven't thought about putting contact names or phone numbers in the emails. Your call.

**Q47.** For the login email, what should the subject line and wording be: should it mention that the link works for 7 days, include an 'ignore this if you didn't ask for it' line, and what sign-off should it have? If a login link is requested again, should earlier unexpired links stay valid for their full 7 days, and when a member is switched off should their existing sessions and login links stop working immediately (my defaults: yes)?

**A.** The wording goes in a file under `templates/`, so the secretary can reword it. I haven't thought about the subject or sign-off, or about whether a new link cancels the old ones. Yes, a switched-off member can't log in, so that stops straight away.

**Q48.** Should members get a short confirmation email when they sign up (going or waiting) or drop out themselves, or only emails for changes they didn't cause, such as promotion, cancellation, or an organiser acting for them (my default: send confirmations)? Should greetings use the member's first name ('Hello Mary') or their full name?

**A.** I haven't thought about that. Your call.

**Q49.** Should the audit log record only organiser actions and actions done on someone's behalf, as you said, or also every ordinary signup and dropout, so that 'I never dropped out' can be checked for members acting for themselves? Should GET /export include the audit log and switched-off members, with login links and sessions left out so the file holds no secrets?

**A.** I haven't thought about logging what members do for themselves. Your call. The export from `GET /export` is everything, and that includes the log and the failed mail. Whether to leave links and sessions out is up to you.

**Q50.** If a former member asks the club to erase their personal details, should an organiser be able to blank their name, email and phone (keeping the signup rows as 'former member') even though you want trip history kept?

**A.** I haven't thought about that. Your call.

**Q51.** For configuration and startup: what should the club's fallback `club_contact` be in the default config, a real address you will give me or a placeholder the secretary fills in, and should the server refuse to start if it is unset? If now.txt is missing a valid time (unreadable), is it fine to fall back to the real clock and keep running (my default)?

**A.** I haven't thought about a default for `club_contact` or whether it has to be set. Your call. I haven't thought about an unreadable now.txt either. Your call.
