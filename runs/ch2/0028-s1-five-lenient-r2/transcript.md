# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting be given it automatically and emailed, or be offered it and have to confirm within a time limit (and if so, how long before it passes to the next person)?

**A.** Automatically. The first person waiting gets the place and an email, with nothing to confirm. It's fair and makes no work for the organiser.

**Q2.** Is there a cut-off before a trip after which members can no longer drop out (e.g. 48 hours), and what should happen when someone needs to pull out after it?

**A.** I haven't thought about that. Your call.

**Q3.** Should sign-ups and moves up from the waiting list stop at some point before the start (so nobody is given a place at the last minute without knowing), and if so, how long before, and what happens to the waiting list then?

**A.** Yes. In the last 24 hours a freed place isn't handed out automatically, because someone moved up an hour before may never see it. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it. The 24 is `late_window_hours` in the config.

**Q4.** If an organiser reduces a trip's places below the number already going, should the change be refused, should the latest sign-ups move to the top of the waiting list (and be emailed), or should everyone keep their place and the trip be over-full?

**A.** Everyone keeps their place and the trip is over-full. It takes no more sign-ups and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q5.** When an organiser increases the number of places, should waiting people be moved up automatically, in order, and emailed?

**A.** Yes. They move up by the normal rules, in order, and each gets an email.

**Q6.** Which changes to a trip should email people (date or start time, title, number of places, cancellation), and should people on the waiting list be told too?

**A.** A cancellation emails everyone signed up or waiting, and the trip stays in the list marked `cancelled: true` so nobody's left wondering. I haven't thought about the other changes. Your call.

**Q7.** If a trip's date or time changes, should people keep their places, and should a new reminder be sent even if one already went out?

**A.** I haven't thought about that. Your call.

**Q8.** How long before a trip should the reminder go out (e.g. 24 or 48 hours), should there be just one, and should people on the waiting list also get a reminder or a 'you didn't get a place' notice?

**A.** One reminder, 2 days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days gives time to fill a freed place before the 24-hour rule starts. The days and hour are `reminder_days` and `reminder_hour` in the config. I haven't thought about a 'you didn't get a place' notice.

**Q9.** If someone gets a place (by signing up or moving off the waiting list) after the reminder time has passed, should they get a reminder straight away?

**A.** Yes, send it to them straight away, once.

**Q10.** Should members be emailed to confirm their own actions (signing up, joining the waiting list, dropping out), or only about changes made by others or automatically?

**A.** I haven't thought about confirming their own actions. Your call.

**Q11.** Can organisers add or remove a particular member on a trip (e.g. someone who phones in), and may they go over the place limit when doing so?

**A.** Yes. An organiser can sign a member up or drop them out by sending `member_id` in the body, and the member is emailed, because some members phone. I haven't thought about going over the limit. Your call.

**Q12.** Can members bring guests or sign up someone else, or is it strictly one place per member? If guests are allowed, do they take up places?

**A.** A member may bring one named guest per trip, and the guest takes a place. Partners come along, but more than one guest crowds members out. Send it as `guest_name`, and a booking with a guest counts 2 in `places_taken`. Members can't sign up someone else; only organisers can do that.

**Q13.** Should a member be blocked from trips that overlap or fall on the same day, and is there any limit on how many upcoming trips one person can hold places on or wait for?

**A.** I haven't thought about that. Your call.

**Q14.** What should ordinary members be able to see about who else is going or waiting: only the numbers, names, or names and phone numbers?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers mustn't get around.

**Q15.** Should members be able to see their own status on each trip (going, or waiting and at what position)?

**A.** Yes. When they read a trip they get `me` with a status of going, waiting, offered or none, and their `position` if waiting. They aren't shown how long the list is or who's on it.

**Q16.** If someone drops out and then signs up again while the trip is full, do they go to the back of the waiting list like anyone new?

**A.** Yes, they go to the back.

**Q17.** Do sign-ups open as soon as a trip is created or at a set date and time, and should members be emailed about new trips?

**A.** I haven't thought about that. Your call.

**Q18.** Is it purely first come, first served, or do any trips involve payment or priority rules (e.g. those who missed out last time going first)? Do payments need to be recorded?

**A.** Purely first come, first served, with no priority rules. I haven't thought about recording payments. Your call.

**Q19.** Do you need to record emergency contacts or medical notes for people going on a trip?

**A.** I haven't thought about that. Your call.

**Q20.** Besides title, start time and places, what else must a trip or its emails include (e.g. meeting point, description, distance or difficulty, what to bring, cost, end time)?

**A.** I haven't thought about that. Your call.

**Q21.** Should organisers be emailed about anything (e.g. drop-outs, especially late ones, people moving up from the waiting list, a trip filling up), and if so, all organisers or only the one who set up or leads the trip?

**A.** I haven't thought about that. Your call.

**Q22.** Can any organiser manage every trip, or only the ones they set up, and should each trip have a named leader with particular rights or notifications?

**A.** Any organiser can do anything on any trip. Each trip has `contacts`, a list of organisers that starts as the one who made it and can be changed with `PATCH /trips/{id}`, and replies to trip mail go to all of them.

**Q23.** Can organisers sign up for trips like any other member, and do they take up one of the places?

**A.** I haven't thought about that. Your call.

**Q24.** When a member is removed from the club, should they be dropped from all upcoming trips (moving waiting people up) and logged out immediately, and should they or anyone else be emailed?

**A.** Yes. They're switched off so they can't log in, and their places on future trips are freed and passed on by the usual rules, with mail to whoever moves up. The removed member gets no mail.

**Q25.** Should a removed member's personal details be erased entirely or kept in records of past trips, and can they be added again later with the same email?

**A.** Keep them. They're switched off, not deleted, because the club wants its trip history. I haven't thought about adding them again later. Your call.

**Q26.** Do any members share an email address (e.g. couples), and if so, how should they log in and be handled?

**A.** Every member has their own address. Addresses are compared ignoring case and spaces, and a second member with the same address is refused.

**Q27.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q28.** How long should a member stay logged in before needing a new link?

**A.** 90 days.

**Q29.** If someone requests a login link for an address that isn't a member's, should we silently send nothing (so membership can't be probed) rather than show an error?

**A.** Yes. The reply is the same whether or not the address belongs to a member, so nobody can find out who's in the club. No mail goes to a stranger.

**Q30.** What time zone is the club in, so that times in emails read correctly (e.g. UK time)?

**A.** Every time is in the club's own zone, set once as `timezone` in the config, an IANA name with `Europe/London` if it's left out. Everyone's in one place, so "9:00" must mean 9:00.

**Q31.** How will the existing 200 members get into the system: added one at a time by organisers, or do you need a bulk import from a spreadsheet or CSV?

**A.** I haven't thought about that. Your call.

**Q32.** Can organisers make other members organisers (or remove that role) and edit members' name, email or phone later, and can members edit their own details?

**A.** I haven't thought about that. Your call.

**Q33.** Should the trip list show past and cancelled trips, or only upcoming ones?

**A.** Soonest first, with past trips left out unless asked for. Cancelled trips stay in the list marked cancelled, because a trip that vanishes makes people phone.

**Q34.** Once a trip is cancelled, can it ever be reinstated, or would an organiser just create a new one?

**A.** I haven't thought about that. Your call.

**Q35.** Should organisers be able to record who actually turned up, or keep a history of no-shows?

**A.** I haven't thought about that. Your call.

**Q36.** If only 1 place is free and the first booking on the waiting list is a member with a guest (needs 2), should we skip them for the next person who fits (they keep their position), hold the place until 2 are free, or offer them the single place without the guest?

**A.** Skip them for the next person who needs just one place, and the pair stays first in line. An empty seat is worse than a skipped turn.

**Q37.** In the last 24 hours, if a place is free while people are still on the waiting list, can a member who isn't on the list take it by signing up, or is it reserved for those waiting?

**A.** I haven't thought about that. Your call.

**Q38.** Can a member who is already going or waiting (or an organiser for them) add, rename or remove a guest later without losing their place or position? If the trip has no room for an added guest, what should happen, including to their own place, and how should the change be sent?

**A.** Adding a guest later is just a second `POST /trips/{id}/signup` with `guest_name`. If the trip has no room for the guest, it's refused with a plain message and their booking stays exactly as it was. A guest never waits on their own. I haven't thought about renaming or removing a guest. Your call.

**Q39.** If there aren't 2 free places when a member signs up with a guest, should both go on the waiting list, or should the member take the one free place and go alone?

**A.** They go on the waiting list together as one booking. A guest never waits on their own.

**Q40.** In the last 24 hours, if only 1 place is free and someone waiting has a guest, can they accept it by coming without the guest, or is it offered only to bookings that fit?

**A.** I haven't thought about that. Your call.

**Q41.** In the last 24 hours, if there are free places and nobody is waiting, can members still sign up as usual right up to the start time?

**A.** Yes. Nobody can sign up once the trip has started, but up to then it's as usual.

**Q42.** If someone tries to sign up for a full trip in the last 24 hours, should they still join the waiting list and be emailed about any place that frees up?

**A.** Yes. A full trip puts them on the waiting list with their position, and in the last 24 hours everyone waiting is emailed when a place frees.

**Q43.** Once a trip has started, should sign-ups, drop-outs, accepts and organiser changes all be refused? And if an organiser cancels or moves a trip, or changes its places, in the last 24 hours, should anything be blocked, or can members still drop out and accept right up to the start time?

**A.** Once it's started, sign-ups are refused. Dropping out is refused too, with a plain message that the trip has started, and they still show as going. An offer stays open until the start, so accepting stops then. I haven't thought about organiser changes after the start, or blocking organiser changes in the last 24 hours. Your call. Members can drop out and accept right up to the start.

**Q44.** When an organiser signs someone up for a full trip, should that person go on the waiting list as usual, or can the organiser put them on the trip over the limit?

**A.** I haven't thought about going over the limit. Your call.

**Q45.** Who should see guest names (only organisers, or also other members with a place), and how should guests appear in the list of people going: as a `guest_name` on the member's entry or a separate entry, and as a full name, "Sam T." or "Mary O.'s guest"?

**A.** Organisers see the guest as `guest_name` on the member's entry in the `going` and `waiting` lists. I haven't thought about what other members see of guests. Your call.

**Q46.** To make replies to trip mail go to all the trip contacts, should each outbox JSON file have a `reply_to` list of their email addresses (our mail files only require `to`, `subject`, `body` and `kind`), or do you expect it another way, such as addresses in the body?

**A.** Yes, each mail file gets `reply_to` as a list of the contacts' addresses. They reply to emails, and a person has to get it.

**Q47.** What should `contacts` be in `PATCH /trips/{id}` and in the trip returned by `GET`: a list of organiser member ids, email addresses, or something else?

**A.** A list of organiser member ids, set with `PATCH /trips/{id}`, starting as the organiser who made the trip.

**Q48.** How should someone ask for past trips in the list, for example `GET /trips?past=true`?

**A.** I haven't thought about that. Your call.

**Q49.** Where should the config file holding `timezone`, `late_window_hours`, `reminder_days` and `reminder_hour` live, what should it be called and what format should it be (e.g. `DATA_DIR/config.json`)?

**A.** `DATA_DIR/config.json`, plain JSON, with every key optional and read at start. The numbers will be argued about at the next committee meeting, so they mustn't live in the code.
