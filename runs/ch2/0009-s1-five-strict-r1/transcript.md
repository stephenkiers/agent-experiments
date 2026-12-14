# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically (and be emailed), or be offered it and have to confirm within a time limit (and if so, how long)?

**A.** Automatically. The first person waiting gets it and is emailed. It's fair and it's no work for the organiser.

**Q2.** Is there a cut-off after which members can no longer sign up or drop out (for example 48 hours before the start, or only once the trip has started)? If so, what is it?

**A.** There's no earlier cut-off. Sign-up closes when the trip starts. Dropping out after the start is refused with a plain message saying the trip has started, and they still show as going.

**Q3.** Is there a point close to the trip (say within a day of the start) after which people on the waiting list are no longer moved up automatically? If so, when?

**A.** Yes, from 24 hours before the start. After that a freed place isn't given out automatically. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before might never see it, and the seat goes empty. The hours are `late_window_hours` in the config.

**Q4.** If someone needs to drop out late (after any cut-off or close to the start), what should happen: can they still do it, is there any consequence, does the organiser need telling, and is the next person waiting still moved up?

**A.** They can still drop out any time before the start, and the place is freed. Inside the last 24 hours it's not passed on automatically. Everyone waiting is emailed and the first to accept gets it. I haven't thought about consequences or telling the organiser. Your call.

**Q5.** If an organiser reduces the number of places below the number already going, what should happen: refuse the change, move the latest sign-ups to the front of the waiting list, or keep everyone and let the trip be over-full with no new sign-ups?

**A.** Keep everyone. The trip is over-full and takes no new sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q6.** Can organisers add or remove a member on a trip on their behalf (for example someone who phones in), and if so, may they exceed the places limit or jump the waiting-list order?

**A.** Yes. An organiser can sign a member up or drop them out on their behalf, passing `member_id`, and the member is emailed, because some members phone. As for going over the limit or jumping the queue, I haven't thought about that. Your call.

**Q7.** Which trip changes should email members (date/time, title, number of places, cancellation), and should people on the waiting list be told as well as those going?

**A.** Cancellation emails everyone, going and waiting alike. A trip that vanishes makes people phone. I haven't thought about the other changes. Your call.

**Q8.** If a trip's date or time is moved, should people keep their places and waiting-list positions?

**A.** I haven't thought about that. Your call.

**Q9.** How long before a trip should the reminder go out, and should there be more than one?

**A.** Just one, 2 days before at 09:00 club time, and it says how to drop out. Two days gives time to fill a freed place before the 24-hour rule starts. The settings are `reminder_days` and `reminder_hour`.

**Q10.** Should people on the waiting list get a reminder or any other message before the trip (for example, to say they didn't get a place), or only those with a place?

**A.** The reminder goes only to people with a place. I haven't thought about any other message for those waiting. Your call.

**Q11.** If someone signs up or is moved up from the waiting list after the reminder time has passed, should they get the reminder straight away, or not at all?

**A.** Straight away, once.

**Q12.** If a trip's date is moved after the reminder has gone out, should a new reminder be sent for the new date?

**A.** I haven't thought about that. Your call.

**Q13.** Should members get a confirmation email when they sign up, join the waiting list or drop out themselves, or only when something happens that they didn't do (such as being moved up)?

**A.** I haven't thought about that. Your call.

**Q14.** Should organisers be emailed about activity on trips (drop-outs, a trip filling up, someone being moved up), and if so, which organisers and in what circumstances?

**A.** I haven't thought about that. Your call.

**Q15.** If an organiser increases the number of places, should people on the waiting list be moved up automatically in order?

**A.** Yes. They move up by the normal rules and get an email.

**Q16.** Should ordinary members be able to see the names of others going or waiting, or only the number of places taken?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.", in the `going` list. Someone without a place only sees how many are going. Full names and phone numbers are for organisers only, because phone numbers must not get around.

**Q17.** Should members see their own status on each trip (going, or waiting and their position) in the trip list and trip details?

**A.** Yes. A member sees their own state on a trip in `me`: going, waiting with their `position`, offered, or none. They aren't shown how long the waiting list is or who's on it.

**Q18.** Can organisers sign up for trips as ordinary participants and take up a place, including on a trip they are leading?

**A.** I haven't thought about that. Your call.

**Q19.** Is it strictly one place per member, or can members bring guests or book for someone else?

**A.** A member may bring one guest per trip, named in `guest_name`, and the guest takes a place. Partners come along, but more than one crowds members out.

**Q20.** Is there any limit on how many upcoming trips a member can be signed up or waiting for, or any rule against booking trips on the same day or at overlapping times?

**A.** I haven't thought about that. Your call.

**Q21.** Can members sign up as soon as a trip is created, or should sign-up open on a particular date or give some members priority?

**A.** I haven't thought about that. Your call.

**Q22.** If someone drops out and then signs up again, should they go to the back of the queue like anyone else?

**A.** Yes, they go to the back.

**Q23.** Are all organisers equal (any of them can manage any trip and add or remove members), or does each trip belong to the organiser who created it?

**A.** All equal. Any organiser can do anything on any trip. Each trip has `contacts`, a list of organisers that starts with whoever made it and can be changed with `PATCH /trips/{id}`, and replies to trip mail go to them.

**Q24.** When a member is removed from the club, should they be taken off all upcoming trips (moving waiting people up), and should they, the organisers or anyone else be emailed?

**A.** Yes. Their places on future trips are freed and passed on to people waiting by the usual rules. The removed member gets no mail. Whether anyone else is told, I haven't thought about. Your call.

**Q25.** When a member is removed, should they be logged out immediately?

**A.** Yes. They're switched off and can't log in.

**Q26.** Should a removed member's past trip records be kept or erased, and if they are added again with the same email, should their old record come back or should they start fresh?

**A.** Kept. They're switched off, not deleted, and past trips still show them, because the club wants its history. As for coming back with the same email, I haven't thought about that. Your call.

**Q27.** What time zone should trip dates and times in emails and on screen be shown in (for example UK time), or is UTC acceptable?

**A.** The club's own time zone, set once as `timezone` in the config, `Europe/London` if it's not set. Everyone's in one place, so 9:00 must mean 9:00.

**Q28.** Do trips need other details, such as a description, meeting point, cost or difficulty, that should be stored, shown and included in emails?

**A.** I haven't thought about that. Your call.

**Q29.** Is there anything about payment, attendance tracking or no-shows that the service needs to handle?

**A.** I haven't thought about that. Your call.

**Q30.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it works more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q31.** How long should a member stay logged in before needing a new link?

**A.** 90 days.

**Q32.** Should login requests from email addresses that no organiser has added be silently ignored, or is there any other way for a non-member to get in?

**A.** Ignored, and the reply looks exactly the same as for a member, so nobody can find out who's in the club. There's no other way in. Only people an organiser has added can log in.

**Q33.** Beyond adding and removing people, do organisers need to edit members' details or give and remove organiser rights, and can members update their own details?

**A.** I haven't thought about that. Your call.

**Q34.** Can any organiser create or remove other organisers, including the first one, as long as at least one remains?

**A.** I haven't thought about that. Your call.

**Q35.** Once a trip has started or been cancelled, should all changes to it (sign-up, drop-out, edits) be refused, and may organisers create a trip dated in the past?

**A.** Signing up and dropping out are refused once the trip has started. I haven't thought about edits or trips dated in the past. Your call.

**Q36.** Is cancelling a trip final, or might organisers need to reinstate it?

**A.** I haven't thought about that. Your call.

**Q37.** Should the trip list show past and cancelled trips, or only upcoming ones?

**A.** Upcoming trips, soonest first, with past ones left out unless asked for. Cancelled trips stay in the list marked `cancelled: true`, so nobody phones wondering where it went.

**Q38.** Should new members get a welcome email when an organiser adds them?

**A.** I haven't thought about that. Your call.

**Q39.** Do you need a limit on the length of a waiting list, or can any number of people wait?

**A.** I haven't thought about that. Your call.

**Q40.** If a member brings a guest (needing two places) but only one is free at sign-up, should both wait together, should the member take the place while the guest waits, or should the member choose?

**A.** Both wait together. A member and their guest are one booking, and a guest never waits or holds a place on their own.

**Q41.** If one place frees up and the first on the waiting list is a member with a guest, should it be held empty until two are free, go to the next person who needs only one, or be offered to the member alone?

**A.** It goes to the next person who needs only one place, and the member with the guest stays first in line. An empty seat is worse than a skipped turn.

**Q42.** Inside the last 24 hours, if a place is free and people are waiting, can someone not on the waiting list sign up and take it, or must they join the list? If nobody on the list accepts it, does it stay held until the trip starts?

**A.** Whether someone off the list can take it, I haven't thought about that. Your call. If nobody accepts, the offer stays open until the trip starts, and if the place is still empty a set number of hours before the start the trip's organisers are emailed. That's `empty_place_alert_hours`, 6 unless changed.

**Q43.** Once someone has been offered a place in the last 24 hours, can they decline or ignore it, stay on the waiting list until the trip starts, and be emailed again each time another place frees up?

**A.** I haven't thought about that. Your call.

**Q44.** If the last 24 hours begin and a trip already has a free place with people waiting (for example because its date was moved), should everyone waiting be emailed an offer at that point?

**A.** I haven't thought about that. Your call.

**Q45.** Can a member add, rename or remove a guest after signing up while keeping their own place or queue position, and through which call? If they add a guest to a full trip, what happens to the guest and to the member's own place?

**A.** Adding a guest later is just a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full it's refused with a plain message and their booking stays as it was, because a guest never waits alone. Renaming or removing a guest I haven't thought about. Your call.

**Q46.** How should a guest appear in the `going` and `waiting` lists (their own entry, or `guest_name` on the member's entry), and who besides the member and organisers should see the name, in full or shortened like "Mary O."?

**A.** In the organiser's `going` and `waiting` lists the guest is `guest_name` on the member's entry, not an entry of their own. Who else sees the guest's name I haven't thought about. Your call.

**Q47.** Should `contacts`, both when patching a trip and when reading it, hold member ids or email addresses, and who should be able to see it (all members or only organisers)?

**A.** `contacts` is a list of organiser member ids, set with `PATCH /trips/{id}`, starting as the organiser who made the trip. Who gets to see it I haven't thought about. Your call.

**Q48.** Replies to trip mail go to the contacts, so how should the outbox file show this: for example a `reply_to` field, and if so as a list of addresses or one comma-separated string?

**A.** A `reply_to` field on each mail file, as a list of addresses. Replies have to reach a person.

**Q49.** With no screens yet, how should the reminder tell people to drop out (for example a link of a particular form, or just "reply to this email")?

**A.** I haven't thought about that. Your call.

**Q50.** Is it right that "2 days before" at 09:00 means two calendar days before the trip's date, at 09:00 club time, including across summer time changes and for very early trips?

**A.** It's 09:00 in the club's own time zone, from `reminder_days` and `reminder_hour`. Exactly how the days are counted across summer time or for very early trips, I haven't thought about. Your call.

**Q51.** Is there an existing list of members to load at the start, or will organisers add all 200 one at a time through `POST /members`?

**A.** I haven't thought about that. Your call.

**Q52.** Do the screens or an existing system expect particular field names for `me` (for example `{"status": "waiting", "position": 2}`) and for guests in the `going` and `waiting` lists?

**A.** Yes. `me` is `{"status": "going" | "waiting" | "offered" | "none"}`, with `position` when waiting. Guests show as `guest_name` on the member's entry in the organiser's `going` and `waiting` lists.

**Q53.** How should past trips be requested from `GET /trips` (for example `?past=true`)?

**A.** I haven't thought about that. Your call.

**Q54.** Where should the config (`timezone`, `late_window_hours`, `reminder_days`, `reminder_hour`) live and in what format (for example `DATA_DIR/config.json` or environment variables), and do you expect a particular file name or these exact key names?

**A.** In `DATA_DIR/config.json`, read at start, with those exact key names and all of them optional: `timezone`, `late_window_hours`, `reminder_days`, `reminder_hour`, plus `club_name`, `guest_limit`, `empty_place_alert_hours`, `claim_hours` and `club_contact`. The numbers will be argued about at the next committee meeting, so they mustn't be in the code.
