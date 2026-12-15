# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting be moved in automatically and emailed, or be offered the place and have to accept it within a time limit (and if so, how long)?

**A.** Moved in automatically, and they get an email saying so. It's fair and it's no work for the organiser.

**Q2.** Is there a cut-off for dropping out (e.g. 48 hours before the start), and if someone needs to drop out after it, what should happen to them and to the free place?

**A.** I haven't thought about that. Your call.

**Q3.** Until when can members sign up or join the waiting list: right up to the start time, or does it close earlier?

**A.** Right up to the start time. Once a trip has started nobody can sign up.

**Q4.** If a place frees up shortly before the trip, should waiting people still be moved in automatically, and if there is a point where this stops, how long before the start?

**A.** No. In the last 24 hours a freed place isn't handed out automatically. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before may never see it, and the seat goes empty. Put the 24 in the config as `late_window_hours`.

**Q5.** If an organiser reduces the number of places below the number already going, should the change be refused, should the latest sign-ups be moved to the front of the waiting list, or should everyone keep their place with the trip over-full?

**A.** Everyone keeps their place and the trip is over-full. It takes no more sign-ups, and nobody moves up off the waiting list until it's back under the limit. The organiser sorts it out; the tool doesn't throw anyone off a trip by itself.

**Q6.** Can organisers add or remove a particular member from a trip on their behalf, for example for someone who phones in?

**A.** Yes, some members phone. The organiser's sign-up or drop-out call carries `member_id`, and the member gets an email about it. A member can't do that for someone else.

**Q7.** Can organisers override the limit or reorder the waiting list, for instance to give a leader or driver a guaranteed place?

**A.** I haven't thought about that. Your call.

**Q8.** Do organisers take up one of the limited places when they go on a trip, and can they sign up like any other member?

**A.** I haven't thought about that. Your call.

**Q9.** Can members bring guests or sign up someone else, using an extra place, or is it strictly one place per member?

**A.** A member can bring one guest per trip, and the guest takes a place. Partners come along, but more than one crowds members out. The sign-up carries `guest_name`, and a booking with a guest counts as 2 in `places_taken`.

**Q10.** Do any members share an email address (such as couples), and if so, do they need to sign up separately?

**A.** Every member has their own address. A second member with the same address is refused, and addresses are compared ignoring case and spaces.

**Q11.** Which changes to a trip should be emailed (date/time, title, number of places, cancellation), and should waiting people get them as well as those going?

**A.** When a trip is cancelled, everyone signed up or waiting gets an email, and the trip stays in the list marked `cancelled: true`. A trip that just vanishes makes people phone. Ask me about specifics.

**Q12.** How long before a trip should the reminder be sent, should there be more than one, and should it go only to those with a place or also to those waiting?

**A.** One reminder, 2 days before at 09:00 club time, only to people with a place, and it tells them how to drop out. Two days leaves time to fill a freed place before the 24-hour rule starts. Keep them in the config as `reminder_days` and `reminder_hour`.

**Q13.** If someone gets a place (by signing up or moving off the waiting list) after the reminder time has passed, should they get a reminder straight away?

**A.** Yes, they get it straight away, just the once.

**Q14.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only for changes made by others or automatically?

**A.** I haven't thought about that. Your call.

**Q15.** Should organisers be emailed about anything, such as a late dropout, someone being moved up from the waiting list or a trip filling up?

**A.** I haven't thought about that. Your call.

**Q16.** Is there any limit on how many upcoming trips a member can be signed up or waiting for, or any rule against two trips that overlap in time?

**A.** I haven't thought about that. Your call.

**Q17.** If a trip's date changes, should everyone keep their place and position automatically?

**A.** I haven't thought about that. Your call.

**Q18.** If someone drops out and then signs up again, do they go to the back of the queue like anyone else?

**A.** Yes, they go to the back like anyone else.

**Q19.** Should ordinary members be able to see who else is going on a trip, or only the numbers plus their own status and waiting position?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place only sees how many are going. Phone numbers and full names are for organisers only, because they mustn't get around.

**Q20.** Should any organiser be able to manage every trip, or are trips managed only by the organiser who created them?

**A.** Any organiser can do anything on any trip.

**Q21.** Besides title, start time and places, do trips need other details such as meeting point, description or difficulty to appear in the listing and emails?

**A.** I haven't thought about that. Your call.

**Q22.** Trip times are given in UTC; which time zone should emails show to members?

**A.** The club's own time zone, set once in the config as `timezone`, `Europe/London` if it isn't set. Everyone's in one place, so 9:00 has to mean 9:00. Write the times as 24-hour HH:MM.

**Q23.** When a member is removed from the club, should they be dropped from all upcoming trips with waiting people moved up, and should their name and history stay in the records of past trips?

**A.** Yes. They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on the normal way, and past trips still show them. The club wants its trip history. They don't get an email about it.

**Q24.** Do you have an existing member list that needs importing, or will organisers add members one at a time?

**A.** I haven't thought about that. Your call.

**Q25.** Do you need organisers to be able to promote or demote other organisers after they are added, or to edit a member's name, email or phone?

**A.** I haven't thought about that. Your call.

**Q26.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open the email days late and click twice, and nothing here is worth stealing.

**Q27.** Once logged in, how long should a member stay logged in before needing a new link?

**A.** 90 days. They shouldn't keep having to ask for links.

**Q28.** Do trips need a time when sign-ups open, or are they open as soon as the organiser creates them?

**A.** I haven't thought about that. Your call.

**Q29.** Is there any penalty or restriction for members who drop out late or don't turn up?

**A.** I haven't thought about that. Your call.

**Q30.** Should the trip list show past and cancelled trips, or only upcoming ones?

**A.** Upcoming ones, soonest first, with past trips left out unless someone asks for them. A cancelled trip stays in the list, marked cancelled, because a trip that vanishes makes people phone.

**Q31.** Can a cancelled trip be reinstated, or would organisers just create a new one?

**A.** I haven't thought about that. Your call.

**Q32.** Can a removed member be added again later with the same email, and should their old history come back?

**A.** I haven't thought about that. Your call.

**Q33.** If only one place frees up and the first person waiting has a guest (needs two), should we skip to the next person who fits, hold the place until a second one frees up, or offer the member the place without their guest?

**A.** Skip to the next person who needs only one place and give it to them. The pair stays first in line and moves up when two places are free. An empty seat is worse than a skipped turn.

**Q34.** If a member bringing a guest signs up when only one place is left, should both go on the waiting list, or can the member take the place and the guest wait?

**A.** They wait together as one booking. A guest never holds a place or waits on their own.

**Q35.** In the last 24 hours, while people are still waiting, is a freed place reserved for those waiting to accept, or can any member who signs up first take it, including one who isn't on the waiting list?

**A.** I haven't thought about that. Your call.

**Q36.** Can someone who is already going or waiting add or remove a guest without dropping out and losing their place or queue position, and if adding one when the trip is full, what should happen to their own place?

**A.** Adding a guest is just a second `POST /trips/{id}/signup` with `guest_name`, so they don't drop out to do it. If the trip is full, it's refused with a plain message and their own booking stays exactly as it was, because a guest never waits alone. Taking a guest off I haven't thought about, so that's your call.

**Q37.** If an organiser increases the number of places, should waiting people move up exactly as after a dropout, including having to accept in the last 24 hours?

**A.** Yes, they move up by the normal rules and get an email. That includes the last 24 hours, where it's everyone emailed and first to accept.

**Q38.** When an organiser edits a trip, which changes (date or start time, title, number of places) should be emailed, and should they go to those with a place, those waiting, or both (apart from telling people who get a place as a result)?

**A.** I haven't thought about that. Your call.

**Q39.** If a trip's date or time changes after the reminder has gone out, should people get a new reminder for the new date?

**A.** I haven't thought about that. Your call.

**Q40.** When a member brings a guest, what should other members with a place see for the guest: the guest's first name and initial (e.g. "Mary O."), something like "Mary O.'s guest", or nothing?

**A.** I haven't thought about that. Your call.

**Q41.** You said past trips are left out unless someone asks for them: does whoever is building the screens expect a particular way of asking, such as `GET /trips?past=true`, and can any member ask?

**A.** I haven't thought about that. Your call.

**Q42.** Where should the config settings (`timezone`, `late_window_hours`, `reminder_days`, `reminder_hour`) live: is there a particular file name and location you or whoever runs it expects?

**A.** In `DATA_DIR/config.json`, read when the server starts, and every key is optional. The numbers will be argued about at the next committee meeting, so they mustn't be in the code.
