# Questions put to the client, and the client's answers

**Q1.** When a place frees up (drop-out, member removed or places increased), should the first person waiting get it automatically with an email, or be offered it and have to confirm within a time limit (and if so, how long)?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair and it's no work for the organiser, and it works the same whether someone dropped out or the organiser added places.

**Q2.** Is there a cut-off before a trip (or at its start) after which members can't sign up or drop out, or waiting people are no longer moved up automatically? If so, how long before, can organisers override it, and what should a late drop-out be told to do?

**A.** Nobody can sign up once the trip has started. A drop-out after the start is refused with a plain message saying the trip has started, and they stay listed as going; money and reservations are the organiser's business. In the last 24 hours (`late_window_hours` in the config) nobody is moved up automatically: everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets the place, because someone moved up an hour before might never see it. I haven't thought about organisers overriding any of that. Your call.

**Q3.** If an organiser reduces the number of places below the number already going, should the change be refused, should the most recent sign-ups move to the front of the waiting list (with an email), or should the trip stay over-full?

**A.** The trip stays over-full. Nobody is removed. It takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q4.** Do organisers need to add or remove a member on a trip on their behalf, for example someone who phones in or doesn't use email?

**A.** Yes. Some members phone. An organiser signs them up or drops them out by putting `member_id` in the body, and the member gets an email about it.

**Q5.** Which changes should email people (title, date or start time, number of places, cancellation, promotion, demotion), and should those on the waiting list get them as well as those going?

**A.** If a trip is cancelled, everyone signed up or waiting is emailed, and the trip stays in the list marked cancelled. A trip that just vanishes makes people phone. Ask me about specifics.

**Q6.** How long before a trip should the reminder go out (for example 24 or 48 hours), should organisers be able to change this per trip, and should only people with a place get it, or should the waiting list get a message too (such as not to turn up)?

**A.** Two days before, at 09:00 club time, and only to people with a place. It tells them how to drop out, so a freed place can be filled before the last 24 hours start. It's one club-wide setting, `reminder_days` and `reminder_hour` in the config, not per trip. The waiting list gets nothing.

**Q7.** If someone gets a place after the reminder time has already passed (late sign-up or promotion), should they get a reminder straight away or none?

**A.** Send it straight away, one time.

**Q8.** If a trip's date or start time is changed after reminders have gone out, should a new reminder be sent for the new time?

**A.** I haven't thought about that. Your call.

**Q9.** Can members bring a guest or sign someone else up, taking an extra place?

**A.** One guest per trip. The guest is named, call the field `guest_name`, and takes a place, so the booking counts 2. Partners come along, but more than one crowds members out. Members can't sign anyone else up; only organisers do that.

**Q10.** Do any members share an email address (such as couples or families) or have none of their own, and if so how should each of them get their own login and place?

**A.** Every member has their own address, and a second member with the same address is refused. I haven't thought about members with no email at all. Your call.

**Q11.** Should ordinary members see who else is going, or only the number of places taken, and should the trip list show their own status (going, or waiting and at what position)?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O." A member without a place sees only how many are going, so phone numbers don't get around. Yes, they see their own state in `me`: going, waiting with their `position`, offered, or none. They don't see how long the waiting list is or who's on it.

**Q12.** What do members need to know about a trip besides title, start time and places, such as meeting point, distance, difficulty, cost or notes?

**A.** I haven't thought about that. Your call.

**Q13.** Should only people an organiser has added be able to log in, with nobody able to sign themselves up as a member?

**A.** Yes. Only people an organiser has added can log in or sign up. The club knows its members, and open sign-up invites strangers onto trips.

**Q14.** When a member is removed, should they be taken off all upcoming trips and waiting lists (moving others up) and logged out at once, and should they or the organisers be emailed about it?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on to the people waiting by the normal rules. The removed member gets no email. I haven't thought about emailing the organisers. Your call.

**Q15.** When a member is removed or a trip is over, should their details and past attendance be kept for the club's records or erased, for how long, and do you need that history at all?

**A.** Keep it. A removed member is switched off, not deleted, and past trips still show them, because the club wants its trip history. I haven't thought about how long. Your call.

**Q16.** Should members get an email about their own actions (signing up, joining the waiting list, dropping out), or only about changes made by others or by the system?

**A.** I haven't thought about that. Your call.

**Q17.** Should organisers be emailed about anything, such as a drop-out close to the trip or someone moving up from the waiting list, or is checking the list enough?

**A.** I haven't thought about that. Your call.

**Q18.** Can organisers sign up for trips like any other member, taking up one of the places?

**A.** I haven't thought about that. Your call.

**Q19.** What time zone is the club in, so that trip times in emails show correct local time?

**A.** Set it once in the config as `timezone`, an IANA name, Europe/London unless it's changed. Every time sent and shown is in that zone, because everyone's in one place and 9:00 has to mean 9:00.

**Q20.** Can a member be booked on two trips on the same day or at overlapping times, or should that be blocked?

**A.** I haven't thought about that. Your call.

**Q21.** Should there be a limit on how many trips or waiting lists one member can be on at once, or priority for people who missed out before?

**A.** No priority. It's first come, first served. I haven't thought about a limit. Your call.

**Q22.** Should sign-ups open as soon as a trip is created, or at an announced date and time so everyone gets a fair chance?

**A.** I haven't thought about that. Your call.

**Q23.** Should all members be emailed when a new trip is created?

**A.** I haven't thought about that. Your call.

**Q24.** Can there be several organisers who may all edit any trip and remove or demote one another, and should the system stop an organiser removing themselves or the last remaining organiser?

**A.** Yes, any organiser can do anything on any trip. Each trip has a list of `contacts`, starting with the organiser who made it, and replies go to them. I haven't thought about organisers removing each other or the last one. Your call.

**Q25.** Can organisers edit a member's name, email, phone or organiser status later without removing and re-adding them, and can members update their own details?

**A.** I haven't thought about that. Your call.

**Q26.** How will your existing 200 members get into the system: added one by one by an organiser, or imported in bulk from a spreadsheet?

**A.** I haven't thought about that. Your call.

**Q27.** How long should an emailed login link stay valid, and should it work only once, given that people may click it twice or open it later on another device?

**A.** Seven days, and it works more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q28.** How long should a member stay logged in before needing a new link?

**A.** Ninety days.

**Q29.** If someone requests a login link with an email that isn't a member's, should we reply as normal but send nothing (so outsiders can't discover who belongs), or email them to contact an organiser?

**A.** Reply as normal and send nothing. The reply should be exactly the same whether or not they're a member, otherwise anyone can find out who's in the club.

**Q30.** Should the trip list show only upcoming, non-cancelled trips, or also past and cancelled ones (clearly marked)?

**A.** Soonest first, with past trips left out unless asked for. A cancelled trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone.

**Q31.** Is cancelling a trip permanent (no further sign-ups, edits or reminders), or can it be reinstated if cancelled by mistake?

**A.** I haven't thought about that. Your call.

**Q32.** Once a trip has started, should organiser edits be refused, along with any sign-ups and drop-outs?

**A.** Sign-ups and drop-outs, yes. A drop-out after the start is refused with a plain message that the trip has started, and nobody joins part-way. I haven't thought about organiser edits. Your call.

**Q33.** Should organisers be able to include a short message, such as a reason, when they cancel or change a trip?

**A.** I haven't thought about that. Your call.

**Q34.** If someone drops out by mistake and signs up again, should they go to the back of the queue, or have a short grace period to get their old place back?

**A.** Back of the queue.

**Q35.** Do organisers need contact details beyond name and phone for people on a trip, such as an emergency contact or medical notes?

**A.** I haven't thought about that. Your call.

**Q36.** Should email addresses be unique and matched ignoring upper and lower case, so Ann@x.com and ann@x.com are one member?

**A.** Yes. Every member has their own address, compared ignoring case and spaces, and a second member with the same address is refused.

**Q37.** If a removed person is later added again with the same email, should they return as the same member with their history, or as a new one?

**A.** I haven't thought about that. Your call.

**Q38.** Are name and phone required for every member, and does the phone number need a particular format?

**A.** I haven't thought about that. Your call.

**Q39.** Can organisers create a trip, or move one, to a start time in the past, or should that be refused?

**A.** I haven't thought about that. Your call.

**Q40.** Must a trip have at least one place, and is there any upper limit?

**A.** I haven't thought about that. Your call.

**Q41.** If the first person waiting has a guest (needs 2 places) and only 1 place is free, including in the last 24 hours, should the place be held for them, go to the next person who fits, or be offered to them without the guest (and if they try to accept it, may they take it alone)?

**A.** Don't hold it. The next person who fits gets the place, so a single goes ahead of the pair and the pair stays first in line, because an empty seat is worse than a skipped turn. If only pairs are waiting, offer the place to them one at a time in waiting order. Each pair has `claim_hours` (24 unless changed) to take it, and they may take it without the guest. Inside the last 24 hours the late rule applies instead: whoever accepts first with `POST /trips/{id}/accept` gets it.

**Q42.** In the last 24 hours, if a place is free while people are waiting, can someone who isn't on the waiting list take it by signing up, or is it reserved for those waiting (and if so, until when)?

**A.** I haven't thought about that. Your call.

**Q43.** Can a member who is already going or waiting add, rename or remove a guest without losing their place or queue position, and if they add one when the trip is full, what should happen to the guest?

**A.** If they add a guest when the trip is full, it's refused with a plain message and their booking stays as it was. A guest never waits on their own. Adding a guest is just a second `POST /trips/{id}/signup` with `guest_name`. I haven't thought about renaming or removing a guest. Your call.

**Q44.** If an organiser signs someone up for a trip that is full or has people waiting, should that person join the waiting list like anyone else, or can the organiser put them in over the limit or ahead of the queue?

**A.** They join the waiting list like anyone else. It's first come, first served.

**Q45.** When an organiser changes a trip's date, start time, title or number of places, which changes should send email (apart from to people who get a place or offer as a result), should it go to those going, those waiting or both, and should anyone have to reconfirm or just be told how to drop out?

**A.** I haven't thought about that. Your call.

**Q46.** In the last 24 hours, should everyone waiting be emailed when that period begins with a place already free and again each time another frees up, and when someone accepts, should the others be told it's gone and keep their queue positions?

**A.** Each time a place frees up in the last 24 hours, everyone waiting is emailed. Once someone accepts, everyone else who was offered it gets an email saying it's gone. I haven't thought about the period starting with a place already free, or about queue positions afterwards. Your call.

**Q47.** Should someone who joins the waiting list during the last 24 hours get the same first-to-accept offers as those already waiting, and if a trip is moved later so it's no longer within 24 hours, should free places go to waiting people automatically again?

**A.** I haven't thought about that. Your call.

**Q48.** How should guests appear to others: should organisers and members who can see who's going see the guest's name (for example "Sam (guest of Mary O.)") or only that there is a guest?

**A.** Organisers see the guest's name as `guest_name` on that member's entry in the `going` and `waiting` lists. I haven't thought about how members see guests. Your call.

**Q49.** When someone drops out (especially in the last 24 hours) or is removed as a member, or a trip changes, should the trip's contacts be emailed, or only receive replies?

**A.** I haven't thought about that. Your call.

**Q50.** How should organisers change a trip's contacts (for example by sending a list of organiser member ids when editing the trip), has any format been promised to the screen builder, must there always be at least one active organiser, and is a `reply_to` list of their addresses on each outgoing email enough for replies to reach them?

**A.** Change them with `PATCH /trips/{id}` sending `contacts` as a list of organiser member ids. A new trip starts with the organiser who made it. Yes, a `reply_to` list of their addresses on each mail is enough. If no contacts are left, replies go to the `club_contact` address in the config.

**Q51.** Should emails about a trip show the contacts' names and phone numbers, so a member who can't use the link, or has a problem on the day, knows who to ring?

**A.** I haven't thought about that. Your call.

**Q52.** If the server is down when a reminder is due, should it send it late when it restarts, as long as the trip hasn't started?

**A.** Yes. Each reminder goes out exactly once, whatever restarts or clock jumps happen in between.

**Q53.** Do you or the screen builder already expect particular request and response formats, such as `{"guest_name": "Sam"}` for `POST /trips/{id}/signup`, `"me": {"status": "waiting", "position": 2}` in responses and `GET /trips?past=true` for past trips, or can I choose them?

**A.** `guest_name` in the sign-up body is right. So is `me` with a `status` of going, waiting, offered or none, plus `position` when waiting. I haven't thought about how past trips are asked for. Your call.

**Q54.** Is there an existing file name, location or format for the settings you want "in the config" (for example `config.json` in the repository root or in `DATA_DIR`), or can I choose my own?

**A.** It's `config.json` in `DATA_DIR`, read at start, and every key is optional. The numbers will be argued about at the next committee meeting, so they mustn't be in the code.

**Q55.** What will this run on and alongside: which Python 3 version and operating system, and does whatever sends the emails in `outbox/` delete or move the files, so that I mustn't rely on them as the record of what's been sent?

**A.** That's up to you.
