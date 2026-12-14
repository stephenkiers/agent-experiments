# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting be moved in automatically (and emailed), or offered the place and have to accept within a time limit?

**A.** Move them in automatically and email them. It's fair, and it's no work for the organiser.

**Q2.** Is there a cut-off after which members can't drop out or sign up (e.g. 48 hours before the start), and if someone drops out late, should the waiting list still move up and should organisers be told?

**A.** There's no cut-off before the start. Nobody can sign up once the trip has started. If a place frees in the last 24 hours, it isn't handed out automatically: everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before might never see it. The hours are `late_window_hours` in the config. Whether organisers are told about a late drop-out, I haven't thought about that. Your call.

**Q3.** How long before a trip should the reminder go out, and should it go only to people with a place or also to those waiting?

**A.** One reminder, two days before at 09:00 club time, and it should say how to drop out. Two days leaves time to fill a freed place before the last-24-hours rule kicks in. Put them in the config as `reminder_days` and `reminder_hour`. It goes only to people with a place.

**Q4.** If someone gets a place (by signing up or moving up) after the reminder time has already passed, should they still get a reminder straight away?

**A.** Yes, send it to them straight away, once.

**Q5.** If an organiser reduces the number of places below the number already going, what should happen: refuse the change, move the latest sign-ups to the front of the waiting list, or let the trip stay over-full?

**A.** Let it stay over-full. Nobody is removed, it takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q6.** Which changes to a trip should email members (date/time, title, places, cancellation), and should people on the waiting list get those emails too?

**A.** A cancellation emails everyone who's signed up or waiting, and the trip stays in the list with `cancelled: true`, because a trip that vanishes makes people phone. For the other changes, I haven't thought about that. Your call.

**Q7.** If a trip's date is changed, should people keep their places, and should a new reminder be sent even if one already went out?

**A.** I haven't thought about that. Your call.

**Q8.** Should members be emailed to confirm their own actions, such as signing up, joining the waiting list or dropping out, or only when something happens that they didn't do themselves?

**A.** I haven't thought about that. Your call.

**Q9.** Should organisers get any emails, for example when someone drops out or a trip fills up, and if so which organisers?

**A.** I haven't thought about that. Your call.

**Q10.** Can organisers add or remove a particular person on a trip, including squeezing someone in beyond the limit or changing the waiting order?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by passing `member_id`, and the member gets an email. Some members phone rather than use it. Squeezing someone in past the limit or changing the waiting order, I haven't thought about that. Your call.

**Q11.** When a member is removed from the club, should they be dropped from upcoming trips (letting the waiting list move up), and should they or anyone else be emailed?

**A.** Switch them off rather than delete them, because the club wants its trip history. Their places on future trips are freed and passed on to whoever is waiting, and past trips still show them. The removed member gets no email, but the people who move up get the usual mail.

**Q12.** Are there limits on how many trips one member can sign up for, such as overlapping dates or a maximum number at once?

**A.** One place per member on any trip. Beyond that I haven't thought about it. Your call.

**Q13.** Can members see who else is going on a trip (names only, or names and phone numbers), or is that for organisers only?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.". Full names and phone numbers are for organisers only, because phone numbers mustn't get around. A member without a place just sees how many are going.

**Q14.** Should any organiser be able to manage any trip, or only the organiser who created it?

**A.** Any organiser can do anything on any trip. There are only six of them, and they cover for each other.

**Q15.** Can organisers bring guests or non-members, or can members sign up a partner or friend along with themselves?

**A.** A member can bring one guest per trip, named, and the guest takes a place. Call the field `guest_name`, and put the limit in the config as `guest_limit`. Partners come along, but more than one guest crowds members out.

**Q16.** Do organisers take up one of the limited places when they go on a trip?

**A.** I haven't thought about that. Your call.

**Q17.** Should past and cancelled trips still appear in the trip list, or only upcoming ones?

**A.** Past trips are left out unless someone asks for them, and the list is soonest first. Cancelled trips stay in the list, marked cancelled.

**Q18.** What local time zone is the club in, so that dates and times in emails read correctly?

**A.** Every time should be in the club's own zone, set once, in both the emails and the screens. Everyone's in one place, so "9:00" has to mean 9:00. It's `timezone` in the config, defaulting to `Europe/London`.

**Q19.** Besides title, start time and places, do trips need other details such as meeting point, description or cost that should appear in emails?

**A.** I haven't thought about that. Your call.

**Q20.** How long should an emailed login link work, and how long should a member stay logged in before needing a new one?

**A.** Seven days, and it can be used more than once, because members open mail days late and click twice. Staying logged in lasts 90 days.

**Q21.** Do you need organisers to be able to edit a member's details, promote or demote organisers, or import your existing 200 members in one go?

**A.** Organisers add the members, with `POST /members`, and nobody registers themselves. Editing details, promoting organisers, and a bulk import, I haven't thought about those. Your call.

**Q22.** In the last 24 hours, while people are still waiting, should a freed place be held for them until one accepts or the trip starts, or can a member who isn't on the waiting list sign up and take it?

**A.** Hold it for them. The offer stays open to everyone waiting until the trip starts, and the first to accept gets it. Whether a member who isn't waiting can sign up and take it instead, I haven't thought about that. Your call.

**Q23.** If a member signs up with a guest and only one place is free, should both go on the waiting list, or should the member take the place and the guest wait?

**A.** Both go on the waiting list together. A member and their guest are one booking, and a guest never holds a place or waits on their own.

**Q24.** If the first person waiting needs two places (with a guest) and only one frees up, should the next person who fits move in ahead of them, or should the place be held until two are free?

**A.** The next person who needs only one place moves in ahead of them. The pair stays first in line and moves up when two places are free. An empty seat is worse than a skipped turn.

**Q25.** Can a member add or remove their guest after signing up without losing their own place or their spot in the queue?

**A.** Adding a guest later is just a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full, it's refused with a plain message and their booking stays as it was, because a guest never waits alone. Removing a guest afterwards, I haven't thought about that. Your call.

**Q26.** When an organiser adds places to a trip with a waiting list, should waiting people be moved in under the same rules as after a drop-out, including offer-and-accept in the last 24 hours?

**A.** Yes, the same rules as after a drop-out, with the usual mail. That includes offer-and-accept in the last 24 hours.

**Q27.** How should a guest appear to organisers (for example by name, with the host's phone number), and should other members going see the guest as first name and initial too?

**A.** Organisers see the guest by name, as `guest_name` on the entry in their `going` and `waiting` lists. Whether the host's phone number goes with it, or how other members see the guest, I haven't thought about that. Your call.

**Q28.** Once a trip has started, should drop-outs and organiser changes to who's on it also be blocked, so the history stays as it was?

**A.** A member can't drop out once the trip has started. It's refused with a plain message saying so, and they still show as going. Money and reservations are the organiser's business. Whether organisers can still change who's on it after the start, I haven't thought about that. Your call.

**Q29.** Where would you like the config settings (timezone, reminder days and hour, late window, guest limit) kept, for example a `config.json` in the data folder, or is that up to me?

**A.** In `DATA_DIR/config.json`, not in the code, because the numbers will be argued over at the next committee meeting. Every key is optional: `club_name`, `timezone`, `reminder_days`, `reminder_hour`, `late_window_hours`, `guest_limit`, `empty_place_alert_hours`, `claim_hours` and `club_contact`, all read at start.
