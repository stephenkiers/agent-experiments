# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person on the waiting list get it automatically and be told by email, or be offered it and have to accept within a set time? Might you want to switch between these later?

**A.** Automatically. The first person waiting gets the place and is emailed, because it's fair and makes no work for the organiser. I haven't thought about switching later. Your call.

**Q2.** If places are given automatically, is there a point close to the trip (say the evening before) after which that should stop because people may not see the email in time, and what should happen to the free place then?

**A.** Yes, but the point is 24 hours before the start, not the evening before. Inside that window nobody is moved up automatically. Everyone waiting is emailed, and the first to accept gets the place with `POST /trips/{id}/accept`. Someone moved up an hour before may never see it, and the seat goes empty. The hours are a setting, `late_window_hours`.

**Q3.** If an organiser lowers the number of places below the number already going, should we refuse the change, keep everyone and just let no one new in, or move the most recent sign-ups to the waiting list?

**A.** Keep everyone. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** Until when can members sign up, and until when can they drop out: right up to the start, or is there an earlier cut-off (perhaps different per trip) after which they must contact the organiser?

**A.** Right up to the start, for both. Nobody signs up once the trip has started, and there's no earlier cut-off.

**Q5.** How long before a trip should the reminder go out (for example 24 or 48 hours), is it one reminder or several, and is it the same for every trip or chosen per trip?

**A.** One reminder, 2 days before at 09:00 club time, and only to people with a place. It says how to drop out. Two days gives time to fill a freed place before the last 24 hours. It's the same for every trip, set in the config as `reminder_days` and `reminder_hour`.

**Q6.** May ordinary members see who else is going or waiting, or only how many places are taken, with names and phone numbers visible to organisers only? Should other members' names also be kept out of all emails?

**A.** A member who has a place sees the others going as first name and initial, like `{"name": "Mary O."}` in the `going` list. Full names and phone numbers are for organisers only. A member without a place sees only how many are going, because phone numbers must not get around. Names in emails I haven't thought about. Your call.

**Q7.** Can any organiser see, change and cancel every trip, or only the trips they set up themselves? Do you foresee other roles, such as a trip leader who sees only the list for their own trip?

**A.** Any organiser can do anything on any trip. I haven't thought about other roles. Your call.

**Q8.** Does one sign-up always mean one person, or do members need to bring guests who also take up places, now or later?

**A.** A member may bring one guest per trip. The guest is named and takes a place. Partners come along, but more than one would crowd members out. The sign-up carries `guest_name`, and that booking counts 2 in `places_taken`.

**Q9.** When an organiser changes a trip, which changes (date or time, title, number of places) should trigger an email, should it go to those waiting as well as those going, and do people keep their places without reconfirming?

**A.** I haven't thought about that. Your call.

**Q10.** When a trip is cancelled, should both those going and those waiting be emailed and any reminder stopped? Is cancelling final, or can a trip be reinstated, and if so do people get their places back?

**A.** Yes, everyone going or waiting gets an email, and the trip stays in the list with `cancelled: true`. A trip that vanishes makes people phone. Stopping the reminder and reinstating a trip I haven't thought about. Your call.

**Q11.** When a member is removed from the club, should they lose their places on all upcoming trips, with the next people waiting moved up and emailed?

**A.** Yes. Their places on future trips are freed and passed on by the normal rules, with an email to whoever moves up.

**Q12.** When a member is removed, should their name, email and phone number be erased completely, including from past trips, or should some record of who went on what be kept?

**A.** Keep it. They're switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q13.** If an organiser raises the number of places, should people on the waiting list be moved in straight away, in order, and emailed?

**A.** Yes. They move up by the normal rules, in order, and are emailed.

**Q14.** Should people still on the waiting list get the reminder or a message that they did not get a place, or should only those who are going hear from us before the trip?

**A.** Only people with a place get the reminder. A message telling waiting people they didn't get a place I haven't thought about. Your call.

**Q15.** If a trip is moved to a new date after the reminder has already gone out, should a fresh reminder be sent for the new date?

**A.** I haven't thought about that. Your call.

**Q16.** How long should an emailed login link work and should it work only once (we suggest 15 minutes to an hour, single use), and how long should someone then stay logged in on a device: a day, a month, or until they log out?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing. Staying logged in lasts 90 days.

**Q17.** If someone asks for a login link with an email address that isn't a member's, should we show the same reply as normal and send nothing, so outsiders can't find out who is a member? Should we also limit how often links can be requested (say 5 in 15 minutes), so nobody can flood an inbox?

**A.** Yes, the same reply either way, otherwise anyone can find out who's in the club. And yes to a limit, but 3 links per address per hour, counting addresses that aren't members too. That stops someone filling a member's inbox.

**Q18.** Do organisers need to be able to sign up or remove a particular person on a trip on that member's behalf, for example someone who phones in?

**A.** Yes, some members phone. The organiser's call carries `member_id`, and the member gets an email. A member can't do it for someone else.

**Q19.** Who may make a member an organiser or take that role away, can organisers remove each other (including the first one), and should we block removing the last remaining organiser so the club can't lock itself out?

**A.** I haven't thought about that. Your call.

**Q20.** Can organisers also sign up for trips as walkers, taking up a place like anyone else?

**A.** I haven't thought about that. Your call.

**Q21.** Is the waiting list always strictly first come, first served, with someone who drops out and signs up again going to the back, or might you want priority for some people (for example new members or those who missed out last time)?

**A.** Strictly first come, first served, with no priority. Someone who drops out and signs up again goes to the back.

**Q22.** Besides title, start time and places, what do members need to know about a trip (meeting point, description, difficulty, leader or organiser contact, end time), and should that be in the reminder?

**A.** I haven't thought about that. Your call.

**Q23.** Are any members under 18, or do you plan to hold sensitive information such as medical notes or emergency contacts, which would need stricter protection?

**A.** I haven't thought about that. Your call.

**Q24.** Should a removed member be logged out immediately, with any unused login link disabled, and should they be emailed to say they have been removed?

**A.** Yes, they can't log in any more. They don't get an email.

**Q25.** Should cancelled trips still appear in the trip list marked as cancelled, and should past trips stay in it, or should members see only upcoming trips?

**A.** Cancelled trips stay in the list marked cancelled, because a trip that vanishes makes people phone. Past trips are left out unless someone asks for them, and the list runs soonest first.

**Q26.** Should members see their own status on a trip (going, waiting and at what position, or not signed up), and should waiting members be emailed when their position moves up or only when they get a place?

**A.** Yes. A member sees their own state: going, waiting with their own position, offered, or none. That's the `me` field on the trip. They aren't shown how long the list is or who's on it. Emails when the position moves I haven't thought about. Your call.

**Q27.** Should members get a confirmation email for things they do themselves (signing up, joining the waiting list, dropping out), and a welcome email when an organiser adds them, or only emails about changes made by others?

**A.** I haven't thought about that. Your call.

**Q28.** Should organisers be emailed when something needs their attention, such as someone dropping out close to the trip, and if so for which events, or will they just check the list?

**A.** I haven't thought about that. Your call.

**Q29.** If the normal reminder time has already passed, because someone got a place late or the service was down, should the reminder still be sent straight away as long as the trip hasn't started?

**A.** Yes. If someone gets a place after the reminder time, the reminder goes to them at once, one time.

**Q30.** Who should be able to change a member's details (name, phone, email): the member, organisers or both? If a member's mailbox is compromised, who can change the address or log them out everywhere?

**A.** I haven't thought about that. Your call.

**Q31.** May a member be signed up for two trips on the same day or at overlapping times, and should there be any limit on how many trips they can hold places on at once, or a penalty for late drop-outs?

**A.** I haven't thought about that. Your call.

**Q32.** Which time zone should trip times be shown in within emails (UK local time or something else), and will all trips be in that same time zone?

**A.** The club's own time zone, set once in the config as `timezone` (`Europe/London` unless changed), in everything sent and shown, with times as 24-hour HH:MM. Yes, all trips are in that zone. Everyone is in one place, and '9:00' must mean 9:00.

**Q33.** How long should past and cancelled trips, their attendee lists and phone numbers, and the stored copies of sent emails be kept before deletion, and do you want reports from them, such as attendance by member?

**A.** I haven't thought about that. Your call.

**Q34.** Have members agreed that organisers can see their phone number, may a member have none on file, and should organisers see numbers for people on the waiting list too, at all times or only close to the trip?

**A.** I haven't thought about that. Your call.

**Q35.** Once a trip has started or finished, should it be locked so nobody can sign up, drop out, edit or cancel it? May organisers create a trip with a start time in the past to record one that already happened, or should that be refused as a mistake?

**A.** Once a trip has started, nobody can sign up, and a drop-out is refused with a plain message that the trip has started. Editing, cancelling or creating a trip in the past I haven't thought about. Your call.

**Q36.** If an organiser adds someone whose email address is already registered (ignoring upper and lower case), should we refuse it or update the existing person? If the person was removed earlier, do they start afresh or get their old history back?

**A.** Refuse it. Every member has their own address, compared ignoring case and spaces. What happens with someone removed earlier I haven't thought about. Your call.

**Q37.** Who will look after the running service and its backups, who will have access to the machine, how much recent data could you tolerate losing, and is it fine if changing settings or email wording means editing a file on the server?

**A.** Who looks after it and who has access I haven't thought about. Your call. On data, a sign-up that was confirmed must survive the server being killed, because a lost sign-up strands someone. And yes, editing a file is fine: the numbers live in `DATA_DIR/config.json` and the email wording in `templates/`.

**Q38.** Do you need a record of who did what and when (sign-ups, drop-outs, organiser changes, removals) to settle disputes, who should be able to see it, and how long should it be kept?

**A.** Yes, for things an organiser does for someone else or to a trip, with who and when. When a member says 'I never dropped out', someone has to be able to check. Organisers can read it at `GET /log`. How long to keep it I haven't thought about. Your call.

**Q39.** Do you expect to need any of these later: charging or deposits, repeating trips set up in one go, people joining the club themselves through the service, or use by other clubs or sections with their own members and trips?

**A.** No self-joining: only people an organiser has added can log in, because open sign-up invites strangers on to trips. Money is the trip organiser's business, not the tool's. The rest I haven't thought about. Your call.

**Q40.** Should members be able to turn off any of the emails, such as reminders, or does everyone get all of them, and might you later want to send messages another way, such as text message or WhatsApp?

**A.** I haven't thought about that. Your call.

**Q41.** If one place frees up but the first booking on the waiting list is for two (a member plus guest), should the place go to the next person who needs only one, or stay empty until two are free so the first in line isn't overtaken?

**A.** It goes to the next person who needs only one place. The pair stays first in line and moves up when two places are free. An empty seat is worse than a skipped turn.

**Q42.** Inside the last 24 hours, if a place is free and people are waiting, may a member who isn't on the waiting list sign up and take it directly, or is it only for those already waiting?

**A.** I haven't thought about that. Your call.

**Q43.** Can a member add, change or drop their guest after signing up without losing their own place or their spot on the waiting list? If they add a guest when the trip is full, should we refuse and leave their booking as it was?

**A.** Changing or dropping the guest I haven't thought about. Your call. Adding a guest when the trip is full is refused with a plain message, and the booking stays as it was, because a guest never waits alone. Adding one later is just a second `POST /trips/{id}/signup` with `guest_name`.

**Q44.** If an organiser signs up a member who phones in and the trip is already full, should that member join the back of the waiting list like anyone else, or may the organiser deliberately put them on the trip over the limit?

**A.** They join the back of the waiting list like anyone else. The organiser's call just carries `member_id`, and the member gets an email.

**Q45.** If a member signs up with a guest and only one place is left, should the pair go on the waiting list together, be refused, or should the member be offered the single place without the guest?

**A.** They go on the waiting list together. A booking is the member and their guest, and they move up when two places are free.

**Q46.** Inside the last 24 hours, if one place is free and a member waiting with a guest tries to accept, should they be refused because two places are needed, or may they take the place alone and leave the guest out?

**A.** I haven't thought about that. Your call.

**Q47.** If an organiser moves a trip so that it enters or leaves the last 24 hours, should the rule for filling free places follow the new start time at once? For example, if a late place is on offer and the trip moves to next month, should the offer be withdrawn and the place go automatically to the first person waiting?

**A.** I haven't thought about that. Your call.

**Q48.** How should a guest appear to other members who have a place: by first name and initial, as just 'guest of Mary O.', or not at all? Organisers would see the guest's full name.

**A.** I haven't thought about that. Your call.

**Q49.** Should the log also record what members do themselves (signing up, dropping out, accepting a place), so an organiser can check a claim of 'I never dropped out', or only what organisers do?

**A.** Only what organisers do for someone else or to a trip, with who and when, readable at `GET /log`. That's the case where a member says 'I never dropped out' and someone has to check.

**Q50.** May an organiser accept a last-24-hours place on behalf of a waiting member who phones in, with the member emailed as for other changes made for them?

**A.** I haven't thought about that. Your call.

**Q51.** When a last-24-hours place has been offered to everyone waiting and someone takes it, should the others be emailed that it has gone, or only find out if they try to accept?

**A.** Emailed. As soon as the place is taken, everyone else who was offered it gets a mail saying it's gone.

**Q52.** Should organisers be able to see a list of all members with name, email and phone, for example to find someone who phones in, or should they see contact details only for people on a trip's list?

**A.** I haven't thought about that. Your call.

**Q53.** Emails need to tell people how to drop out or accept a place. Should they link to a page on the club's site (if so, what web address should we use), or just say to log in and open the trip?

**A.** I haven't thought about that. Your call.

**Q54.** Should emails about freed places go out at any hour, including the middle of the night, or be held until morning even if that delays filling the place?

**A.** I haven't thought about that. Your call.

**Q55.** If someone changes a setting such as the late window or reminder time, should it apply to trips already set up, or only to trips created afterwards?

**A.** I haven't thought about that. Your call.
