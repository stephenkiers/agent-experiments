# Questions put to the client, and the client's answers

**Q1.** When a place frees up, should the first person on the waiting list get it automatically (and be emailed), or be offered it and have to accept within a time limit? If offered, how long do they have?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair and it's no work for the organiser.

**Q2.** Is there a cut-off for dropping out, for example no dropouts in the last 48 hours? If late dropouts are allowed, should anything different happen, such as organisers being told or the place not being passed on?

**A.** Dropping out late is fine, but in the last 24 hours the freed place isn't handed over automatically. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before may never see the mail, and the seat goes empty. The hours are `late_window_hours` in the config.

**Q3.** Is there a cut-off for signing up or for waiting-list promotion, for example nobody gets moved into a place less than 24 hours before the start?

**A.** Nobody can sign up once the trip has started. For moving people up, in the last 24 hours nobody is moved automatically. Everyone waiting is emailed and the first to accept gets it, because someone moved up at the last minute may not see it.

**Q4.** How long before a trip should the reminder go out, and should it go only to people with a place or also to those waiting?

**A.** One reminder, two days before at 09:00 club time, and only to people with a place. It should say how to drop out. Two days gives time to fill a freed place before the 24-hour rule starts. Put them in the config as `reminder_days` and `reminder_hour`.

**Q5.** If someone gets a place after the reminder time has passed (late signup or promotion), should they still get a reminder straight away?

**A.** Yes, send it to them straight away, just once.

**Q6.** If a trip's date or time changes, who should be emailed, and should a new reminder be sent for the new time even if the old one already went out?

**A.** I haven't thought about that. Your call.

**Q7.** If an organiser reduces the number of places below the number already going, what should happen: refuse the change, move the last to sign up to the top of the waiting list, or leave everyone going and overfull?

**A.** Leave everyone going. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q8.** Which changes to a trip should email members: title, start time, number of places, cancellation? And should waiting-list members get those emails too?

**A.** A cancellation emails everyone signed up or waiting, and the trip stays in the list marked `cancelled: true`. A trip that vanishes makes people phone. For the other changes, I haven't thought about that. Your call.

**Q9.** Should members get an email confirming their own actions (signing up, joining the waiting list, dropping out), or only when something happens that they didn't do themselves?

**A.** I haven't thought about that. Your call.

**Q10.** Should organisers be emailed about anything, such as a dropout, a trip filling up or a place being passed on? If so, which organisers?

**A.** I haven't thought about that. Your call.

**Q11.** Is there any limit on how many upcoming trips one member can be signed up or waiting for, or on overlapping trips on the same day?

**A.** I haven't thought about that. Your call.

**Q12.** If someone drops out and then signs up again, do they go to the back of the queue like anyone else?

**A.** Yes, they go to the back like anyone else.

**Q13.** Do organisers need to add or remove a particular person on a trip on their behalf, for example for a member who phones in? If so, may they go over the place limit?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, and the member is emailed. Some members phone. The organiser's request carries `member_id`. Going over the place limit I haven't thought about. Your call.

**Q14.** When a member is removed from the club, should they be taken off all upcoming trips (with waiting people moved up), and should they or anyone else be emailed?

**A.** Yes. They're switched off, their places on future trips are freed and passed on to people waiting by the normal rules, and those people get the usual mail. The removed member gets no mail.

**Q15.** Should a removed member's name and phone be deleted entirely, or kept in the records of past trips?

**A.** Kept. They're switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q16.** If a removed person is added again with the same email, should they be treated as a brand new member or get their old history back?

**A.** I haven't thought about that. Your call.

**Q17.** Can any organiser manage any trip and any member, including making or removing other organisers, or are there restrictions such as protecting the first organiser?

**A.** Any organiser can do anything on any trip. Making or removing organisers, or protecting the first one, I haven't thought about. Your call.

**Q18.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q19.** How long should someone stay logged in before needing a new link?

**A.** Ninety days.

**Q20.** If someone asks for a login link with an email that isn't a member, is it fine to reply exactly as normal and send nothing?

**A.** Yes, the same reply whether or not they're a member, and no mail goes out. Otherwise anyone could find out who's in the club.

**Q21.** Should ordinary members be able to see who else is going on a trip (names only, no phone numbers), or just the number of places taken?

**A.** Not quite either. A member with a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only.

**Q22.** Should a member be able to see their own status on each trip (going, or waiting and at what position)?

**A.** Yes. Give them a `me` with their status (going, waiting, offered or none) and their `position` when waiting. They aren't shown how long the waiting list is or who's on it. Organisers see all of it.

**Q23.** Should the trip list include past and cancelled trips, or only upcoming ones?

**A.** Past trips are left out unless asked for, soonest first. Cancelled trips stay in the list, marked `cancelled: true`.

**Q24.** Once a trip has started, should signups, dropouts and organiser edits all be blocked?

**A.** Sign-ups are blocked once it has started. Dropping out is refused with a plain message saying the trip has started, and they still show as going. Organiser edits after the start I haven't thought about. Your call.

**Q25.** What time zone should dates and times in emails be shown in (for example UK time, including summer time)?

**A.** The club's own time zone, set once as `timezone` in the config, `Europe/London` if it's not set, so summer time is included. Everyone's in one place, so 9:00 must mean 9:00. Write times as 24-hour HH:MM.

**Q26.** Is there anything else you expect a trip to hold, such as meeting point, description or cost, that should be included in emails?

**A.** I haven't thought about that. Your call.

**Q27.** Where should the config (`timezone`, `late_window_hours`, `reminder_days`, `reminder_hour`) live: is there a particular file name, location and format you expect, such as `config.json` in the repository root or under `DATA_DIR`?

**A.** In `DATA_DIR/config.json`, not in the code, with every key optional. The numbers will be argued about at the next committee meeting, so they have to be easy to change.

**Q28.** In the last 24 hours, if a place is free and people are waiting, can someone not on the waiting list sign up and take it directly, or must they join the waiting list and be offered it along with everyone else?

**A.** I haven't thought about that. Your call.

**Q29.** If a place was freed before the last 24 hours it goes to the first waiter automatically, but if an organiser moves the trip later so an open offer is no longer within 24 hours of the start, should the first person waiting then be given the place automatically?

**A.** I haven't thought about that. Your call.
