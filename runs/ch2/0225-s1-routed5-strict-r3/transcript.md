# Questions put to the client, and the client's answers

**Q1.** When someone drops out of a full trip and people are waiting, should the first waiting person get the place automatically and immediately (with an email saying they are now going), or should an organiser confirm it, or should they get a time window to accept first?

**A.** Automatically and at once: the first person waiting gets the place and is emailed that they're going. It's fair, and it's no work for the organiser.

**Q2.** If an organiser raises a trip's places while people are waiting, should enough people from the front of the waiting list be promoted automatically, in order, and each emailed that they now have a place?

**A.** Yes. They move up by the normal rules, in order, and each gets an email.

**Q3.** If an organiser lowers places below the number already going, should that be refused, should the latest sign-ups be moved to the waiting list (with an email), or should everyone keep their place?

**A.** Everyone keeps their place. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** If a member who is already going or waiting signs up again for the same trip, should it be refused (4xx/409) or just return their current status unchanged, with no extra email?

**A.** Don't refuse it. Return a 200 with their current state, the same place or waiting position as before. They click twice, and an error makes them phone.

**Q5.** If a member who is neither going nor waiting drops out, should that be a 4xx error or a harmless 200?

**A.** A harmless 200 with their current state. They click twice, and an error makes them phone the organiser.

**Q6.** Should signup be refused when a trip is cancelled or its start time has passed?

**A.** Yes, once the start time has passed nobody can sign up. I haven't thought about cancelled trips. Your call.

**Q7.** Should dropping out be refused after the trip has started or been cancelled, or after some cut-off before the start? If so, what cut-off?

**A.** There's no cut-off before the start. After the trip has started it's too late: refuse it with a plain message saying the trip has started, and keep them shown as going. I haven't thought about cancelled trips. Your call.

**Q8.** When a trip is cancelled, should everyone going and waiting be emailed, should reminders stop, and should signup, dropout and edits be refused afterwards?

**A.** Yes, email everyone going or waiting, and keep the trip in the list marked `cancelled: true`. A trip that vanishes makes people phone. I haven't thought about reminders or edits after cancelling. Your call.

**Q9.** If an organiser changes a trip's starts_at (or title), should going and waiting members be emailed with the old and new values, and should the reminder move to the new time (and be re-sent if it already went out)?

**A.** I haven't thought about that. Your call.

**Q10.** How long before the trip should the reminder be sent (e.g. 24 or 48 hours), and should it go only to members who are going, not those waiting?

**A.** One reminder, two days before at 09:00 club time, only to people with a place, and it tells them how to drop out. Two days leaves time to fill a freed place before the last-24-hours rule starts. Put it in the config as `reminder_days` and `reminder_hour`.

**Q11.** If a trip is created or moved so that the reminder time is already past (or a member signs up inside the reminder lead time), should a reminder be sent immediately or skipped? Should a trip with a start time in the past be rejected?

**A.** If someone gets a place after the reminder time has passed, send them the reminder at once, one time. I haven't thought about trips created late or trips with a past start. Your call.

**Q12.** If the server restarts or the clock jumps past several reminder times at once, should each reminder still be sent exactly once per member per trip (never duplicated, never missed)?

**A.** Yes. Each reminder goes out exactly once, whatever the restarts or clock jumps do.

**Q13.** When an organiser deletes a member, should they be removed from all trips they are going or waiting on (freeing places, promoting waiting people and emailing them), and should their sessions and unused login links stop working immediately?

**A.** Don't delete them. Switch them off so they can't log in. Their places on future trips are freed and passed on by the normal rules, with the usual emails.

**Q14.** Should a deleted member's personal data (name, phone, email) be erased entirely, or kept in some form for past trip records?

**A.** Kept. They're switched off, not erased, because the club wants its trip history and past trips should still show them.

**Q15.** When an organiser removes a member, should that member get an email telling them?

**A.** No, the removed member gets no email.

**Q16.** How long should a login link stay valid, should it be single-use, and do earlier links stay valid when a member requests several?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing. I haven't thought about whether earlier links stay valid when they ask for several. Your call.

**Q17.** How long should a session last before expiring, and should re-logging in invalidate old sessions?

**A.** Ninety days. I haven't thought about whether logging in again ends the old sessions. Your call.

**Q18.** If POST /login/request is called with an email that isn't a member (or was deleted), should it still return an identical 200 and send nothing, so membership isn't revealed?

**A.** Yes. Give exactly the same reply and send nothing. Otherwise anyone can find out who's in the club.

**Q19.** Should login requests be rate-limited (per email and per client, e.g. one per minute or a few per hour) to prevent email flooding and token guessing?

**A.** At most three login links per email address per hour, and that counts addresses that aren't members too. The reply stays the same either way. I haven't thought about limiting per client. Your call.

**Q20.** Should the last remaining organiser be protected from deletion or demotion, and can an organiser delete themselves?

**A.** I haven't thought about that. Your call.

**Q21.** Can organisers create other organisers (POST /members with organiser true), and can an organiser be promoted or demoted later (e.g. via PATCH /members/{id}), or is organiser status fixed at creation?

**A.** I haven't thought about that. Your call.

**Q22.** Should the first organiser (from ORGANISER_EMAIL) be able to log in at first start without being created through POST /members, and is that account protected from deletion?

**A.** I haven't thought about that. Your call.

**Q23.** If POST /members is called with an email that already exists (compared case-insensitively?), should it be refused with 409?

**A.** Yes, refuse it with a plain message. Every member has their own address, compared ignoring case and spaces. I haven't thought about the exact status code. Your call.

**Q24.** Validation: should places of 0, negative, non-integer or huge values be refused (including via PATCH, where 0 would effectively close the trip)? Should an invalid or non-UTC starts_at be refused on create and patch?

**A.** I haven't thought about that. Your call.

**Q25.** Should members see a trip's places_taken as only the going count (not waiting), and may I add a `cancelled` field to trips?

**A.** Yes, `places_taken` counts the places held by people going, and a member with a guest counts as two. Yes, a cancelled trip has `"cancelled": true`.

**Q26.** Should a member see their own status and position on a trip (and should positions shift when someone ahead drops out, with or without telling those behind by email)?

**A.** Yes. A member sees their own state under `me`: going, waiting with their own `position`, offered, or none. They aren't shown how long the list is or who is on it. Positions move up with no gaps. I haven't thought about emailing the people behind. Your call.

**Q27.** Can members see other members' names, phone numbers or who else is going on a trip, or only organisers?

**A.** A member with a place sees the others going as first name and initial, like `{"name": "Mary O."}` in the `going` list. A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because phone numbers must not get around.

**Q28.** Should GET /trips include cancelled or past trips, and should members still see trips that have already started?

**A.** List trips soonest first and leave past trips out unless asked for. Cancelled trips stay in, marked cancelled, so people don't phone.

**Q29.** If two people sign up at the same moment for the last place, is it fine to guarantee exactly one winner, with the waiting list ordered strictly by arrival?

**A.** Yes. Exactly one gets it, and the waiting list follows arrival order with no gaps or repeats. A double-booked seat strands someone.

**Q30.** If someone who dropped out (including someone promoted from waiting) signs up again, should they go to the back of the waiting list, or get a place if one is free?

**A.** If a place is free, they get it. If they have to wait, they go to the back of the waiting list.

**Q31.** Should members get a confirmation email when they sign up (going or waiting) or drop out themselves, or only emails for changes they didn't cause?

**A.** I haven't thought about that. Your call.

**Q32.** Should organisers receive any emails or notifications (e.g. a dropout close to the start, a trip filling up, a cancellation or change), or only the same emails as members?

**A.** I haven't thought about that. Your call.

**Q33.** For unauthenticated or expired sessions, non-organiser calls to organiser endpoints, and unknown trip or member ids, should I use 401, 403 and 404 respectively?

**A.** That's up to you.

**Q34.** Can any organiser edit, cancel or view any trip, or only the one who created it? If an organiser leaves or is demoted, should their trips stay as they are or be reassigned?

**A.** Any organiser can do anything on any trip. Each trip has `contacts`, a list of organisers that starts as the one who made it and can be changed with `PATCH /trips/{id}`. If none is left, replies go to the `club_contact` in the config.

**Q35.** When an organiser adds a member with POST /members, should the new member get a welcome email, and should it include a login link or just tell them to request one?

**A.** I haven't thought about that. Your call.

**Q36.** What should the reminder email contain (title, start time, organiser contact, meeting details), and should trips get a meeting-point or description field? What club name, tone and sign-off should emails use?

**A.** Plain sentences from a named person, and the reminder must say how to drop out. The club name comes from `club_name` in the config. Keep the wording in files under `templates/`, one per kind of mail, so the secretary can reword them. I haven't thought about a meeting-point field. Your call.

**Q37.** Should emails show the trip start time in UTC or in a specific local timezone for the club (which one)?

**A.** The club's own time zone, set once in the config as `timezone`, `Europe/London` if absent. Write times as 24-hour HH:MM. Everyone is in one place, so 9:00 must mean 9:00.

**Q38.** Should a member be able to sign up for two trips that overlap in time, or is that unrestricted?

**A.** I haven't thought about that. Your call.

**Q39.** Should members be able to edit their own name, phone or email, or only organisers?

**A.** I haven't thought about that. Your call.

**Q40.** How long should emails in the outbox and personal data be kept, and is it acceptable that outbox files hold raw login links in plain text on disk?

**A.** I haven't thought about that. Your call.

**Q41.** Guests: the contract has no guest field and signup takes `{}`. Is there a guest feature to build (a member with a guest counts as two places)? If so, how is a guest added (a field such as `{"guest": true}` on signup, or a separate call), who can add one, and can it be changed after signing up? Or should I ignore guests so that one member is one place?

**A.** Yes, build guests. A member may bring one named guest per trip, and the guest takes a place. Put `guest_name` in the sign-up body, and a booking with a guest counts as two in `places_taken`. The member adds their own guest, and an organiser can do it for them with `member_id` and `guest_name`. I haven't thought about changing it after signing up. Your call.

**Q42.** Should an 'offered' state or offer step exist at all, given that promotion from the waiting list is automatic and immediate? Or can `me` show only going, waiting or none, with only 'you now have a place' emails and no accept-within-a-time step?

**A.** Yes, keep an offered state. In the last 24 hours before a trip a freed place isn't given out automatically. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept` and `{}`, answering `{"status": "going"}`. Someone moved up an hour before may never see it, and then the seat goes empty.

**Q43.** You mentioned a 'last-24-hours rule', but also said there is no cut-off before the start. Is there any rule in the final 24 hours (no dropouts, no sign-ups, promotion stops) that I should enforce or mention in the reminder, or should I ignore it?

**A.** There is one rule, and it's about freed places, not dropping out or signing up. From 24 hours before the start, a freed place isn't handed to the first person waiting. Everyone waiting is emailed and the first to accept gets it. The hours are `late_window_hours` in the config. I haven't thought about mentioning it in the reminder. Your call.

**Q44.** When a place frees up (a dropout, or an organiser changing places) and the first waiting person needs more places than are free (for example a member with a guest needs two and only one is free), should I hold the place for them or skip to the next person who fits? Should promotion always go strictly in waiting order, or may smaller parties behind jump ahead?

**A.** Skip to the next person who fits. If one place frees and a member with a guest is first in line, a single behind them gets it, and the pair stays first for when two are free. An empty seat is worse than a skipped turn.

**Q45.** Whose name should emails be signed with and who do replies go to? Is it the trip's first contact organiser (with their name and email, and perhaps phone, in the body and as Reply-To), or all contacts? And what name should I use when it falls back to `club_contact`?

**A.** Replies go to all the trip's contacts, not just the first. Each mail carries `reply_to` as a list of their addresses. I haven't thought about whose name it's signed with, or what name to use for the `club_contact` fallback. Your call.

**Q46.** When a member is removed (switched off), should they still appear by name (and for organisers, with phone) in the `going` list and history of trips that already started or are past, or only in the organiser view? Is it right that only future trips lose them?

**A.** Yes, only future trips lose them. Their places on future trips are freed and passed on, and past trips still show them as they were. The club wants its trip history.

**Q47.** When a place is freed and passed on, is it acceptable to email only the person promoted and the organiser contacts, not the others who move up the waiting list?

**A.** The person who moves up gets an email, that much is settled. I haven't thought about emailing the people behind them or the organisers. Your call.

**Q48.** Should a removed member's email address be reusable, so that an organiser re-adding it reactivates the old record and its history, or should POST /members return 409 for it?

**A.** I haven't thought about that. Your call.

**Q49.** Can members see a trip's `contacts` (the organisers' names and email addresses), or only the organiser's name, or nothing? Phone numbers stay organiser-only either way.

**A.** I haven't thought about that. Your call.

**Q50.** Should the first organiser from ORGANISER_EMAIL be protected from deletion or demotion? More generally, should the last remaining active organiser be unremovable, and should an organiser be unable to delete themselves? Who is in charge if the first organiser is removed anyway?

**A.** I haven't thought about that. Your call.

**Q51.** Can an organiser make another member an organiser, or demote one, after creation (POST /members with organiser true to create one, PATCH /members/{id} with organiser true/false to promote or demote), subject to the last-organiser protection?

**A.** I haven't thought about that. Your call.

**Q52.** For trip `contacts`: may PATCH /trips/{id} set any active organiser ids (not just the creator), and may the list be empty, with replies then going to `club_contact`? When an organiser is removed or demoted, should they drop out of every trip's `contacts` and have their sessions and login links stop working immediately?

**A.** Yes, `contacts` can be any organisers, set with `PATCH /trips/{id}`, and it can be empty. When it is, replies go to `club_contact`. A removed member can't log in any more. I haven't thought about taking them off trip contacts, or about demotion. Your call.

**Q53.** Should organisers get any emails of their own, such as when they are added as a contact on a trip, when a trip changes hands, or when a member drops out within 24 hours of the start? Or no organiser emails at all?

**A.** I haven't thought about that. Your call.

**Q54.** If an organiser creates a trip starting in the past, or changes `starts_at` to a time that has already passed, should I refuse it with a 4xx? I plan to refuse both.

**A.** I haven't thought about that. Your call.

**Q55.** Is it OK for the outbox files to keep the full login link in plain text, as the contract requires, while the server stores only a hash of each token? Disk access to the data folder would then be enough to log in as someone until the link expires.

**A.** I haven't thought about that. Your call.
