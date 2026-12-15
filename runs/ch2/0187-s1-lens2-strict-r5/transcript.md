# Questions put to the client, and the client's answers

**Q1.** When a member drops out of a full trip and people are waiting, should the first person on the waiting list automatically get the place (and an email), or should an organiser decide?

**A.** It goes to the first person waiting, automatically, and they get an email. It's fair, and it's no work for the organiser.

**Q2.** Should a login request for an email address that isn't a member still return 200 and send nothing, so that outsiders can't discover who is a member?

**A.** Yes. The reply is exactly the same whether or not the address belongs to a member. Otherwise anyone could find out who's in the club.

**Q3.** How long should a login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open their mail days late and click things twice, and there's nothing here worth stealing.

**Q4.** How long should a session last before the member has to log in again, and should logging out be supported?

**A.** Ninety days logged in. I haven't thought about logging out. Your call.

**Q5.** Should only organisers be able to create, change or remove members, and can an organiser make another member an organiser (organiser: true on POST /members) or remove an organiser, including themselves or the last remaining one?

**A.** Yes, only organisers add members with `POST /members`. Nobody registers themselves, because the club knows its members. I haven't thought about making or removing organisers. Your call.

**Q6.** Can members see other members' details (names, phone numbers, emails, who is going or waiting), or only organisers? My default: phone and email only to organisers, and ordinary members see only their own details.

**A.** Phone numbers and full names are for organisers only, because phone numbers must not get around. A member who has a place sees the others going as first name and initial, like a `going` list of `{"name": "Mary O."}`. A member without a place sees only how many are going. Nobody but organisers sees who's waiting.

**Q7.** Should trip details visible to non-organisers be limited to the contract fields (title, start, places, places taken), with no member names at all?

**A.** Not quite. A member who has a place on the trip also sees who else is going, as first name and initial, in a `going` list like "Mary O.". A member without a place gets only the count.

**Q8.** Should members be able to see their own sign-up status and waiting position for a trip (e.g. a my_status field on each trip), and may they sign up only themselves, never someone else?

**A.** Yes. Call it `me`, with a `status` of going, waiting, offered or none, and their `position` when they're waiting. They don't see how long the list is. Members sign up only themselves. An organiser can do it for them by passing `member_id`, because some members phone.

**Q9.** If an organiser raises a trip's places and people are waiting, should those waiting be promoted automatically, in order, with an email each?

**A.** Yes. They move up by the normal rules, and each gets an email.

**Q10.** If an organiser lowers a trip's places below the number already going, should the extra people (latest sign-ups first) be moved to the top of the waiting list, or should the change be refused?

**A.** Neither. Nobody is removed. The trip stays over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q11.** When an organiser cancels a trip, should everyone going or waiting get an email and all places be released, and should members still see the cancelled trip in the trip list (marked cancelled) or should it be hidden?

**A.** Everyone going or waiting gets an email. The trip stays in the list, marked `cancelled: true`. A trip that vanishes makes people phone.

**Q12.** When a member is deleted, should their places and waiting-list spots be released (promoting waiting people), should past trip history be kept, and should their personal data be erased?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on the usual way, and past trips still show them. The club wants its trip history. They get no email about it.

**Q13.** Should members be able to sign up for a trip that has already started or been cancelled, or should that be refused?

**A.** Once a trip has started, signing up is refused. I haven't thought about cancelled trips. Your call.

**Q14.** If a member who is already going or waiting signs up again, should it be refused with an error or simply return their current status?

**A.** Just return their current state with a 200, the same as the first time, including their waiting position. They click twice, and an error makes them phone.

**Q15.** Should a waiting member who drops out simply leave the list (with everyone behind moving up), and do they get a confirmation email?

**A.** Yes, they leave and the list closes up with no gaps. I haven't thought about a confirmation email. Your call.

**Q16.** Should members get a confirmation email when they sign up or drop out themselves, or only when something changes that they didn't do (promotion, cancellation, time change)?

**A.** I haven't thought about that. Your call.

**Q17.** When should the reminder be sent before a trip (e.g. 24 hours before), and should it go only to people who are going, not those waiting?

**A.** One reminder, two days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days leaves time to fill a freed place before the last 24 hours. Those numbers are `reminder_days` and `reminder_hour` in the config.

**Q18.** If a trip's start time is changed, should going and waiting members be emailed, and should the reminder move to match the new time?

**A.** I haven't thought about that. Your call.

**Q19.** Should the trip list show past trips and cancelled trips by default, or only upcoming ones?

**A.** Upcoming trips only, soonest first. Past trips are left out unless someone asks for them. Cancelled trips stay in the list, marked cancelled.

**Q20.** Is there any cap on how many trips a single member can be going to at once, or any rule against signing up for two trips that overlap in time?

**A.** I haven't thought about that. Your call.

**Q21.** Should I rate-limit login requests and failed login attempts per email/IP to prevent email flooding and token guessing, and is a limit like 5 login emails per hour per address fine?

**A.** Three login links per address per hour, not five, and requests for addresses that aren't members count too. After that no mail goes out, but the reply looks the same. I haven't thought about limits per IP or on failed attempts. Your call.

**Q22.** Should login links and sessions be stored hashed on disk, and is it acceptable that the login token is only ever delivered by email (never returned in the API reply)?

**A.** I haven't thought about that. Your call.

**Q23.** Are any outgoing emails allowed to contain other members' personal details? My default is no, only the recipient's own trip details.

**A.** I haven't thought about that. Your call.

**Q24.** Is it fine for the data files to be readable only by the server's user (restrictive file permissions), and should the outbox be treated as sensitive since it contains login links?

**A.** That's up to you.

**Q25.** For GDPR-style requests, do you need a way for a member to request deletion or export of their own data, or is organiser deletion enough?

**A.** I haven't thought about that. Your call.

**Q26.** Should there be any audit record of organiser actions (who added or removed members, cancelled trips), and if so how long do you want it kept?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check. I haven't thought about how long to keep it. Your call.

**Q27.** You mentioned an 'offered' status for members. When does someone get 'offered' rather than 'going': does a promoted waiting member have to accept the place within some time, or is promotion immediate and final?

**A.** Normally it's immediate and final: the first person waiting is put on the trip and emailed. Inside the last 24 hours before a trip, a freed place isn't given automatically. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before might never see it, and the seat would go empty.

**Q28.** When an organiser removes a member who is going on a future trip and people are waiting, should the freed place be offered to the next person automatically with an email, as with a normal drop-out?

**A.** Yes. The removed member's future places are passed on the usual way, with an email to whoever gets the place. The removed member gets no mail.

**Q29.** If an organiser signs someone up with member_id and the trip is full, should that person go on the waiting list like anyone else, or can the organiser force them into a place over the limit?

**A.** They go on the waiting list like anyone else. The organiser is just doing the sign-up for them, by passing `member_id`.

**Q30.** Can a member who has dropped out of a trip sign up again later, and do they go to the back of the waiting list if the trip is full?

**A.** Yes, they can sign up again, and they go to the back of the waiting list. That holds even if they had been waiting before.

**Q31.** Is it OK for an organiser to be able to demote or remove other organisers, but never the last active one, so the club cannot be left with no organiser?

**A.** I haven't thought about that. Your call.

**Q32.** What time zone is 'club time' for the 09:00 reminder (for example Europe/London), and should it follow daylight saving?

**A.** It's the club's own zone, set once as `timezone` in the config, with Europe/London if nothing is set. It follows the local clock, daylight saving included, because 9:00 has to mean 9:00 to everyone.

**Q33.** Should the reminder still be sent if the trip is less than two days away when someone gets a place or when the trip is created, and what about someone promoted after the reminder time has passed?

**A.** Anyone who gets a place after the reminder time has passed is sent the reminder straight away, once.

**Q34.** Should a member be able to see the trip list entries for cancelled trips they were on, and should signing up for a cancelled trip be refused with a clear error?

**A.** Yes, cancelled trips stay in the list marked `cancelled: true`, because a trip that vanishes makes people phone. I haven't thought about signing up for a cancelled trip. Your call.

**Q35.** How should an organiser ask for past trips in the list (for example a query parameter like ?include_past=true), and may members ask too?

**A.** I haven't thought about that. Your call.

**Q36.** Should an organiser be able to see members' email addresses and a list of all members through the API (for example GET /members), or is that not needed for now?

**A.** I haven't thought about that. Your call.
