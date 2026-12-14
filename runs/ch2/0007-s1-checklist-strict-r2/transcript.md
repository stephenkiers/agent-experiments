# Questions put to the client, and the client's answers

**Q1.** When someone drops out of a full trip, should the first person on the waiting list be given the place automatically and emailed, or be offered it and have to confirm (and if so, within how long)?

**A.** Given automatically to the first person waiting, and they're emailed. It's fair and it's no work for the organiser.

**Q2.** Is there a cut-off after which members can no longer sign up or drop out (e.g. 24 hours before the trip, or once it starts), and can organisers still make changes on a member's behalf after it?

**A.** Nobody can sign up once the trip has started. Dropping out after the start is refused too, with a plain message that the trip has started, and they still show as going, because money and reservations are the organiser's business. Whether organisers can change things on a member's behalf after the start, I haven't thought about that. Your call.

**Q3.** Should organisers be able to add or remove a particular member from a trip or waiting list (e.g. for someone who phones in), including going over the place limit?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, and the member gets an email. Put `member_id` in the body, plus `guest_name` if there's a guest. A member trying the same for someone else is refused. Going over the place limit I haven't thought about. Your call.

**Q4.** How long before the trip should the reminder go out, and should people on the waiting list get any reminder or notice too?

**A.** One reminder, two days before at 09:00 club time, only to people who have a place, and it says how to drop out. Two days leaves time to fill a freed place before the last 24 hours. The days and hour are settings, `reminder_days` and `reminder_hour`, and the waiting list gets no reminder.

**Q5.** If someone signs up or is promoted after the reminder time has already passed, should they get a reminder straight away?

**A.** Yes, send it to them straight away, just once.

**Q6.** If an organiser reduces the number of places below the number already going, should the latest sign-ups be moved to the front of the waiting list, should everyone keep their place, or should the change be refused?

**A.** Everyone keeps their place. The trip is over-full, takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself. A drop-out moves nobody up until it's back below the new number.

**Q7.** When an organiser raises the number of places, should waiting people be moved in automatically, in order, and emailed?

**A.** Yes. They move up by the normal rules, in order, and each one gets an email.

**Q8.** Which trip changes should email people (date/time, title, places), and should waiting-list members be told as well as those going, including on cancellation?

**A.** On cancellation, yes: everyone signed up or waiting is emailed, and the trip stays in the list with `cancelled: true`. A trip that vanishes makes people phone. Emails for changes to the date, title or places I haven't thought about. Your call.

**Q9.** Should ordinary members see the names of who else is going on a trip, or only the numbers? (Phone numbers would stay organiser-only.)

**A.** A member with a place sees the others going as first name and initial, like "Mary O.", in a `going` list of `{"name": ...}`. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers mustn't get around.

**Q10.** Should members be able to see their own status on each trip (going, or waiting and at what position)?

**A.** Yes. Reading a trip, a member sees their own state under `me`, with a `status` of going, waiting, offered or none, plus a `position` when waiting. They aren't shown how long the waiting list is or who's on it. Organisers see all of it.

**Q11.** Should organisers get an email when someone drops out or is promoted from the waiting list, especially close to the trip date?

**A.** I haven't thought about that. Your call.

**Q12.** Do members get an email confirming their own actions (signing up, joining the waiting list, dropping out), or only when something happens that they didn't do themselves?

**A.** I haven't thought about that. Your call.

**Q13.** Can only people an organiser has added log in (no self-registration)?

**A.** Yes, only people an organiser has added, through `POST /members`, which is organiser-only. The club knows its members, and open sign-up invites strangers onto trips.

**Q14.** How long should an emailed login link stay valid, and is it fine for it to work only once?

**A.** Seven days, and it shouldn't work only once. It can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q15.** How long should a member stay logged in before needing a new link?

**A.** Ninety days.

**Q16.** When a member is removed from the club, should they be dropped from all future trips (promoting waiting people) and logged out immediately?

**A.** Yes. They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on to people waiting, and past trips still show them. The removed member gets no mail.

**Q17.** Can organisers make other members organisers or take that away later, and should the system prevent removing the last organiser?

**A.** I haven't thought about that. Your call.

**Q18.** Do organisers need to edit a member's name, email or phone, or should members be able to update their own details?

**A.** I haven't thought about that. Your call.

**Q19.** Do you have an existing member list that needs to be imported in bulk?

**A.** I haven't thought about that. Your call.

**Q20.** Can organisers sign up for trips and take a place like any other member?

**A.** I haven't thought about that. Your call.

**Q21.** Should a member be prevented from signing up for two trips that fall on the same day, or limited in how many upcoming trips they can book?

**A.** I haven't thought about that. Your call.

**Q22.** Does the club need to track payments, or anything else per sign-up such as emergency contacts, car sharing or notes to the organiser?

**A.** No payments. Money is the trip organiser's business, not the tool's. The other things I haven't thought about. Your call.

**Q23.** Should trips carry more detail than title, start time and places, such as meeting point, description or leader, or is that likely to be added soon?

**A.** I haven't thought about that. Your call.

**Q24.** Should past and cancelled trips stay visible to members in the trip list, or only upcoming ones?

**A.** Past trips are left out unless someone asks for them, and the list runs soonest first. Cancelled trips stay in, marked cancelled, so nobody wonders where a trip went.

**Q25.** Can a cancelled trip ever be reinstated, or would an organiser just create a new one?

**A.** I haven't thought about that. Your call.

**Q26.** Should emails show times in UK time (with summer time), or which time zone is the club in?

**A.** Every time is in the club's own time zone, set once in `config.json` as `timezone`. It's `Europe/London` if nothing's set, so UK time with summer time. Times in mail are written as 24-hour HH:MM. Everyone's in one place, and 9:00 must mean 9:00.

**Q27.** If personal data must be deleted when someone leaves, should their past trip attendance be erased too, or kept without contact details?

**A.** We don't delete them: a member who leaves is switched off, and past trips still show them, because the club wants its trip history. Erasing for legal reasons I haven't thought about. Your call.

**Q28.** You mentioned the last 24 hours before a trip: how should a freed place be handled then (for example, offered to waiting members rather than given automatically), and who is it offered to?

**A.** In the last 24 hours a freed place isn't given out automatically. Everyone waiting is emailed, and the first to accept gets it with `POST /trips/{id}/accept` and an empty body, which answers 200 with `{"status": "going"}`. Someone moved up an hour before might never see the email, and then the seat goes empty.

**Q29.** If a place is offered to someone, how do they accept or decline it, how long does the offer stay open, and what happens to the offer and their waiting-list spot if they decline or don't answer?

**A.** They accept with `POST /trips/{id}/accept`. If nobody takes it, the offer stays open until the trip starts. If the place is still empty a set number of hours before the start, the organisers get an email; the setting is `empty_place_alert_hours`, 6 unless changed. Declining, and what happens to their spot on the waiting list, I haven't thought about. Your call.

**Q30.** How should guests work: who may bring one, how many per member, and does each guest take up a place?

**A.** Any member may bring one guest per trip. The guest is named and takes a place. Send `guest_name` with the sign-up, and that booking counts 2 in `places_taken`. Partners come along, and more than one guest would crowd members out.

**Q31.** When there isn't room for both a member and their guest, or a member with a guest reaches the top of the waiting list and only one place is free, what should happen?

**A.** A member with a guest moves up only when two places are free. People behind them who need one place go ahead of them, and the pair stays first in line. An empty seat is worse than a skipped turn.

**Q32.** Can a member add or remove a guest after signing up without losing their own place or queue position, and is there any time limit on doing so?

**A.** I haven't thought about that. Your call.

**Q33.** Are there any other rules about late drop-outs or late sign-ups, such as a cut-off, a warning, or telling the organiser when someone pulls out close to the trip?

**A.** Nobody can sign up once the trip has started, and dropping out after the start is refused with a plain message. A warning, or telling the organiser when someone pulls out late, I haven't thought about. Your call.

**Q34.** Is there anything that should limit or delay particular members from signing up, such as a booking window that opens on a set date, priority for some members, or consequences for late drop-outs or no-shows?

**A.** No priority. It's first come, first served, so it's fair and plain to see. Booking windows and consequences for late drop-outs or no-shows I haven't thought about. Your call.

**Q35.** If a trip's date or time changes after people have signed up or had their reminder, is there anything you expect beyond emailing them and sending a fresh reminder for the new date, such as asking them to reconfirm?

**A.** I haven't thought about that. Your call.

**Q36.** Besides the reminder days, reminder hour and time zone, is there any other rule or value you expect the club to want to change in the settings file?

**A.** Yes, all in `config.json`: the club name (`club_name`), the late window in hours (`late_window_hours`, 24), the guest limit (`guest_limit`, 1), `empty_place_alert_hours` (6), `claim_hours` (24) and a club contact address (`club_contact`). Those numbers will be argued about at the next committee meeting.

**Q37.** If the server has been down when a reminder or other timed step was due, should it be carried out late on restart (as long as the trip hasn't started), or skipped?

**A.** Each reminder is sent exactly once, so if it was missed while the server was down it goes out on restart, but never twice. Other timed steps I haven't thought about. Your call.

**Q38.** Should organisers be able to see a history of who signed up, dropped out or was moved up, and when, for settling disputes?

**A.** I haven't thought about that. Your call.
