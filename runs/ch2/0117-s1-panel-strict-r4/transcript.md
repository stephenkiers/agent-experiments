# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically and be emailed, or be offered it and have to accept within a time limit (if so, how long)? Might you want to switch between these later?

**A.** Automatically. The first person waiting gets the place and is emailed, which is fair and is no work for the organiser. I haven't thought about switching that later.

**Q2.** Can members drop out right up until the trip starts, or is there a deadline after which they must do something else, such as contact an organiser? If there is one, how long before, and is it the same for every trip or set per trip?

**A.** They can drop out right up to the start. There's no deadline, and it's the same for every trip.

**Q3.** Should moving up from the waiting list, or offering a freed place, stop at some point before the trip (leaving organisers to handle it by hand), so nobody is given a place too late to make it?

**A.** It doesn't stop. In the last 24 hours a freed place isn't handed out automatically. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before might never see the email, and then the seat goes empty. Make the hours a setting, `late_window_hours`.

**Q4.** Do organisers need to add or remove a particular member on a trip themselves (for example after a phone call), and if so may they override the normal rules, such as going over the limit or reordering the waiting list?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, by passing `member_id`, and the member is emailed. Some members phone. I haven't thought about overriding the rules. Your call.

**Q5.** Should members be only the people an organiser has added, so that a login request from any other email gets the same reply but no email is sent and no account is created?

**A.** Yes. Only people an organiser has added can log in, through `POST /members`. A request from any other address gets exactly the same reply, sends nothing and creates nothing. Otherwise anyone could find out who is in the club.

**Q6.** Do any members share an email address or have none of their own (for example couples or families), and if so how should they log in and book separately?

**A.** Every member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same one. I haven't thought about members with no email at all. Your call.

**Q7.** Can members bring guests or non-members, or sign up a partner, or is it strictly one place per member? If guests are allowed, how should they count against the places?

**A.** One guest per trip, named in `guest_name`, and the guest takes a place, so that booking counts 2 in `places_taken`. Partners come along, but more than one guest crowds members out.

**Q8.** Do organisers who go on a trip, including its leader, take up one of the limited places?

**A.** I haven't thought about that. Your call.

**Q9.** Is there any limit on how many upcoming trips a member can be booked or waiting on, any block on clashing trips (same day or time), or any restriction on people who repeatedly drop out late?

**A.** I haven't thought about that. Your call.

**Q10.** If an organiser reduces the places below the number already going, should the change be refused, should the last people to get places move to the front of the waiting list (and be told), or should everyone stay and the trip be over-full?

**A.** Everyone stays and the trip is over-full. It takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q11.** Which changes to a trip should email people (date or start time, title, number of places, cancellation), and should those on the waiting list be told too?

**A.** A cancellation emails everyone signed up or waiting, and the trip stays in the list with `cancelled: true`. A trip that vanishes makes people phone. I haven't thought about the other changes.

**Q12.** If a trip's date changes, should everyone keep their place and waiting position, or must they confirm again?

**A.** I haven't thought about that. Your call.

**Q13.** When do sign-ups open and close? Should they open as soon as a trip is created or at a set time (so everyone gets a fair chance), and stay open until the start or close earlier?

**A.** Sign-ups close when the trip starts. I haven't thought about when they open. Your call.

**Q14.** If someone drops out and then signs up again, do they go to the back of the queue like anyone else?

**A.** Yes, they go to the back like anyone else.

**Q15.** Once a trip has started, should sign-ups, drop-outs, edits and cancellation all be refused?

**A.** Sign-ups and drop-outs are both refused, each with a plain message saying the trip has started. A late drop-out still shows as going. Money and reservations are the organiser's business. I haven't thought about edits or cancellation after the start.

**Q16.** How long before a trip should the reminder go out, should there be more than one (or other timed messages, such as a note to organisers), and can the timing differ per trip or be changed by organisers?

**A.** One reminder, two days before at 09:00 club time. It goes only to people with a place and says how to drop out. Two days gives time to fill a freed place before the last-24-hours rule starts. It's set once for the club in `config.json` as `reminder_days` and `reminder_hour`, not per trip.

**Q17.** If someone signs up or moves up after the reminder time has passed, should they get the reminder straight away, or just the email saying they have a place?

**A.** Send them the reminder straight away, once.

**Q18.** Should people on the waiting list get any reminder, or a final notice that they didn't get a place, or should reminders go only to those with a place?

**A.** Reminders go only to people with a place. I haven't thought about a final notice for those who didn't get one.

**Q19.** Should a reminder be sent again if the start time changes after it has gone out? And if the server was down when one was due, should it be sent on restart as long as the trip hasn't started?

**A.** Each reminder is sent exactly once, restart or not. I haven't thought about resending when the start time changes.

**Q20.** What should ordinary members see about who else is going: only the numbers (plus their own status, including waiting position), names, or names and phone numbers?

**A.** Names, never phone numbers. A member with a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Their own status goes in `me`, with their `position` if they're waiting. Phone numbers must not get around.

**Q21.** When a member is removed from the club, should they be logged out and their login links disabled immediately, be taken off all upcoming trips (with waiting people moving up), and be emailed about it?

**A.** They're switched off, not deleted. They can't log in any more, their places on upcoming trips are freed and passed on to people waiting in the usual way, and the removed member isn't emailed.

**Q22.** When a member is removed or asks to leave, should their name, email and phone be erased entirely, or kept in past trip records, and for how long?

**A.** Kept. They're switched off rather than deleted, and past trips still show them, because the club wants its trip history. I haven't thought about how long to keep them.

**Q23.** Should any organiser be able to promote or demote others (including the first organiser), and should every organiser see and manage all trips and contact details, or only the trips they set up or lead?

**A.** Any organiser can do anything on any trip. Each trip just has a list of `contacts` from among the organisers for replies to go to. I haven't thought about promoting or demoting organisers.

**Q24.** Should organisers be emailed when someone drops out or moves up, and if so always or only close to the trip, and which organisers?

**A.** I haven't thought about that. Your call.

**Q25.** Besides title, start time and places, do trips need other details (leader, meeting point, end time, distance, difficulty, kit, cost, description), and should these appear in emails?

**A.** I haven't thought about that. Your call.

**Q26.** How long should an emailed login link stay valid, should it work only once (mail scanners and double clicks can use it up), and should a new request cancel earlier links? Is 15 minutes and single use enough?

**A.** Seven days, and it works more than once. Members open mail days late and click twice, and nothing here is worth stealing. I haven't thought about a new request cancelling old links.

**Q27.** How long should a member stay logged in before needing a new link (for example 30 days), and do you need a way to log out or revoke all their sessions, such as after a lost phone?

**A.** Ninety days. I haven't thought about logging out or revoking sessions.

**Q28.** May we limit how often login emails can be requested for one address (for example 3 per 15 minutes), so nobody can flood a member's inbox?

**A.** Yes, at most 3 per address per hour. The reply looks the same either way.

**Q29.** Should members be able to view and update their own name, phone number or email, or can only organisers do this?

**A.** I haven't thought about that. Your call.

**Q30.** How should the 200 existing members get into the system: added one at a time by an organiser, or imported from a list?

**A.** An organiser adds them. Nobody registers themselves. I haven't thought about importing them from a list.

**Q31.** Which real email service will you use once live, and does it have hourly or daily sending limits that a change or cancellation emailed to many people could exceed?

**A.** We haven't picked one. It just has to be swappable by a setting, `MAIL_SENDER`, naming a module with `send(message)`. By default it writes to the outbox.

**Q32.** Should all members be emailed when a new trip is added?

**A.** I haven't thought about that. Your call.

**Q33.** What time zone should dates and times in emails be shown in (for example UK time, including summer time)?

**A.** The club's own time zone, set once as `timezone` in the config, `Europe/London` if it's not set. Everyone's in one place, and 9:00 must mean 9:00.

**Q34.** Should past and cancelled trips still appear in members' trip list, and should organisers still be able to see who attended?

**A.** Past trips are left out of the list unless asked for, and cancelled ones stay in, marked `cancelled: true`. I haven't thought about attendance.

**Q35.** Do you need a history of who did what and when (sign-ups, drop-outs, organiser changes, removals), for example to settle disputes, and if so who may see it?

**A.** Yes. Anything an organiser does for someone else or to a trip is recorded with who and when. Organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q36.** Do organisers need anything about each person on a trip beyond name and phone, such as an emergency contact or medical notes?

**A.** I haven't thought about that. Your call.

**Q37.** Which club rules do you expect to change, and are there likely to be different kinds of member (new, full, lapsed, trip leader) with different rights or priority?

**A.** The numbers: reminder timing, the late window, the guest limit. Those will be argued about at the next committee meeting, so they live in `DATA_DIR/config.json`, not in code. I haven't thought about different kinds of member.

**Q38.** Do you expect to charge for trips or take deposits later?

**A.** I haven't thought about that. Your call.

**Q39.** Are you likely to want to reach members by something other than email, such as text messages?

**A.** I haven't thought about that. Your call.

**Q40.** Will you want to change the wording of emails yourselves, without a developer?

**A.** Yes. Put the wording of each kind of email in its own file under `templates/`, so the secretary can reword it without touching code.

**Q41.** If the first person on the waiting list has booked with a guest (2 places) and only 1 place frees up, should the next person who fits go ahead of them (they keep their spot), should the place be held until 2 are free, or should the member be offered the place without the guest?

**A.** The next person who fits goes ahead, and the pair keep their place at the front of the list. An empty seat is worse than a skipped turn.

**Q42.** In the last 24 hours, if a place is free while people are still waiting, can someone not on the waiting list take it by signing up, or is it kept for those already waiting, even if nobody has accepted it yet?

**A.** I haven't thought about that. Your call.

**Q43.** If a member signs up with a guest and only 1 place is left, should both go on the waiting list, should the member get the place while the guest waits, or should they be refused and told why?

**A.** They go on the waiting list together as one booking. The guest never holds a place on their own.

**Q44.** Can a member who is already booked or waiting add, remove or rename their guest without losing their place or queue position, including when the trip is full?

**A.** Adding a guest when the trip is full is refused with a plain message, and their booking stays as it was. They add a guest with a second `POST /trips/{id}/signup` carrying `guest_name`. I haven't thought about removing or renaming a guest.

**Q45.** When a trip's date, start time or title changes, should everyone signed up or waiting keep their spot and be emailed, and if the reminder has already gone out, should a new one be sent for the new date?

**A.** I haven't thought about that. Your call.

**Q46.** Should members be able to see a trip's contacts (in trip details or emails) so they know whom to tell when something goes wrong, and if so which details (name, email, phone), with replies to trip emails going to those contacts?

**A.** Replies to trip emails go to the trip's `contacts`, listed in each mail's `reply_to`. I haven't thought about showing their details to members.

**Q47.** Members with a place see others going as "Mary O."; should they also see guests' names (shortened the same way), just that a member is bringing a guest ("Mary O. + guest"), or nothing about guests?

**A.** I haven't thought about that. Your call.

**Q48.** Besides date, time and title, do members need other trip details such as a meeting point and a free-text description, shown on the trip and in emails?

**A.** I haven't thought about that. Your call.

**Q49.** Can organisers correct a member's name, email or phone and switch a removed member back on (including by adding them again with the same email), and should their history and old trip places be restored?

**A.** I haven't thought about that. Your call.

**Q50.** When a member drops out or moves up in the last 24 hours, should the trip's contacts be emailed so they aren't surprised on the day?

**A.** I haven't thought about that. Your call.

**Q51.** Is the committee's argument about reminder timing likely to lead to more than one reminder per trip (say a week before and again the day before)?

**A.** It's one reminder. The days and hour are in `config.json` as `reminder_days` and `reminder_hour`, so the committee can move them.

**Q52.** Is the committee likely to want the late window or guest limit to differ from trip to trip (for example no guests on a small-minibus trip), or will one club-wide setting do?

**A.** One club-wide setting will do. They go in `DATA_DIR/config.json` as `late_window_hours` and `guest_limit`, because the numbers will be argued about. I haven't thought about different values for each trip.

**Q53.** If a trip is cancelled or its date entered wrongly by mistake, should an organiser be able to undo the cancellation (keeping everyone's places), or is making a new trip good enough?

**A.** I haven't thought about that. Your call.

**Q54.** If a former member formally asks for their personal details to be erased (a right under UK data protection law), do you want organisers to have a way to blank their name, email and phone while keeping the trip records?

**A.** I haven't thought about that. Your call.

**Q55.** May one organiser switch off another, including the first one set by `ORGANISER_EMAIL`, provided the system always keeps at least one active organiser, and is restoring lost access through `ORGANISER_EMAIL` on the server enough?

**A.** I haven't thought about that. Your call.
