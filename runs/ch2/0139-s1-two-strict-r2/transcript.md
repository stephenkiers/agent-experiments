# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip (someone drops out or places are increased), should the first person on the waiting list be moved in automatically and emailed, or be offered the place and have to accept by a deadline (and if so, how long)?

**A.** Moved in automatically and emailed. That's fair and it's no work for the organiser. The same happens when an organiser adds places.

**Q2.** Is there a cut-off before a trip after which members can no longer sign up or drop out (for example, 48 hours before), and if so how long before? What should happen to a late drop-out, and can organisers still make changes on a member's behalf after the cut-off?

**A.** There's no early cut-off. Members can sign up or drop out right up to the start, because an empty seat is the worst outcome. In the last 24 hours a freed place isn't handed out automatically. Everyone waiting is emailed and the first to accept gets it, and that window is `late_window_hours` in the config. Organisers can act for a member just as the member could, since there's no cut-off to get past.

**Q3.** Should automatic promotion from the waiting list stop close to the trip, so nobody is given a place at too short notice? If so, how long before the start?

**A.** Yes, in the last 24 hours. A freed place then isn't given automatically. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before might never see it, and the seat goes empty. The hours are `late_window_hours` in the config.

**Q4.** Do organisers need to be able to add or remove a particular member from a trip themselves, for example for someone who phones in?

**A.** Yes. An organiser can sign a member up or drop them out on their behalf, by putting `member_id` in the body, and the member gets an email. Some of them phone.

**Q5.** If an organiser reduces the number of places below the number already going, should the change be refused, should the last people to sign up be moved to the front of the waiting list, or should everyone keep their place with the trip over capacity?

**A.** Everyone keeps their place and the trip is over-full. It takes no more sign-ups until it's back under, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q6.** Besides title, start time and number of places, does a trip need anything else, such as a meeting point, description, end time, distance, difficulty or cost?

**A.** I haven't thought about that. Your call.

**Q7.** Can members bring guests who take up a place?

**A.** Yes, one guest per trip. The guest is named and takes a place, so call the field `guest_name`. Partners come along, and more than one guest would crowd members out.

**Q8.** Is there anything else members need to provide when signing up for a particular trip, such as an emergency contact or car-share details?

**A.** I haven't thought about that. Your call.

**Q9.** Do organisers who go on a trip take up one of its places and sign up the same way as other members?

**A.** I haven't thought about that. Your call.

**Q10.** Which changes to a trip (date or time, title, places, cancellation) should send an email, and should people on the waiting list get these as well as those going?

**A.** A cancellation emails everyone, both those going and those waiting, and the trip stays in the list with `cancelled: true`. A trip that vanishes makes people phone. I haven't thought about the other changes. Your call.

**Q11.** Should members get a confirmation email for things they do themselves (signing up, joining the waiting list, dropping out), or only for changes made by others or by the system?

**A.** When an organiser does something for them, they're emailed. For things they do themselves, I haven't thought about it. Your call.

**Q12.** How long before a trip should the reminder go out?

**A.** Two days before, at 09:00 club time, set as `reminder_days` and `reminder_hour` in the config. Two days gives time to fill a freed place before the last-24-hours rule starts.

**Q13.** Should people on the waiting list get any message at reminder time, or a final 'you didn't get a place' email, or should only those going hear anything?

**A.** Only people with a place get the reminder, and it tells them how to drop out. I haven't thought about a 'you didn't get a place' email. Your call.

**Q14.** If someone gets a place (by signing up or from the waiting list) after the reminder time has already passed, should they get a reminder straight away?

**A.** Yes, send it straight away, and only once.

**Q15.** If a trip's date or time changes after the reminder has gone out, should a new reminder be sent?

**A.** I haven't thought about that. Your call.

**Q16.** Should members be emailed when a new trip is announced?

**A.** I haven't thought about that. Your call.

**Q17.** Should organisers be emailed about anything, such as a drop-out or promotion (particularly close to the trip) or a place left unfilled? If so, which organisers?

**A.** Yes, if a place is still empty a set number of hours before the start. That's `empty_place_alert_hours`, 6 unless changed. The email goes to the trip's contacts. I haven't thought about drop-outs or promotions.

**Q18.** If someone drops out and then signs up again, do they go to the back of the queue like anyone else?

**A.** Yes, they go to the back.

**Q19.** Should ordinary members see their own status (going, or waiting and at what position) when they view trips?

**A.** Yes. They see their own state under `me` in the trip: going, waiting with their `position`, offered, or none. They aren't shown how long the waiting list is or who's on it. Organisers see all of it.

**Q20.** What should ordinary members see about other people on a trip: only the number of places taken, names, or names and phone numbers?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because phone numbers must not get around.

**Q21.** Can a member be on two trips that overlap or fall on the same day, or should that be prevented?

**A.** I haven't thought about that. Your call.

**Q22.** Is there any limit on how many upcoming trips or waiting lists one member can be on at once?

**A.** I haven't thought about that. Your call.

**Q23.** Once a trip has started, should sign-ups, drop-outs and organiser edits all be blocked?

**A.** Sign-ups are blocked once a trip has started. Drop-outs are refused too, with a plain message that the trip has started, and the record still shows them as going. I haven't thought about organiser edits. Your call.

**Q24.** When a member is removed from the club, should they be taken off all future trips (letting waiting people move up), should they get an email about it, and should their name stay in records of past trips?

**A.** They're switched off, not deleted. Their places on future trips are freed and passed on to people waiting. They get no email, and past trips still show them. The club wants its trip history.

**Q25.** Can organisers make other members organisers or remove that role later, and should the system protect the first or last remaining organiser from being removed?

**A.** I haven't thought about that. Your call.

**Q26.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it works more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q27.** How long should a member stay logged in before needing a new link?

**A.** 90 days.

**Q28.** If someone asks for a login link with an email address that isn't a member's, is it right to send nothing and show the same reply as for a member?

**A.** Yes. Send nothing, and give the same reply as for a member. Otherwise anyone could find out who's in the club.

**Q29.** Do you have an existing member list that needs importing, or will organisers add people one at a time?

**A.** I haven't thought about that. Your call.

**Q30.** Should emails and reminders show times in UK local time (including summer time) or another time zone?

**A.** The club's own time zone, set once as `timezone` in the config. It's `Europe/London` unless changed, so UK time with summer time. Everyone's in one place, so 9:00 has to mean 9:00.

**Q31.** How long should you keep members' personal details and trip history after they leave the club or a trip has passed?

**A.** I haven't thought about that. Your call.

**Q32.** Should the trip list include past and cancelled trips, or only upcoming ones?

**A.** Past trips are left out unless someone asks for them, and the list runs soonest first. Cancelled trips stay in the list, marked cancelled.

**Q33.** Can a cancelled trip be reinstated, or would the organiser just create a new one?

**A.** I haven't thought about that. Your call.

**Q34.** If a removed member is added again with the same email address, should their old record be restored?

**A.** I haven't thought about that. Your call.

**Q35.** If someone bringing a guest needs two places and only one frees up, should we skip them for the next person who fits (they keep their spot in the queue), hold the place until two are free, or offer the member one place without the guest?

**A.** Skip them for the next person who needs only one place, and they stay first in the queue until two places are free. An empty seat is worse than a skipped turn.

**Q36.** In the last 24 hours, if a place is free while others are waiting, can a member who isn't on the waiting list sign up and take it straight away, or must they join the list and be offered it along with everyone else?

**A.** I haven't thought about that. Your call.

**Q37.** When the last 24 hours begin and a place is already free with people still waiting (for example because the person first in line has a guest and didn't fit), should everyone waiting be emailed an offer then?

**A.** Yes. Once the last 24 hours start, everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up that late might never see it, and the seat would go empty.

**Q38.** Can a member who already has a place or is waiting add, change or remove their guest later (for example, dropping just the guest) without losing their own place or position, and if so how would you like that call to work?

**A.** I haven't thought about that. Your call.

**Q39.** The empty-place alert goes to the trip's contacts: who are they, how does an organiser set them for each trip (field name and format, e.g. member ids or email addresses), and who gets the alert if a trip has none?

**A.** Any organiser can act on any trip. Each trip has `contacts`, a list of organiser member ids that starts as the organiser who made it and is changed with `PATCH /trips/{id}`. If none are left, it goes to the `club_contact` address in the config.

**Q40.** Should members with a place see other people's guests in the list of who's going, and if so how (e.g. "Sam P.", "guest of Mary O.", or only counted in the total)?

**A.** I haven't thought about that. Your call.

**Q41.** Where should the `config` settings (`timezone`, `late_window_hours`, `reminder_days` and so on) live and in what format: a JSON file such as `DATA_DIR/config.json`, environment variables, or somewhere else you expect?

**A.** In a JSON file, `DATA_DIR/config.json`, not in code, and read at start. Every key is optional and falls back to its default. The numbers will be argued about at the next committee meeting.
