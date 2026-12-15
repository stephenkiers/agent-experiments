# Questions put to the client, and the client's answers

**Q1.** When someone with a place drops out and people are waiting, should the first person waiting get the place automatically, or should they be offered it and have to confirm?

**A.** Automatically: the first person waiting gets the place and is emailed. That's fair and gives the organiser no work. The exception is the last 24 hours before a trip. Then everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before may never see the email.

**Q2.** How long before a trip should the reminder email go out, for example 24 hours or 48 hours?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the last 24 hours. Put both in the config as `reminder_days` and `reminder_hour`, because the committee will argue about them.

**Q3.** Should the reminder go only to people with a place, or also to people on the waiting list?

**A.** Only people with a place. Tell them in it how to drop out.

**Q4.** If an organiser reduces a trip's places below the number already going, who loses their place: the most recent sign-ups? Should those people go to the front of the waiting list, or should the change be refused?

**A.** Nobody loses their place, and the change isn't refused either. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q5.** If an organiser increases a trip's places, should people on the waiting list be moved up straight away, in order?

**A.** Yes, they move up by the normal rules straight away, and each one is emailed.

**Q6.** Which changes should trigger an email to a member? My plan: confirming a place or waiting spot, dropping out, being moved up from the waiting list, losing a place, the trip being cancelled, and the trip's time changing. Should I add or remove anything?

**A.** The one that matters most is that anyone moved up from the waiting list gets an email, so nobody misses a place they didn't know they had. Ask me about specifics.

**Q7.** If a trip's start time changes after the reminder has gone out, should a new reminder be sent at the right time before the new start?

**A.** I haven't thought about that. Your call.

**Q8.** If someone gets a place after the reminder time has already passed, for example a late sign-up or a move up from the waiting list, should they get a reminder straight away, or no reminder?

**A.** Send them the reminder straight away, once.

**Q9.** Should sign-ups and drop-outs be refused once the trip has started? Is there an earlier cut-off, for example no changes in the last 24 hours?

**A.** Yes, once it has started, both are refused with a plain message saying the trip has started, and anyone going stays listed as going. There's no earlier cut-off.

**Q10.** When a trip is cancelled, should everyone going and everyone waiting get an email? Should the trip still appear in GET /trips, marked as cancelled?

**A.** Yes to both. Everyone going or waiting gets an email, and the trip stays in the list with `"cancelled": true`. A trip that vanishes makes people phone.

**Q11.** Should GET /trips list past and cancelled trips, or only upcoming ones? What order should they be in?

**A.** Soonest first, and past trips are left out unless someone asks for them. Cancelled trips stay in the list, marked cancelled.

**Q12.** When a member is deleted, should their places be freed, with waiting people moved up, and should their login sessions stop working immediately?

**A.** Yes. They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on by the usual rules. They don't get an email about it.

**Q13.** Should deleting a member also erase their name, phone and email from stored records for privacy, or can those be kept?

**A.** Keep them. A removed member is switched off, not erased, and past trips still show them, because the club wants its trip history.

**Q14.** How long should a login link stay valid, and should each link work only once?

**A.** Seven days, and it can be used more than once. Members open email days late and click twice, and nothing here is worth stealing.

**Q15.** How long should a login session last before the member has to log in again? Do you need a logout call?

**A.** Ninety days. On a logout call, I haven't thought about that. Your call.

**Q16.** If someone requests a login link for an email that isn't a member, should the reply still be 200 with no email sent, so nobody can find out who is a member?

**A.** Yes. The reply is exactly the same whether or not the address is a member, and no email goes to a stranger. Otherwise anyone could find out who's in the club.

**Q17.** Can organisers sign up for trips themselves, the same as members?

**A.** I haven't thought about that. Your call.

**Q18.** If a member signs up for a trip they're already going to or waiting for, should I just return their current status, or refuse with an error?

**A.** Just return their current status with a 200, including their waiting position if they have one. They click twice, and an error makes them phone.

**Q19.** If someone drops out and later signs up again, should they go to the back of the waiting list?

**A.** Yes, they go to the back.

**Q20.** Should a member see their own status for a trip in GET /trips/{id}, for example going, or waiting with their position?

**A.** Yes. Give them a `me` with `status` (going, waiting, offered or none) and their `position` when waiting. Don't show them how long the waiting list is or who's on it. Organisers see all of that.

**Q21.** Can organisers create other organisers? Should the system refuse to delete the last remaining organiser?

**A.** I haven't thought about that. Your call.

**Q22.** Should email addresses be case-insensitive, and should adding a member with an email that already exists be refused?

**A.** Yes to both. Compare addresses ignoring case and spaces, and refuse a second member with the same address. Everyone has their own.

**Q23.** Is it fine for a trip to have 0 places, and should creating a trip with a start time in the past be refused?

**A.** I haven't thought about that. Your call.

**Q24.** Can an organiser change a trip's details after it has started or after it has been cancelled?

**A.** I haven't thought about that. Your call.

**Q25.** Is it right that ordinary members should never see other people's names or phone numbers, only the places-taken count?

**A.** Not quite. A member who has a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers and full names are for organisers only.

**Q26.** Should there be a limit on how often someone can request a login link, to stop the email being flooded?

**A.** Yes, at most three links per address per hour, and that counts addresses that aren't members too. After that no email is sent, but the reply looks the same.

**Q27.** Do you need any status codes beyond 401 for not logged in, 403 for not allowed, 404 for not found, 409 for conflicts and 400 for bad input?

**A.** The codes are up to you. What matters to me is that every refusal carries a `message` that a member could read, written as a full plain sentence.

**Q28.** What time zone is 'club time' for the 09:00 reminder, for example Europe/London with summer time?

**A.** Whatever zone the club sets, once, and every time shown or sent uses it, because everyone is in one place and 9:00 must mean 9:00. Put it in the config as `timezone`, an IANA name, with `Europe/London` if it isn't set.

**Q29.** In the last 24 hours, when a place frees up and everyone waiting is emailed, do they all keep their waiting position (shown as status 'offered') until someone accepts, and if two places free up, do the first two to accept get them?

**A.** Nobody is moved until someone accepts, and the first to accept with `POST /trips/{id}/accept` gets the place. On two places freeing up at once, I haven't thought about that. Your call.

**Q30.** In the last 24 hours, if a place is free because nobody has accepted yet, can someone not on the waiting list sign up and take it directly, or must they join the back of the waiting list?

**A.** I haven't thought about that. Your call.

**Q31.** If nobody accepts an offered place before the trip starts, should anything happen, such as an email to the organiser, or does the place just stay empty?

**A.** The offer stays open until the trip starts. If the place is still empty a set number of hours before the start, the trip's contacts get an email, because an empty seat is the worst outcome. Make the hours a setting, `empty_place_alert_hours`, 6 unless changed.

**Q32.** Should a member get an email confirming their sign-up, saying whether they have a place or are waiting and at what position?

**A.** I haven't thought about that. Your call.

**Q33.** Should a member get an email confirming they have dropped out?

**A.** I haven't thought about that. Your call.

**Q34.** When a trip's start time or title changes, should everyone going and waiting be emailed, or only those going?

**A.** I haven't thought about that. Your call.

**Q35.** If an organiser reduces places so the trip is over-full, should the organisers get an email about it, or do they just see it in the trip?

**A.** I haven't thought about that. Your call.

**Q36.** Should people waiting be emailed when their position changes, for example moving from 5th to 3rd, or only when they get a place?

**A.** I haven't thought about that. Your call.

**Q37.** When a trip is cancelled, should the email include a reason the organiser types in, or is a standard message enough?

**A.** I haven't thought about that. Your call.

**Q38.** Should a cancelled trip ever be un-cancelled, or is cancelling final?

**A.** I haven't thought about that. Your call.

**Q39.** Where should the config with reminder_days and reminder_hour live: a file such as DATA_DIR/config.json, environment variables, or settings an organiser can change through a call?

**A.** In a file, `DATA_DIR/config.json`, read when the server starts, not in the code. The committee will argue about the numbers, so they need to be easy to change.
