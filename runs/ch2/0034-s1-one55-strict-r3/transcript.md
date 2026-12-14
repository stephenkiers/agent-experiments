# Questions put to the client, and the client's answers

**Q1.** When someone with a place drops out (or places are increased), should the first person on the waiting list be moved in automatically and emailed, or should they be offered the place and have to confirm it within a time limit?

**A.** Moved in automatically and emailed, because it's fair and it's no work for the organiser. The same goes when an organiser raises the places: people waiting move up by the normal rules, with an email.

**Q2.** If they must confirm, or if a place frees up very close to the start, how long do they get and is there a cut-off after which nobody is promoted automatically?

**A.** In the last 24 hours nobody is moved up automatically, because someone moved up an hour before may never see it. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets the place. The hours are a setting, `late_window_hours`.

**Q3.** Is there a deadline after which members can't drop out themselves (e.g. 48 hours before), and if so, what should happen when they try?

**A.** There's no drop-out deadline before the trip. A late drop-out is handled by the 24-hour rule for the freed place.

**Q4.** Should sign-ups close at some point before a trip starts, or open only from a certain date?

**A.** Sign-ups stay open until the trip starts, and nobody can sign up after that. I haven't thought about an opening date. Your call.

**Q5.** When should the reminder be sent (how long before the start), and is there more than one?

**A.** There's one reminder, 2 days before at 09:00 club time. Two days gives time to fill a freed place before the 24-hour rule starts. Put them in the config as `reminder_days` and `reminder_hour`.

**Q6.** Should people on the waiting list get a reminder or any other message before the trip, or only those with a place?

**A.** Only people with a place get the reminder. It also tells them how to drop out.

**Q7.** If someone gets a place after the reminder time has already passed, should they get the reminder straight away or just the confirmation?

**A.** Send them the reminder straight away, once.

**Q8.** If an organiser reduces the places below the number already going, should the change be refused, or should the most recent sign-ups be moved to the front of the waiting list?

**A.** Neither. Nobody is removed, because the tool doesn't throw anyone off a trip by itself. The trip is over-full, takes no more sign-ups, and the organiser sorts it out.

**Q9.** Which trip changes should email people (title, start time, number of places, cancellation), and should waiting-list members get those emails too?

**A.** A cancellation emails everyone signed up or waiting, because a trip that just vanishes makes people phone. I haven't thought about the other changes. Your call.

**Q10.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only for things that happen to them because of someone else?

**A.** I haven't thought about that. Your call.

**Q11.** Do organisers need to be told anything by email, such as a late dropout, a promotion from the waiting list or a trip filling up, and if so which organisers?

**A.** I haven't thought about that. Your call.

**Q12.** Can organisers add or remove a particular member on a trip on their behalf (e.g. someone who phones), and may they go beyond the places limit when doing so?

**A.** Yes. An organiser can sign a member up or drop them out on their behalf, because some members phone. The member is emailed. The body carries `member_id`. I haven't thought about going over the limit. Your call.

**Q13.** If someone drops out and then signs up again, do they join the back of the queue like anyone new?

**A.** Yes, they go to the back.

**Q14.** Is there any limit or priority on sign-ups, such as a maximum number of upcoming trips per member, no overlapping trips, or preference for people who missed out before?

**A.** No, it's first come, first served, with no priority. That's fair and plain to see.

**Q15.** Can members bring guests or sign up other people (partner, child), or is it strictly one place per member for themselves?

**A.** A member may bring one guest per trip, because partners come along and more than one crowds members out. The guest is named and takes a place. Send it as `guest_name` on the sign-up.

**Q16.** When a member is removed from the club, should they be taken off all upcoming trips (promoting others) and logged out immediately, and should they be emailed about it?

**A.** They're switched off so they can't log in, and their places on future trips are freed and passed on to people waiting. They aren't emailed.

**Q17.** Should a removed member's name and details be erased, or kept in the records of past trips, and can they be re-added later with the same email?

**A.** Kept, because the club wants its trip history, so past trips still show them. I haven't thought about re-adding them. Your call.

**Q18.** May ordinary members see who else is going or waiting on a trip (names only, say), or should that stay visible to organisers only as the contract implies?

**A.** A member who has a place sees the others going as first name and initial, in a `going` list like `{"name": "Mary O."}`. A member without a place sees only how many are going. Members never see the waiting list.

**Q19.** Should phone numbers be hidden from everyone except organisers, and is there any time limit on how long organisers can see them after a trip?

**A.** Yes, phone numbers are for organisers only, because they mustn't get around. I haven't thought about a time limit. Your call.

**Q20.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q21.** How long should a member stay logged in before needing a new link?

**A.** 90 days.

**Q22.** If someone asks for a login link with an email that isn't a member, should we silently send nothing (so membership isn't revealed) or tell them?

**A.** Give exactly the same reply either way and send nothing to a stranger. Otherwise anyone can find out who's in the club.

**Q23.** Can anyone join by asking for a login link, or are members only ever added by an organiser?

**A.** Members are only ever added by an organiser, with `POST /members`. The club knows its members, and open sign-up invites strangers on to trips.

**Q24.** Should cancelled trips and past trips still appear in the trip list, or should the list show only upcoming ones?

**A.** Cancelled trips stay in the list marked `cancelled: true`. Past trips are left out unless asked for.

**Q25.** Can a cancelled trip be reinstated, or is cancellation final?

**A.** I haven't thought about that. Your call.

**Q26.** When a member views the trips, should they see their own status (going, waiting with position, or not signed up) on each one?

**A.** Yes. A member reading a trip sees their own state in `me`: going, waiting with their own `position`, offered, or none. They aren't shown how long the waiting list is.

**Q27.** Should people on the waiting list be emailed when their position moves up, or only when they actually get a place?

**A.** I haven't thought about that. Your call.

**Q28.** Do trips need more information than title, start time and places, such as meeting point, description, difficulty or cost, which would also go into emails?

**A.** I haven't thought about that. Your call.

**Q29.** Times are handled as UTC; which time zone should be used when writing dates and times in emails?

**A.** Every time shown or sent is in the club's own time zone, set once as `timezone` in the config, with `Europe/London` if absent. Everyone is in one place, so 9:00 must mean 9:00.

**Q30.** Should an organiser be able to add many members at once, for example by importing your existing list of about 200?

**A.** I haven't thought about that. Your call.

**Q31.** Do members need to update their own name, phone or email, or do organisers need an endpoint to edit them or to promote someone to organiser?

**A.** I haven't thought about that. Your call.

**Q32.** Can any organiser manage any trip, or only the organiser who created it?

**A.** Any organiser can do anything on any trip. Each trip has a list of `contacts` chosen from the organisers, starting with whoever made it, and replies go to them.

**Q33.** Do organisers sign up for and take places on trips the same way as other members, or does a trip leader get a place outside the limit?

**A.** I haven't thought about that. Your call.

**Q34.** Do organisers need to send a free-text message to everyone on a trip (e.g. a change of meeting point)?

**A.** I haven't thought about that. Your call.

**Q35.** Do you need attendance recorded after a trip, such as no-shows, and should that affect future sign-ups?

**A.** I haven't thought about that. Your call.

**Q36.** Do organisers need a history of who signed up, dropped out or was promoted and when, to settle disputes?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q37.** Are some trips paid for, so that organisers need to track payment or handle late dropouts differently?

**A.** Money is the trip organiser's business, not the tool's.

**Q38.** Should an organiser be able to create a trip in the past or move one to a new date, and if the date moves, should a fresh reminder be sent and people be able to drop out regardless of any deadline?

**A.** I haven't thought about that. Your call.

**Q39.** Is there a club name and sign-off or contact address you'd like to appear in the emails?

**A.** Put the club name in the config as `club_name`. Replies go to the trip's contacts, and if there are none left they go to `club_contact` in the config.

**Q40.** How long should you keep old trips and former members' data, given that names and phone numbers are personal information?

**A.** I haven't thought about that. Your call.

**Q41.** A member signs up with a guest but only one place is free: should both go on the waiting list, or should the member get the place and the guest wait or be left out?

**A.** They both go on the waiting list together. A member and their guest are one booking, and a guest never holds or waits for a place alone.

**Q42.** When places free up, what happens if the first person waiting has a guest and only one place is free: do we hold it for them, skip to the next person who fits, or offer them the place without the guest?

**A.** Skip to the next person who fits, because an empty seat is worse than a skipped turn. The pair stays first in line and moves up when two places are free.

**Q43.** In the last 24 hours, while a freed place is waiting to be accepted, can someone who wasn't already on the waiting list take it by signing up, or must they join the waiting list first?

**A.** I haven't thought about that. Your call.

**Q44.** Can a member add or remove a guest after signing up (for example, keep their own place when the partner can't come), and if so how should that be sent to the server?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. I haven't thought about removing one. Your call.

**Q45.** If the 24-hour window begins while there are already free places and people waiting (for example, because the person next in line couldn't fit with their guest), should everyone waiting be emailed an invitation to accept?

**A.** Yes. Once the trip is inside the last 24 hours the late rule takes over: everyone waiting is emailed, and the first to accept gets it.

**Q46.** In the guest rules, should members with a place see guests in the `going` list (as first name and initial), and how should organisers see which member each guest belongs to?

**A.** I haven't thought about whether members see guests in the `going` list. Your call. For organisers, the guest is on the member's own entry as `guest_name`, in both the `going` and `waiting` lists.

**Q47.** Where should the config settings (`timezone`, `club_name`, `late_window_hours` and so on) live, for example a `config.json` in `DATA_DIR` or next to `server.py`?

**A.** In `DATA_DIR/config.json`, not in code, because the numbers will be argued about at the next committee meeting.

**Q48.** What exact shape should `me` take in a trip reply, for example `{"state": "waiting", "position": 2}`, or has the screen builder not specified one?

**A.** It's `status`, not `state`: `me` is `{"status": "going" | "waiting" | "offered" | "none"}`, with `position` added when waiting.

**Q49.** How should someone ask for past trips in the list, for example `GET /trips?past=true`, or is that my call?

**A.** That's your call.

**Q50.** How should organisers set a trip's `contacts`, for example as a list of organiser member ids on `POST /trips` and `PATCH /trips/{id}`?

**A.** Yes, `contacts` is a list of organiser member ids, set with `PATCH /trips/{id}`. It starts as the organiser who made the trip.

**Q51.** May organisers still sign members up or drop them out after a trip has started, to correct the record of who actually went?

**A.** No. Once a trip has started, dropping out is refused with a plain message and nobody joins part-way, so the record stands as it was.

**Q52.** When an organiser signs up or drops out someone for them, should this use the same `signup` and `dropout` calls with `member_id` even inside the last 24 hours, letting the organiser give a freed place to a particular waiting person?

**A.** Yes, the same `signup` and `dropout` calls with `member_id`, because some members phone. I haven't thought about an organiser handing a freed place to a particular waiting person. Your call.

**Q53.** Should members' own sign-ups, drop-outs, acceptances and automatic promotions also appear in `GET /log`, so a disputed "I never dropped out" can always be checked?

**A.** I haven't thought about that. Your call.

**Q54.** If the club's first organiser (from `ORGANISER_EMAIL`) or the last remaining organiser is removed, should the server refuse, so the club can't be locked out?

**A.** I haven't thought about that. Your call.

**Q55.** Is there anything that has gone wrong with how you run sign-ups today that this service must get right and that we haven't covered?

**A.** Nothing comes to mind. Ask me about anything specific.
