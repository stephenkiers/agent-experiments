# Questions put to the client, and the client's answers

**Q1.** When a member drops out of a full trip, or an organiser raises a trip's places, should people on the waiting list be promoted automatically in order (with an email to the promoted member), or should an organiser decide?

**A.** Automatically. The first person waiting gets the place and is emailed, which is fair and is no work for the organiser. Raising the places works the same way: people move up by the normal rules, with mail.

**Q2.** When an organiser lowers a trip's places below the number going, should existing going members keep their places (with new signups just stopped), or should the latest signups be moved to the waiting list or removed?

**A.** Nobody is removed. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q3.** Should signup, dropout and trip changes be refused (4xx) for cancelled trips and for trips that have already started?

**A.** Once a trip has started, nobody can sign up or drop out. Refuse it with a plain sentence in `message` saying the trip has started, and keep them listed as going. I haven't thought about cancelled trips or changes to started trips. Your call.

**Q4.** Should members who are not organisers be able to see other members' names, emails or phones anywhere (e.g. GET /trips/{id} showing only counts to them, with the going/waiting lists visible to organisers only), or should members see who else is going?

**A.** A member who has a place sees the others going as first name and initial, like `going: [{"name": "Mary O."}]`. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers must not get around.

**Q5.** Who can create members and make other organisers (organiser: true on POST /members): only organisers, and may any organiser create more organisers?

**A.** Only organisers can add members with `POST /members`. Nobody registers themselves, because open sign-up invites strangers on to trips. I haven't thought about whether any organiser can make more organisers. Your call.

**Q6.** Should an organiser be allowed to delete themselves or the last remaining organiser, or should the server refuse that?

**A.** I haven't thought about that. Your call.

**Q7.** When an organiser deletes a member, should their signups be removed (freeing places and promoting people from the waiting list), their sessions and login links revoked, their personal data erased and the member emailed, or should past signups be kept for records?

**A.** Switch them off, don't delete them. They can't log in, their places on future trips are freed and passed on to whoever is waiting, and past trips still show them, because the club wants its trip history. They aren't emailed.

**Q8.** How long should a login link stay valid, and should it be single use?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and there's nothing here worth stealing.

**Q9.** Should POST /login/request answer identically (200) whether or not the email belongs to a member, sending mail only to known members, so membership is not revealed, or should it give a clear error for unknown emails?

**A.** Identical reply either way, same status and body. Otherwise anyone can find out who is in the club.

**Q10.** How long should a session last before the member must log in again, and should it end immediately if the member is deleted?

**A.** Ninety days. And yes, a removed member is switched off and can't log in any more.

**Q11.** Which emails should be sent, and to whom: signup confirmation, waiting list confirmation, dropout confirmation, promotion, cancellation, time or title change, removal as a member? Are there any you do not want sent?

**A.** The one that matters most is that anyone moved up off the waiting list is emailed, so nobody is left not knowing they're going. Ask me about specifics.

**Q12.** When an organiser cancels a trip, should everyone going and waiting be emailed, and should the cancelled trip remain visible in GET /trips (marked cancelled) or be hidden?

**A.** Yes, email everyone signed up or waiting. Keep it in the list marked `cancelled: true`, because a trip that vanishes makes people phone.

**Q13.** How long before the trip should reminders be sent (e.g. 24 or 48 hours), and should they go to going members only, not those waiting?

**A.** One reminder, two days before at 09:00 club time, and only to people with a place. It should say how to drop out. Two days gives time to fill a freed place before the last 24 hours. The numbers go in the config as `reminder_days` and `reminder_hour`.

**Q14.** If a trip's start time is changed (via PATCH), should everyone signed up be emailed, and should reminders be rescheduled and sent again for the new time (never twice for the same start time), including when a reminder was already sent?

**A.** I haven't thought about that. Your call.

**Q15.** If a trip is created or someone signs up less than the reminder lead time before the start, should a reminder still be sent right away or be skipped?

**A.** If someone gets a place after the reminder time has passed, send them the reminder at once, one time.

**Q16.** Should email addresses be case-insensitive and unique among members, with duplicates refused with a 4xx when an organiser adds a member?

**A.** Yes. Every member has their own address, compared ignoring case and spaces, and a second member with the same address is refused.

**Q17.** Should login requests be rate limited (e.g. at most 5 per email per hour and a global cap) to stop the endpoint being used to spam members or guess tokens?

**A.** Three login links per address per hour, not five. That stops someone filling a member's inbox. Count requests for addresses that aren't members too, and give the same reply either way.

**Q18.** Should a member who drops out and later signs up again go to the back of the waiting list (or take a place if one is free), with no penalty or limit?

**A.** They go to the back of the queue, like anyone joining.

**Q19.** Can organisers sign other members up or remove them from a trip on their behalf, or only manage trip details and view lists?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, by sending `member_id` in the body. The member is emailed. Some members phone rather than use the site.

**Q20.** Should members see their own signup status (going/waiting) and waiting position for each trip in GET /trips?

**A.** Yes, a member should see where they stand on a trip. `GET /trips/{id}` has `me` with their status (going, waiting, offered or none) and their `position` when waiting. They don't see how long the list is or who is on it.

**Q21.** Should past trips appear in GET /trips for members, or only upcoming ones?

**A.** Upcoming only, soonest first. Past trips only when asked for.

**Q22.** Should the server enforce input limits (places at least 1 and some maximum, start date in the future when created, title length, phone format, request body size), with 4xx on violation?

**A.** I haven't thought about that. Your call.

**Q23.** Should a waiting member get an email when their position changes, or only when they are promoted to going?

**A.** I haven't thought about that. Your call.

**Q24.** Should emails to members ever include the phone numbers or email addresses of other members? I plan never.

**A.** Agreed, never. Phone numbers must not get around.

**Q25.** Should members be able to see or change their own details (name, phone, email), or is that organiser-only for now?

**A.** I haven't thought about that. Your call.

**Q26.** Is it acceptable to store emails, names and phones in plain JSON files under DATA_DIR, with login tokens and sessions stored only as hashes and files created with owner-only permissions?

**A.** That's up to you.

**Q27.** Is it fine that the login link token is in the URL (https://club.example/login?token=...) and that the front-end exchanges it via POST /login, as the contract specifies?

**A.** That's up to you.

**Q28.** Should the server keep an audit log of organiser actions (who created, changed or cancelled trips, deleted members), visible to organisers only, e.g. a simple log file under DATA_DIR with no endpoint?

**A.** Yes, record anything an organiser does for someone else or to a trip, with who and when. Organisers need to be able to read it, so give it an endpoint, `GET /log`, not just a file. When a member says "I never dropped out", someone has to be able to check.

**Q29.** Q20 mentions a status 'offered'. Does the club want a place to be 'offered' (member must accept within a time limit), or is promotion immediate with no acceptance step, so 'offered' is never used?

**A.** Outside the last 24 hours promotion is immediate, so there's no accepting. Inside the last 24 hours a freed place isn't given automatically. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` and `{}` gets it, answered with 200 `{"status": "going"}`. Someone moved up an hour before might never see it, and the seat would go empty.

**Q30.** Q4 says a member with a place sees other going members as first name and initial. When a member has no place (waiting, or none), may they see only the going count, and may a waiting member see anything else about the going list?

**A.** Yes, a member without a place sees only how many are going. A waiting member also sees their own position and nothing more about who's going, because phone numbers and names mustn't get around.

**Q31.** Should an organiser's own sign-ups and drop-outs on behalf of others also email the member, and should organiser-initiated actions on a trip that has started be refused too, or may organisers override the started-trip rule?

**A.** Yes, the member is emailed when an organiser signs them up or drops them out on their behalf. As for organisers overriding the started-trip rule, I haven't thought about that. Your call.

**Q32.** For cancelled trips, I plan to refuse signups, dropouts and edits with a 4xx and a plain message, and send no reminders. OK?

**A.** I haven't thought about that. Your call.

**Q33.** May any organiser create other organisers via POST /members with organiser true and may organisers demote or delete other organisers? I plan to allow it, but refuse deleting or demoting the last active organiser (including themselves), so the club can't be locked out. OK?

**A.** I haven't thought about that. Your call.

**Q34.** A deleted (switched-off) member's email: may an organiser later re-add the same address as a new or reactivated member, or must it stay blocked? I plan to refuse the duplicate and keep the old record.

**A.** I haven't thought about that. Your call.

**Q35.** Should a login link request for a switched-off member behave exactly like an unknown address (same 200 reply, no mail sent)? I plan yes.

**A.** Yes. A switched-off member can't log in, and the login request gives the same reply whoever asks, so nobody can find out who is in the club.

**Q36.** Since login links may be used repeatedly for 7 days, should requesting a new link invalidate earlier links for that address, or can several valid links exist at once? I plan to allow several, up to the 3-per-hour cap.

**A.** I haven't thought about that. Your call.

**Q37.** Should GET /log show the organiser's member id, action, target trip or member, and time, but never login tokens, sessions or phone numbers? I plan to keep it that way. OK?

**A.** Nearly. `GET /log` gives `{"log": [...]}`, and each entry has `at`, `by`, `action`, `member` and `trip_id`. `by` and `member` are email addresses, not member ids, so someone reading it can tell who it was.
