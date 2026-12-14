# Worked examples a developer sent the client, and what the client said

**Example 1.** **A pair at the head of the queue, one seat, nobody else waiting.** Ridge Walk on Sat 15 May is full, and only Mary Olsen with their guest Tom is waiting when Raj drops out on 3 May. The seat stays empty, Mary stays first and gets no email. When Sue, who isn't on the list, signs up on 4 May, Sue gets that seat straight away (`going`) and a confirmation, ahead of Mary.

**Client:** Not quite. When one place frees and only a member with a guest is waiting, Mary is offered it alone and has `claim_hours`, 24 unless changed, to take it without the guest. While she holds the offer nobody else can take it, so Sue joins the waiting list, and the seat passes on only if Mary doesn't claim it.

**Example 2.** **Last 24 hours, one seat, a pair and a single waiting.** At 15:00 on Fri 14 May one place frees; Mary (with a guest) is first in the queue and Ken (alone) is second. Both are emailed: Ken's email says the first to accept gets it, and Mary's says the same but that they must remove their guest before accepting. If Mary accepts with the guest still on, Mary is refused with that explanation and stays first in the queue.

**Client:** Fine.

**Example 3.** **Removing a guest to fit, in the last 24 hours.** Mary and their guest are waiting, one seat has been on offer since 15:00 on Friday, and at 16:00 Mary removes the guest. Mary is not moved up automatically: they stay waiting, are emailed the offer as a single person, and get the place only if they accept before anyone else does.

**Client:** Fine.

**Example 4.** **A fresh single sign-up when only a pair is waiting, in the last 24 hours.** At 18:00 on Friday one seat is free and the only people waiting are Mary and their guest, who can't use it. Sue signs up, gets the seat at once (`going`) and is sent a confirmation and the reminder. Mary stays first in the queue, and the trip's contacts get no email about it.

**Client:** No. In the last 24 hours Sue can't jump in. She joins the waiting list and is sent the same offer, and she gets the seat only if she accepts first with `POST /trips/{id}/accept`.

**Example 5.** **Moved later, out of the 24-hour window.** At 12:00 on Fri 14 May a seat on Saturday's full walk is on offer and nobody has accepted. An organiser moves the walk to 22 May, so the first waiting person who fits is given the seat automatically. They get one email saying they have a place, with the new date, and the others going and waiting are emailed the old and new times.

**Client:** Fine.

**Example 6.** **Moved closer, into the window.** Ridge Walk on 22 May is moved at 12:00 on 14 May to 09:00 on 15 May, and has a free seat that only a waiting pair couldn't use. Everyone keeps their place or queue spot and is emailed the old and new times, and those going also get the reminder straight away. From then on any freed seat is offered for acceptance, not handed out.

**Client:** Fine.

**Example 7.** **A small time change after the reminder has gone.** The reminder went at 09:00 on Thu 13 May, and at 14:00 an organiser moves the start from 10:00 to 10:30 on the 15th. Each person going gets two emails at once: one giving the old and new times, and a fresh reminder for 10:30.

**Client:** Fine.

**Example 8.** **Drop out and rejoin after the reminder.** Raj got the reminder on Thu 13 May, drops out at 11:00 and signs up again at 12:00 while there is still room. Raj gets a confirmation for each action and then the reminder again, because this is a new booking.

**Client:** Fine.

**Example 9.** **Late sign-up.** Sue signs up at 20:00 on Fri 14 May for a walk at 10:00 next morning with places free. Sue gets two separate emails straight away, the sign-up confirmation and the reminder. The reminder says how to drop out.

**Client:** Fine.

**Example 10.** **Over-full trip after places are cut.** A trip has 12 going, and an organiser lowers places to 10 while 2 people wait. All 12 stay and nobody is emailed; `places_taken` shows 12 of 10. When one person drops out, and then another, nobody moves up; only a third drop-out (leaving 9) gives the first waiting person a place.

**Client:** Fine.

**Example 11.** **More places added in the last 24 hours.** At 17:00 on Friday an organiser raises a full trip from 12 to 14 places while Ken and Ann are waiting. Neither is moved up automatically: both are emailed that places are free and the first to accept gets one. The change is recorded in the log with the organiser's name and time.

**Client:** Fine.

**Example 12.** **Guest removed by a going member in the last 24 hours.** At 19:00 on Friday Raj, who has a place, removes their guest but stays on the walk. The freed seat is offered by email to everyone waiting, and the trip's contacts are emailed that a place has come free, just as for a drop-out.

**Client:** Fine.

**Example 13.** **Leaving only the waiting list, late on.** At 20:00 on Friday Ann, who is waiting and has no place, drops out. Ann gets a confirmation and it is recorded in the log, but the trip's contacts are not emailed and no new offer goes out.

**Client:** Fine.

**Example 14.** **Adding a guest to the last seat while a pair waits.** A trip has one free seat, and only Mary and their guest are waiting for two. Raj, already going, adds a guest called Jo: Jo takes the seat and Raj gets a confirmation. Mary stays first in the queue.

**Client:** No. If only Mary and her guest are waiting, the free seat is offered to Mary alone for `claim_hours`, and nobody else can take it while she holds the offer. So Raj's guest is refused with a plain message and his booking stays as it was.

**Example 15.** **Removing a member in the last 24 hours.** At 13:00 on Friday an organiser removes Raj from the club; Raj is going on Saturday's walk with a guest. Raj is logged out, both seats come free and are offered to everyone waiting, and Raj gets no email. The trip's contacts are emailed that two places have come free, and the log records who removed Raj and when.

**Client:** Fine.

**Example 16.** **No contacts left.** The only contact for a trip is removed from the club, and later a member drops out in the last 24 hours. The "please phone anyone who needs it" email goes to the `club_contact` address, and replies to the trip's other emails go there too.

**Client:** Fine.

**Example 17.** **An organiser acting within their own trip.** Priya is a contact for Saturday's walk and at 15:00 on Friday drops Raj out on their behalf after Raj phones. Raj is emailed that Priya took them off, the waiting list gets the offer, and all contacts, Priya included, are emailed about the late drop-out.

**Client:** Fine.

**Example 18.** **Meeting point changed.** On 10 May an organiser changes a trip's description from "Meet at the station" to "Meet at the church car park". Everyone going and waiting is emailed the new description. If the reminder had already gone, no second reminder is sent, only this change email.

**Client:** Fine.

**Example 19.** **Several changes at once.** An organiser changes a trip's title and date in one edit. Each person going or waiting gets one email listing both the old and new values, not two emails.

**Client:** Fine.

**Example 20.** **Cancelling in the last 24 hours with an offer open.** At 08:00 on Saturday a walk due at 10:00 is cancelled with the reason "Flooded path". Everyone going and waiting is emailed the cancellation and reason. Anyone who then tries to accept or drop out is refused with a message that the trip is cancelled, and no further reminders or offers are sent.

**Client:** Fine.

**Example 21.** **First start.** The service starts with `ORGANISER_EMAIL=chair@example.org` and an empty data folder. That person is an organiser with a blank phone number and "chair" as their name until an organiser fills them in, and gets no welcome email; they ask for a login link like anyone else. Replies to club emails go to that address until `club_contact` is filled in.

**Client:** Fine.

**Example 22.** **Loading members on day one.** An organiser adds Mary Olsen, who immediately gets a welcome email explaining that they can ask for a login link with this address. The welcome email has no login link in it, so it can't have expired if they open it weeks later. Adding 200 people sends 200 such emails at once.

**Client:** Fine.

**Example 23.** **A walk that already has names on a paper list.** On day one an organiser creates a walk starting tomorrow and signs up 10 members on their behalf. Each of the 10 immediately gets an email saying the organiser added them, plus the reminder as a second email.

**Client:** Fine.

**Example 24.** **Changing the first organiser setting later.** After months of use the machine is restarted with a different `ORGANISER_EMAIL`, while the club still has organisers. Nothing changes: no new organiser is made, and nobody removed or demoted comes back.

**Client:** Fine.

**Example 25.** **Correcting an email address.** An organiser changes Ken's email from ken@old.example to ken@new.example. Ken is signed out everywhere, login links sent to the old address stop working, and all later mail, including reminders and retries of failed trip mail, goes to the new one. No email is sent about the change itself.

**Client:** Fine.

**Example 26.** **Mail down during an offer.** At 15:00 on Friday a seat is offered but the email to Ann fails, while Ken's goes through and Ken accepts at 15:05. Ann's offer is not retried, because the seat has gone. It stays on the failures list marked as not sent, so an organiser can see Ann never got it.

**Client:** Fine.

**Example 27.** **What organisers see on the failures list.** Sue signs up while the mail service is down: Sue is `going` and the booking is saved. The confirmation appears in `GET /mail/failures` after the first failed try, showing Sue's address, the subject and the time, and disappears from the list if a retry succeeds.

**Client:** Fine.

**Example 28.** **A login link when mail is down.** Ann asks for a link and the sending fails; Ann sees the usual reply. It is retried every 15 minutes like other mail, and these attempts count as one of Ann's 3 links for the hour.

**Client:** Fine.

**Example 29.** **A walk that started this morning.** At 10:30 a member lists trips, and the walk that began at 10:00 is no longer shown unless past trips are asked for. A cancelled walk also leaves the normal list once its original start time has passed.

**Client:** Fine.

**Example 30.** **Changing the reminder setting mid-season.** The committee changes `reminder_days` from 2 to 3 and the server is restarted on Wed 12 May, after 09:00. People going on Saturday 15 May who haven't had a reminder get it straight away. Anyone who already had a reminder for that trip time doesn't get another.

**Client:** Fine.
