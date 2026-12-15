# Questions put to the client, and the client's answers

**Q1.** When someone with a place drops out, should the first person on the waiting list get the place automatically, or be offered it and have to accept within some time limit?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair and it's no work for the organiser.

**Q2.** How long before a trip should the reminder email go out, and should it go only to people with a place or also to those still waiting?

**A.** Two days before, at 09:00 club time, and only to people with a place. Keep the days and hour as `reminder_days` and `reminder_hour` in the config. It goes two days out so there's time to fill a freed place.

**Q3.** Is there a cut-off before the trip after which members can no longer sign up or drop out, and if so, how long before the start?

**A.** No cut-off before the start. Nobody can sign up once the trip has started.

**Q4.** If a place frees up very close to the start, for example a few hours before, should the next person still be moved up automatically?

**A.** No. In the last 24 hours nobody is moved up automatically. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before may never see the email, and the seat goes empty.

**Q5.** If an organiser lowers the number of places below the number already going, who loses their place: the most recent sign-ups? And should those people go to the front of the waiting list or be removed?

**A.** Nobody loses their place. The trip is just over-full and takes no more sign-ups until it's back under the number, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q6.** If an organiser raises the number of places, should people on the waiting list be moved up straight away, in order?

**A.** Yes. They move up by the normal rules and get an email.

**Q7.** When a trip is cancelled, who should be emailed (people going, people waiting, or both)? And should the cancelled trip still appear in the trip list, marked as cancelled?

**A.** Both, everyone going and everyone waiting. Yes, it stays in the list marked cancelled, `"cancelled": true`. A trip that vanishes makes people phone.

**Q8.** When an organiser changes a trip's date or time, should everyone going and waiting be emailed? If a reminder was already sent, should a new one go out for the new time?

**A.** I haven't thought about that. Your call.

**Q9.** If someone gets a place after the reminder time has already passed, should they get a reminder immediately?

**A.** Yes, send it to them straight away, once.

**Q10.** Which events should email a member: signing up, joining the waiting list, being moved up to a place, dropping out, trip changed, trip cancelled? Should any be left out?

**A.** The one that matters is being moved up to a place. That always gets an email, because nobody should be going without knowing it. Ask me about specifics.

**Q11.** Should people on the waiting list be emailed when their position changes, or only when they get a place?

**A.** I haven't thought about that. Your call.

**Q12.** When a member is deleted, should their places be freed and passed to the waiting list, and should their personal details (name, phone, email) be fully erased?

**A.** They aren't deleted, they're switched off. Their places on future trips are freed and passed on to whoever's waiting, and past trips still show them. The club wants its trip history.

**Q13.** Can ordinary members see who else is going on a trip (names and phone numbers), or only how many places are taken?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.". Full names and phone numbers are for organisers only. A member without a place sees just how many are going. Phone numbers must not get around.

**Q14.** When a member looks at a trip, should it show their own status (going, waiting and their position, or not signed up)?

**A.** Yes. Put it under `me` with a status of going, waiting, offered or none, and their `position` when they're waiting. They don't see how long the waiting list is or who's on it.

**Q15.** Can organisers sign up for trips themselves like any other member?

**A.** I haven't thought about that. Your call.

**Q16.** Should organisers be emailed when someone drops out, for example a late drop-out close to the trip?

**A.** I haven't thought about that. Your call.

**Q17.** Should the trip list include past trips and cancelled trips, or only upcoming ones? Any preferred order?

**A.** Soonest first, and leave past trips out unless someone asks for them. Cancelled trips stay in, marked cancelled.

**Q18.** How long should a login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. They open mail days late and click twice, and nothing here is worth stealing.

**Q19.** How long should a login session last before the member must log in again?

**A.** Ninety days.

**Q20.** If someone requests a login link for an email address that isn't a member, should we silently do nothing (so the reply doesn't reveal who's a member)?

**A.** Yes. The reply is exactly the same whether or not the address belongs to a member, and nothing is sent to a stranger. Otherwise anyone could find out who's in the club.

**Q21.** Can an organiser make another member an organiser when adding them, and can organiser status be changed later?

**A.** I haven't thought about that. Your call.

**Q22.** Should an organiser be prevented from deleting themselves or the last remaining organiser?

**A.** I haven't thought about that. Your call.

**Q23.** Should drop-outs or deleted members immediately lose their login sessions, i.e. a deleted member is logged out at once?

**A.** A member removed from the club is switched off, not deleted, and can't log in any more, so yes, they're out at once. As for drop-outs, I haven't thought about that. Your call.

**Q24.** If someone drops out and later signs up again, do they go to the back of the queue?

**A.** Yes, they go to the back.

**Q25.** Should signing up twice for the same trip just return the current status rather than an error?

**A.** Yes. It succeeds and returns where they stand, the same as the first time. They click twice, and an error makes them phone.

**Q26.** Is there a limit on how big a waiting list can be, or on how many trips one member can be signed up for at once?

**A.** I haven't thought about that. Your call.

**Q27.** Should a member be blocked from signing up for two trips that start at the same time?

**A.** I haven't thought about that. Your call.

**Q28.** Should members be able to bring guests or book more than one place, or is it strictly one place per member?

**A.** A member may bring one guest per trip, named, and the guest takes a place. Send it as `guest_name`, and a booking with a guest counts two in `places_taken`. Partners come along, but more than one would crowd members out.

**Q29.** Are email addresses unique per member and case-insensitive (Bob@x.com is the same as bob@x.com)?

**A.** Yes. Every member has their own address, compared ignoring case and spaces. A second member with the same address is refused.

**Q30.** Is a phone number required for every member, and should we check its format?

**A.** I haven't thought about that. Your call.

**Q31.** Should organisers be allowed to create trips with a start time in the past, or with zero places?

**A.** I haven't thought about that. Your call.

**Q32.** Should organisers be able to edit a trip after it has started or after it has been cancelled?

**A.** I haven't thought about that. Your call.

**Q33.** In email texts, which time zone should trip times be shown in (e.g. UK time) rather than UTC?

**A.** The club's own time zone, set once as `timezone` in the config, Europe/London if it isn't set. Times are written as 24-hour HH:MM. Everyone's in one place, so 9:00 must mean 9:00.

**Q34.** Do you want trip details beyond title, time and places, such as meeting point, description or organiser contact, stored and included in emails?

**A.** I haven't thought about meeting point or description, so that's your call. A trip does have `contacts`, a list of organisers that starts as whoever made it and can be changed with `PATCH /trips/{id}`, and replies to its mail go to them.

**Q35.** Should an organiser be able to add or remove a member from a trip directly, bypassing the waiting list?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by passing `member_id`, and the member is emailed. Some members phone. Whether that jumps the waiting list I haven't thought about. Your call.

**Q36.** Should organisers be able to see the full member list and edit members' names and phone numbers?

**A.** I haven't thought about that. Your call.

**Q37.** Should members be able to update their own name and phone number?

**A.** I haven't thought about that. Your call.

**Q38.** Should we keep a history of who signed up, dropped out and when, for organisers to look at later?

**A.** I haven't thought about that. Your call.

**Q39.** Is there any rate limit you want on login link requests, to stop one address being flooded with emails?

**A.** Yes, at most three links per address per hour. Requests for addresses that aren't members count too, and the reply looks the same either way. It stops someone filling a member's inbox.

**Q40.** Should the emails come from a particular sender name or include a club signature or contact line?

**A.** Plain text, and replies go to the trip's organisers by name, never a no-reply address. Put them in `reply_to`. They reply to emails, and a person has to get it.

**Q41.** Where does the config (`reminder_days`, `reminder_hour`, `timezone`) live: a JSON file such as `DATA_DIR/config.json`, environment variables, or something else? What happens if it's missing?

**A.** In a file, `DATA_DIR/config.json`, read at start, not in code. Every key is optional, so if the file or a key is missing you use the defaults: `timezone` Europe/London, `reminder_days` 2, `reminder_hour` 9. The numbers will be argued about at the next committee meeting.

**Q42.** In the last 24 hours, when a place frees up, does everyone waiting change to status `offered`? Or are they still `waiting` with a position and simply emailed?

**A.** I haven't thought about that. Your call.

**Q43.** If two people call `POST /trips/{id}/accept` and only one place is free, should the loser get a 4xx error (which status?) and stay on the waiting list in their old position?

**A.** The loser is told plainly, in a `message`, that the place has gone. Which status code to use, and where they sit on the waiting list afterwards, I haven't thought about. Your call.

**Q44.** What should a successful `POST /trips/{id}/accept` return, for example `{"status": "going"}`? Can anyone on the waiting list accept, or only people who were emailed an offer?

**A.** Yes, a 200 with `{"status": "going"}`. Only people who were sent the offer can take it. Anyone else is told plainly that the place has gone.

**Q45.** If the first person waiting has a guest and needs 2 places but only 1 is free, should they be skipped for the next person needing 1, or should everyone wait until 2 are free?

**A.** Skip them for now. The person behind who needs one place gets it, and the pair stays first in line until two places are free. An empty seat is worse than a skipped turn.

**Q46.** If a member asks for a place with a guest and only one place is left, should they be refused, put on the waiting list for both, or given one place with the guest waiting?

**A.** Not one place with the guest waiting. A guest never holds or waits for a place on their own. Whether to refuse them or put both on the waiting list, I haven't thought about. Your call.

**Q47.** Can a member add or remove their guest after signing up? If so, through which call, and does adding a guest when the trip is full put the guest on the waiting list?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full it's refused with a plain message and the booking stays as it was, because a guest never waits on their own. Removing a guest I haven't thought about. Your call.

**Q48.** In the trip `going` and `waiting` lists, how should a guest appear: as a `guest_name` field on the member's entry, or as a separate entry?

**A.** As a `guest_name` field on the member's entry in the organiser's `going` and `waiting` lists. The guest goes with the member.

**Q49.** What exactly goes in `contacts` in `PATCH /trips/{id}` and in trip replies: a list of organiser member IDs, or a list of objects with id, name and email?

**A.** A list of organiser member ids. It starts as the organiser who made the trip and is changed with `PATCH /trips/{id}`.

**Q50.** What format should `reply_to` have in the email JSON: a list of strings like "Mary Owen <mary@x.com>", one comma-separated string, or a list of objects?

**A.** A list of addresses, one string each. Replies go to the trip's contacts, so a person gets them.

**Q51.** Does the reminder go out on the calendar day two days before the trip's date in club time, at `reminder_hour` (for a Saturday trip, Thursday 09:00)? Or is it something else, such as exactly 48 hours before?

**A.** The calendar day two days before, at `reminder_hour` club time. So for a Saturday trip it goes out Thursday at 09:00.

**Q52.** In the 24-hour window, does raising a trip's places also email everyone waiting and leave the first to accept to take it, rather than moving people up automatically?

**A.** Yes. Inside the last 24 hours the late rule applies here too: everyone waiting is emailed and the first to accept gets it. Someone moved up that late may never see the email.

**Q53.** When a switched-off member's places on future trips are freed, should that member get an email? Should past trips show them with their full name and phone to organisers?

**A.** No email to the removed member. Past trips still show them the same as anyone else, and organisers see full names and phone numbers as usual. The club wants its trip history.

**Q54.** Should `GET /trips` include `me` and `cancelled` on each trip, or should only `GET /trips/{id}` include `me`?

**A.** A cancelled trip carries `"cancelled": true` wherever it appears, list included. Whether `me` is on each trip in the list, I haven't thought about. Your call.

**Q55.** When a trip is over-full after its places were lowered and someone drops out, should nobody move up until `places_taken` is below `places` again?

**A.** Yes. Nobody moves up until the trip is back below its number of places. The tool doesn't throw anyone off, and the organiser sorts it out.
