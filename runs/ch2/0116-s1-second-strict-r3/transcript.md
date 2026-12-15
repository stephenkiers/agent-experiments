# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting be given it automatically, or be offered it and have to confirm within a time limit (and if so, how long)?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair and it's no work for the organiser.

**Q2.** Is there a cut-off before a trip after which members can no longer drop out or sign up, and what should happen to a late dropout's place?

**A.** No cut-off for those. Nobody can sign up once the trip has started. In the last 24 hours a freed place isn't handed out automatically: everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before might never see it, and the seat would go empty.

**Q3.** Should waiting-list promotion stop at some point before the trip (e.g. not move someone up the night before), and if so how long before?

**A.** Yes, 24 hours before. From then on everyone waiting is emailed and the first to accept gets it, because someone moved up the night before may never see the email. The hours are a setting, `late_window_hours` in the config.

**Q4.** Once a trip has started or passed, should sign-ups and drop-outs be blocked, and can organisers still edit, cancel or correct its details and attendee list?

**A.** Yes. Once it's started nobody joins, and a drop-out is refused with a plain message saying the trip has started, so they still show as going. Money and the like are the organiser's business. Whether organisers can still edit a past trip, I haven't thought about that. Your call.

**Q5.** Do any members share an email address (e.g. couples or families), and if so how should they log in and sign up as separate people?

**A.** Every member has their own address. A second member with the same address is refused, and addresses are compared ignoring case and spaces.

**Q6.** Does each trip have a named leader who takes one of the limited places, gets its notices and is shown to those going, or can any organiser manage any trip equally?

**A.** Any organiser can do anything on any trip. Each trip has a list of `contacts` picked from the organisers, starting with whoever made it and changeable with `PATCH /trips/{id}`, and replies to the trip's mail go to all of them. If none are left, replies go to the club contact in the config.

**Q7.** If a member drops out and then signs up again, do they go to the back of the queue?

**A.** Yes, they go to the back.

**Q8.** Can organisers override the limit or reorder the waiting list, or is it strictly first come, first served?

**A.** I haven't thought about that. Your call.

**Q9.** Should organisers be able to add or remove a particular member on a trip themselves, for example for someone who phones in?

**A.** Yes, some members phone. An organiser can sign someone up or drop them out by sending `member_id` in the body, and the member gets an email about it. A member can't do that for someone else.

**Q10.** If an organiser reduces the number of places below the number already going, what should happen: refuse the change, move the latest sign-ups to the front of the waiting list, or let the trip stay over-full?

**A.** Let it stay over-full. Nobody is removed. It takes no more sign-ups and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q11.** If an organiser increases the number of places, should waiting people be moved in automatically in list order?

**A.** Yes. They move up by the normal rules and get an email.

**Q12.** Can members bring guests, or is it strictly one place per member?

**A.** One guest per trip, named, and the guest takes a place. Send it as `guest_name`. Partners come along, but more than one would crowd members out.

**Q13.** Do memberships lapse, get suspended or depend on payment (including trip fees), so that some people should be blocked from signing up without being removed?

**A.** I haven't thought about that. Your call.

**Q14.** When a trip is cancelled, who should be emailed, and can a cancelled trip ever be reinstated?

**A.** Everyone signed up or waiting gets an email, and the trip stays in the list marked `cancelled: true`. A trip that vanishes makes people phone. Reinstating, I haven't thought about that. Your call.

**Q15.** Which trip changes should email people (date/time, title, number of places), and should those emails go to the waiting list as well as those going?

**A.** I haven't thought about that. Your call.

**Q16.** If a trip's date is moved, should everyone keep their place, and should a new reminder be sent even if one already went out?

**A.** I haven't thought about that. Your call.

**Q17.** How long before a trip should the reminder be sent, and should there be just one?

**A.** Just one, 2 days before at 09:00 club time, only to people with a place, and it tells them how to drop out. Two days leaves time to fill a freed place before the 24-hour rule starts. The days and the hour are settings, `reminder_days` and `reminder_hour`.

**Q18.** If someone signs up or is promoted, or a trip is created or moved, after the reminder time has already passed, should the reminder go out immediately or be skipped?

**A.** If someone gets a place after the reminder time, the reminder goes to them straight away, once. A trip created or moved after that point, I haven't thought about that. Your call.

**Q19.** Should organisers be able to include a reason or message in the email when they cancel or change a trip?

**A.** I haven't thought about that. Your call.

**Q20.** Should organisers be able to send their own message to everyone on a trip (and perhaps the waiting list), for example about weather or a changed meeting point?

**A.** I haven't thought about that. Your call.

**Q21.** Should members be able to opt out of any emails, such as reminders, or are all of them mandatory?

**A.** I haven't thought about that. Your call.

**Q22.** Should all members be emailed when a new trip is opened for sign-up, or do they find trips by looking?

**A.** I haven't thought about that. Your call.

**Q23.** Do trips need other details such as a description, meeting point, distance, difficulty or cost, to show in listings and emails?

**A.** I haven't thought about that. Your call.

**Q24.** Do any trips last more than one day, so that they need an end date or time?

**A.** I haven't thought about that. Your call.

**Q25.** Should ordinary members see who else is going on a trip, or only the number of places taken?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place only sees how many are going. Phone numbers must not get around.

**Q26.** Who should be able to see members' phone numbers, and should members be able to see a trip organiser's or leader's contact details?

**A.** Phone numbers and full names are for organisers only, so they don't get around. Whether members see the organiser's contact details, I haven't thought about that. Your call.

**Q27.** Do organisers or leaders need the list of who is coming, with phone numbers, sent to them before each trip, and if so how long before?

**A.** I haven't thought about that. Your call.

**Q28.** Do you need emergency contact details, medical notes or a waiver from people on trips, and if so who should be able to see them?

**A.** I haven't thought about that. Your call.

**Q29.** Can members update their own name, phone number and email address, or must an organiser do it?

**A.** I haven't thought about that. Your call.

**Q30.** If someone asks for a login link with an email that isn't a member's, should they get the same reply as a member and no email (so membership isn't revealed), or be told, or be able to register?

**A.** The same reply as a member, and no email. Otherwise anyone can find out who's in the club.

**Q31.** Should a new member get a welcome email with a login link when an organiser adds them, or only get a link when they ask for one?

**A.** I haven't thought about that. Your call.

**Q32.** Who can create or remove organisers, and must the club always keep at least one (e.g. can the last organiser be removed)?

**A.** I haven't thought about that. Your call.

**Q33.** When a member is removed from the club, should they be dropped from all upcoming trips (with waiting people promoted), and should they be emailed about it?

**A.** They're switched off, not deleted. Their places on upcoming trips are freed and passed on to the people waiting in the usual way, and past trips still show them. They don't get an email.

**Q34.** When a member is removed or an organiser loses that role, should their access end immediately, even if they are logged in?

**A.** A removed member is switched off and can't get in any more. An organiser losing the role, I haven't thought about that. Your call.

**Q35.** Do you need a history of who signed up, dropped out or was moved up and when, so organisers can settle disputes?

**A.** Yes, for anything an organiser does for someone else or to a trip: who, what and when, readable by organisers at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q36.** How long should past trips and members' personal data be kept before being deleted?

**A.** I haven't thought about that. Your call.

**Q37.** If an organiser creates or moves a trip to a start time in the past, should that be refused?

**A.** I haven't thought about that. Your call.

**Q38.** If an organiser makes several changes to a trip in quick succession (e.g. fixing a typo in the time), is one email per change acceptable?

**A.** I haven't thought about that. Your call.

**Q39.** Should members be told when their position on the waiting list changes, or only when they actually get a place?

**A.** I haven't thought about that. Your call.

**Q40.** Do trips have a minimum number of people, and if too few sign up what should happen?

**A.** I haven't thought about that. Your call.

**Q41.** If a member wants to bring a guest and only one place is left, should both wait, should the member go and the guest wait, or something else? And if a waiting pair is first in line when only one place frees up, should the next single person get it, or should it be held for the pair?

**A.** If they sign up together and only one place is left, they wait together, because the guest never holds a place or waits on their own. If a waiting pair is first in line and only one place frees, the next single person gets it and the pair stays first. An empty seat is worse than a skipped turn.

**Q42.** In the last 24 hours, if a place is free but people are waiting, can someone not on the waiting list take it by signing up, or is it only for those already waiting, who must accept it?

**A.** I haven't thought about that. Your call.

**Q43.** Can a member who is already going or waiting add, change or remove their guest (including cancelling only the guest) without losing their own place or position, including when the trip is full or in the last 24 hours? If they add a guest to a full trip, what happens to the guest?

**A.** Adding a guest is another `POST /trips/{id}/signup` with `guest_name`. If the trip is full it's refused with a plain message and their booking stays as it was, because a guest never waits alone. Changing or removing just the guest, I haven't thought about that. Your call.

**Q44.** When an organiser signs up a phone-in member and the trip is full, should that member join the back of the waiting list, or can the organiser put them on the trip anyway?

**A.** They join the back of the waiting list like anyone else, first come, first served. Whether an organiser can put them on anyway, I haven't thought about that. Your call.

**Q45.** Should members with a place see other people's guests in the `going` list, and if so in what form (e.g. full name, first name and initial, or "guest of Mary O.")?

**A.** I haven't thought about that. Your call.

**Q46.** Should a member be able to see from the trip itself whether they are going or waiting, and their position in the queue?

**A.** Yes. A member looking at a trip sees their own state in `me`, with `status` going, waiting, offered or none, and their `position` when waiting. They aren't shown how long the list is or who's on it. Organisers see all of it.

**Q47.** Which time zone is "club time" (e.g. Europe/London, including daylight saving changes), used for the reminder hour and the times shown in emails?

**A.** The club's own zone, set once in the config as `timezone`, an IANA name, `Europe/London` if it's not set. Everyone's in one place, so 9:00 has to mean 9:00 on the clock that day, summer or winter. Times in mail are 24-hour HH:MM.

**Q48.** Should a trip's contacts be emailed when someone drops out or gets a place, and if so at any time or only in the last 24 hours?

**A.** I haven't thought about that. Your call.

**Q49.** After a trip has started, should organisers still be able to drop someone or add someone to correct the record, for instance for a no-show or a walk-up?

**A.** I haven't thought about that. Your call.

**Q50.** How long should an emailed login link stay valid, should it work only once, and how long should a member stay logged in afterwards?

**A.** Seven days, and it works more than once. Staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing.

**Q51.** Do you already have a member list to load at the start (e.g. a spreadsheet of 200 people), or will organisers add members one at a time?

**A.** I haven't thought about that. Your call.

**Q52.** If a removed member rejoins and an organiser adds the same email again, should the old record be reactivated or the request refused?

**A.** I haven't thought about that. Your call.

**Q53.** Since outgoing mail is written as JSON files, is a `reply_to` field listing the contacts' email addresses how you want replies to reach them?

**A.** Yes, a `reply_to` list with the contacts' addresses. They reply to emails, so a person has to get it, never a no-reply.

**Q54.** In `contacts`, do you expect a list of organiser member ids or email addresses, both when sending `PATCH` and when reading a trip?

**A.** Organiser member ids, both ways. It starts as the organiser who made the trip and is changed with `PATCH /trips/{id}`.

**Q55.** What name, location, format and key names should the config file have (for `late_window_hours`, `reminder_days`, `reminder_hour`, the time zone and the club contact), or may we choose?

**A.** `DATA_DIR/config.json`, every key optional, read at start. The keys are `club_name`, `timezone` (Europe/London), `reminder_days` (2), `reminder_hour` (9), `late_window_hours` (24), `guest_limit` (1), `empty_place_alert_hours` (6), `claim_hours` (24) and `club_contact`. The numbers will be argued about at the next committee meeting, so they can't be in the code.
