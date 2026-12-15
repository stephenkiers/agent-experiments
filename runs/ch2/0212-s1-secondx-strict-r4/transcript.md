# Questions put to the client, and the client's answers

**Q1.** When a place frees up (dropout, or organiser raises places), should the first person on the waiting list be promoted automatically and emailed, or should the organiser confirm?

**A.** Automatically. The first person waiting gets the place and is emailed, with no work for the organiser. The same applies when an organiser raises the places: people move up by the normal rules and get mail.

**Q2.** Should signups and waiting-list promotions close a set time before a trip starts, and if so, how long before?

**A.** Sign-ups stay open until the trip starts. In the last 24 hours, though, a freed place isn't given out automatically. Everyone waiting is emailed and the first to accept gets it, through `POST /trips/{id}/accept`, because someone moved up an hour before may never see it. The 24 is `late_window_hours` in the config.

**Q3.** Should members be able to drop out at any time, including after departure, or should there be a deadline after which they must contact an organiser? If a deadline, how long before departure?

**A.** They can drop out any time up to the start. Once the trip has started it's too late: refuse it with a plain message saying the trip has started, and keep them listed as going.

**Q4.** Should members be able to sign up for a trip that has already started or been cancelled? I plan to refuse both with a 4xx.

**A.** Yes, refuse sign-ups once a trip has started. For cancelled trips, I haven't thought about that. Your call.

**Q5.** If a member signs up for a trip they are already going on or waiting on, should it return their current status unchanged (idempotent) rather than an error?

**A.** Yes. Return 200 with exactly the same state as before, including waiting and position, and don't take a second place. They click twice, and an error makes them phone.

**Q6.** When an organiser lowers a trip's places below the number already going, should existing members keep their places (only blocking new signups), or should the last people to sign up be moved to the waiting list?

**A.** Everyone keeps their place. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q7.** Should members receive confirmation emails when they get a place, join the waiting list, or drop out?

**A.** I haven't thought about that. Your call.

**Q8.** How many hours before a trip starts should the reminder be sent, and should it go only to members who are going (not those waiting)?

**A.** One reminder, 2 days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days gives time to fill a freed place before the last-24-hours rule starts. Put the numbers in the config as `reminder_days` and `reminder_hour`.

**Q9.** If someone signs up or is promoted after the reminder time but before the trip starts, should they receive an immediate reminder as well as their booking or promotion email?

**A.** Yes, send them the reminder straight away, one time.

**Q10.** If the service was offline when a reminder was due, should it send the missed reminder on restart, provided the trip has not started, and how late should it still do so?

**A.** Each reminder goes out exactly once, restart or not. How late it can still go, I haven't thought about. Your call.

**Q11.** If an organiser changes a trip's start time after reminders were sent or scheduled, should a new reminder be sent for the new time, and should going and waiting members be emailed about the change?

**A.** I haven't thought about that. Your call.

**Q12.** When an organiser cancels a trip, should everyone going or waiting be emailed, and should the cancelled trip still appear in GET /trips (marked cancelled) or be hidden?

**A.** Email everyone going or waiting, and keep the trip in the list marked `"cancelled": true`. A trip that vanishes makes people phone.

**Q13.** Should changes to a trip's title or capacity trigger emails to everyone going or waiting, even when their booking status stays the same? If not everyone, who should be emailed beyond people whose booking status changes?

**A.** I haven't thought about that. Your call.

**Q14.** Should waiting members be emailed whenever their waiting-list position changes, or only when they receive a place?

**A.** I haven't thought about that. Your call.

**Q15.** Should organisers receive emails about signups, dropouts and waiting-list promotions, and should these go to all organisers or just the person who created the trip?

**A.** I haven't thought about that. Your call.

**Q16.** How long should a login link stay valid, and should it be usable only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q17.** If a member requests another login link, should earlier unused links remain valid until they expire?

**A.** I haven't thought about that. Your call.

**Q18.** How long should a session last before the member has to log in again?

**A.** 90 days.

**Q19.** Should POST /login/request for an email that is not a member return 200 with no email sent (so membership cannot be probed), or an error?

**A.** Give exactly the same reply, status and body, whether or not it's a member, and send no mail to a stranger. Otherwise anyone can find out who's in the club.

**Q20.** Should adding a member send them a welcome email explaining how to log in (with a login link), or should email be sent only when they request a link?

**A.** I haven't thought about that. Your call.

**Q21.** When a member is deleted, should they be removed from all trips they are signed up for or waiting on (with their places passing to the waiting list), and should they be emailed?

**A.** Don't delete them, switch them off. They can't log in, their places on future trips are freed and passed on to whoever's waiting by the normal rules, and they get no mail.

**Q22.** When a member is deleted, are there any requirements to erase or retain their personal details in past attendance records and saved emails?

**A.** Keep them. Past trips still show them, because the club wants its trip history.

**Q23.** Should non-organisers see only title, starts_at, places and places_taken on trips, with going/waiting lists and phone numbers hidden from them? I plan to do this.

**A.** Not quite. A member who has a place also sees who else is going, as first name and initial, like `{"name": "Mary O."}` in a `going` list. A member without a place sees only how many are going. Phone numbers and full names are for organisers only.

**Q24.** Should organisers be able to sign members up to trips or remove them on their members' behalf, or is that out of scope for now?

**A.** Yes, they need that, because some members phone. The organiser passes `member_id` (and `guest_name` if wanted), and the member gets an email. A member trying the same thing is refused.

**Q25.** Can organisers delete other organisers or themselves, and should I prevent removing the last remaining organiser?

**A.** I haven't thought about that. Your call.

**Q26.** Should POST /members allow creating other organisers (organiser: true), and is email required to be unique (case-insensitive)? I plan to reject duplicates with 409.

**A.** Creating other organisers: I haven't thought about that, so it's your call. On email, yes, every member has their own address. Compare addresses ignoring case and spaces and refuse a second member with the same one.

**Q27.** Should organisers be allowed to edit or cancel a trip after it has started?

**A.** I haven't thought about that. Your call.

**Q28.** Should past trips remain visible to members, be visible only to organisers, or disappear from the trip list?

**A.** Leave past trips out of the list unless someone asks for them. Show the rest soonest first.

**Q29.** Is there a limit on how many places a trip can have or on how far in the past starts_at can be when created? I plan to require places to be a positive integer and starts_at to be in the future.

**A.** I haven't thought about that. Your call.

**Q30.** Should members be allowed to hold places on multiple trips with the same start time?

**A.** I haven't thought about that. Your call.

**Q31.** Is a phone number required for membership, or may organisers leave it blank?

**A.** I haven't thought about that. Your call.

**Q32.** Does guest_name book an additional place alongside the member, or name someone attending instead of the member?

**A.** It's an extra place alongside the member, not instead of them. The guest is named with `guest_name`, takes a seat, and a booking with a guest counts 2 in `places_taken`. Partners come along.

**Q33.** If a member and guest need two places but only one is available, should they wait together until both can go (even if that leaves a place empty), or can one get the place while the other waits?

**A.** A member with a guest moves up only when two places are free, so they're never split. But the place doesn't sit empty: someone behind them who needs only one place goes ahead, and the pair stays first in line. An empty seat is worse than a skipped turn.

**Q34.** If a guest is added to an existing booking and no place is free, should the member keep their confirmed place while the guest waits?

**A.** No. Refuse it with a plain message and leave their booking as it was, because a guest never waits alone. Adding a guest later is just a second `POST /trips/{id}/signup` with `guest_name`.

**Q35.** During the last 24 hours, are freed places reserved for waiting members to claim via the accept endpoint, or may a new signup take one immediately?

**A.** I haven't thought about that. Your call.

**Q36.** Who may book a guest: members themselves, or only organisers acting on their behalf?

**A.** Members can book their own guest. An organiser can also do it for them, passing `member_id` and `guest_name`, because some members phone.

**Q37.** How many guests may each member bring on the same trip?

**A.** One guest per trip. More than one crowds members out. It's `guest_limit` in the config, in case the committee changes its mind.

**Q38.** When dropping out a booking that includes a guest, how should the caller specify whether to remove the member, the guest, or both, and should it be possible to cancel just one person's place (versus releasing both places together)?

**A.** When the member drops out, the guest goes with them, because a guest never holds a place alone. Whether you can drop just the guest and keep the member, I haven't thought about. Your call.

**Q39.** Who may use POST /trips/{id}/accept: only people emailed about that vacancy, or anyone currently on the waiting list (including someone who joined after the email, or who joins while a place is still unclaimed and should then be invited)?

**A.** The offer goes to everyone waiting, and the first to accept gets it. Whether someone who joins the waiting list after the email can take it, I haven't thought about. Your call.

**Q40.** Does an emailed offer of a late vacancy expire before the trip starts, and if so, after how long?

**A.** No, it stays open until the trip starts. Better a late taker than an empty seat.

**Q41.** Which time zone defines 'club time' for the 09:00 reminders (e.g. Europe/London), and how should daylight-saving changes be handled?

**A.** The club's own zone, set once in the config as `timezone` with an IANA name, and `Europe/London` if it's not set. 09:00 means 09:00 on the club's clock, summer or winter, because everyone is in one place. Write times in mail as 24-hour `HH:MM`.

**Q42.** How should configuration values (late_window_hours, reminder_days, reminder_hour, time zone) be supplied: is there an existing config format and location we must support, or may we choose (e.g. DATA_DIR/config.json read at server start, or environment variables)?

**A.** Use `DATA_DIR/config.json`, read when the server starts, with every key optional. That's where `timezone`, `reminder_days`, `reminder_hour`, `late_window_hours` and the rest go. The numbers will be argued about at the next committee meeting, so they mustn't be in the code.
