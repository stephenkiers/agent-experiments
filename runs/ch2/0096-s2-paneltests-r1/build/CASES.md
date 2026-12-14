# Worked examples a developer sent the client, and what the client said

**Example 1.** **A guest, but only one late place.** Priya is waiting with a guest for Saturday's 10:00 walk, and at 15:00 on Friday one place comes free, so Priya is emailed along with everyone else waiting. Priya accepts, but is told "Only one place is free. Remove your guest first if you want to come alone", and nothing changes. The place stays open for whoever accepts it next, including Priya after removing the guest.

**Client:** No. Priya's accept with `POST /trips/{id}/accept` should give her the place on her own, without the guest. In the last 24 hours the first to accept gets it, and an empty seat is worse than making her remove the guest first.

**Example 2.** **Only a pair waiting when the last 24 hours begin.** On Tuesday one place comes free on Saturday's 10:00 walk, but the only people waiting are Tom and a guest, who need two, so the place stays empty. At 10:00 on Friday Tom is emailed that one place is free and can be accepted by someone coming alone. Tom keeps the same spot in line unless Tom removes the guest and accepts.

**Client:** No. On Tuesday Tom should be emailed straight away and offered the place. He has `claim_hours`, 24 unless changed, to take it without the guest, and nobody else can take it while he holds the offer. If he doesn't claim it, it passes to the next pair in line.

**Example 3.** **A solo sign-up while a pair waits.** A week before a walk one place is free, and the only people waiting are Tom and a guest. Asha signs up alone, gets the place straight away and is emailed that Asha is going. Tom and the guest stay first in line and are sent nothing.

**Client:** No. When only pairs are waiting, the free place is offered to Tom first and held for him for `claim_hours`, so nobody else can take it meanwhile. Asha goes on the waiting list behind him.

**Example 4.** **Removing a guest while waiting.** Ten days before a walk one place is free, and Tom is first in line with a guest, waiting for two. Tom removes the guest, is moved straight into the free place and gets one email saying Tom now has a place and the guest is no longer booked.

**Client:** Fine.

**Example 5.** **A member phones to accept a late place.** At 17:00 on Friday a place is free on Saturday's walk, and Joan, who is waiting and doesn't read email, phones an organiser. The organiser accepts it on Joan's behalf, so Joan is going and is emailed to say so. Joan also gets the reminder then, and the history shows which organiser did it and when.

**Client:** Fine.

**Example 6.** **An organiser signs up someone already waiting.** It is the last 24 hours, one place is free, and Ben is third in line. An organiser uses the ordinary sign-up for Ben, and Ben is given the free place ahead of the two in front and emailed. The two in front stay waiting in the same order. If Ben had done the same thing themselves, nothing would have changed and Ben would still be third.

**Client:** Fine.

**Example 7.** **A late place, and who the organisers hear about.** At 18:00 on Friday Carol drops out of Saturday's full walk while Dev and Ed are waiting. Dev and Ed are each emailed that the first to accept gets the place, and Carol gets a drop-out confirmation. The trip's contacts get an email saying Carol dropped out, with the names and phone numbers of Dev and Ed in waiting-list order so they can ring them.

**Client:** Fine.

**Example 8.** **Accepting too late.** Dev and Ed are both emailed about one free place, and Ed accepts first and gets it. When Dev tries an hour later, Dev is told "That place has been taken. You are still 1st on the waiting list." No further email is sent to Dev unless another place comes free.

**Client:** When Ed takes the place, Dev should be emailed at once that it has gone, and so should everyone else who was offered it. Dev shouldn't have to find out by trying to accept.

**Example 9.** **Joining while a late place is still open.** At 20:00 on Friday a place is free but Dev, who was emailed about it, hasn't accepted. Fay, who wasn't on the list, signs up and is told Fay is 2nd in line. Fay's waiting-list email also says one place is free now and the first to accept gets it, so Fay can take it at once.

**Client:** Fine.

**Example 10.** **Trip moved further away.** On Friday a place is free on Saturday's walk and Dev and Ed haven't accepted it. The organiser then moves the walk to the following Saturday, so the 24-hour rule no longer applies and Dev, first in line, is given the place automatically. Dev gets an email saying Dev is going on the new date, and Ed gets one with the old and new dates.

**Client:** Fine.

**Example 11.** **Trip brought close.** A walk has one free place, with only Tom and a guest waiting, and the organiser moves it from next week to 09:00 tomorrow. Everyone going or waiting is emailed the old and new times. Tom's email also says that one place is free for the first person waiting to accept, and Tom would have to come without the guest.

**Client:** Fine.

**Example 12.** **A small change of time after the reminder.** The reminder for Saturday's 10:00 walk went to Grace on Thursday, and on Friday the organiser changes the start to 10:30. Grace gets an email showing 10:00 changed to 10:30, followed straight away by one new reminder showing 10:30.

**Client:** Fine.

**Example 13.** **Signing up after reminders have gone.** On Friday morning Hal signs up for a free place on Saturday's walk. Hal gets two emails at once: one confirming the sign-up, and the reminder with the date, the start time and how to drop out. If Hal is bringing a guest, only Hal is emailed, and the reminder mentions the guest.

**Client:** Fine.

**Example 14.** **An over-full trip.** A walk has 12 people going and the organiser reduces it to 10 places, so all 12 keep their place and nobody is emailed. Ivy then signs up and goes on the waiting list. When one person drops out, leaving 11 going, Ivy stays waiting; Ivy moves up only once fewer than 10 are going.

**Client:** Fine.

**Example 15.** **Removing a member who has bookings.** On Friday an organiser removes Carol from the club, and Carol had a place plus a guest on Saturday's full walk. Both places come free, everyone waiting is emailed to accept, and the trip's contacts are told two places opened. Carol and the guest are sent nothing, and past walks still show Carol.

**Client:** Fine.

**Example 16.** **First day: the first organiser.** You start the service with sam@club.example as the first organiser, and it knows no name or phone number for that person. Until an organiser fills them in, lists and the history show the name as "sam@club.example" with a blank phone number. Members on the same trip would see "sam@club.example" in the going list.

**Client:** Fine.

**Example 17.** **First day: no club contact yet.** You haven't filled in the club contact address, and Sam asks for a login link. The email is still sent, with no reply address on it, and the server's own log warns that the club contact is missing.

**Client:** Fine.

**Example 18.** **A mistake in the settings.** Someone types "Europe/Londn" as the time zone, or "two" as the reminder days, and restarts the service. It does not start, and it says on screen which setting is wrong. It does not quietly carry on with the standard value, so no reminders go out at the wrong time.

**Client:** Fine.

**Example 19.** **Mail down until after it matters.** The mail service is down on Friday, so Dev's email offering a free place can't be sent, and it is retried. By the time mail is working Ed has taken the place, but Dev still receives the original offer and is told it has gone if Dev tries to accept. The one exception is reminders: a reminder is dropped if the walk has started or been cancelled, or the person has dropped out.

**Client:** Fine.

**Example 20.** **Organiser corrects an email address.** Joan's address was typed wrongly, and an organiser changes it. Login links sent to the old address stop working and any login made with them is ended. Joan's bookings stay, later emails go to the new address, and earlier emails such as a reminder are not sent again.

**Client:** Fine.

**Example 21.** **Cancelling a trip.** An organiser cancels Saturday's walk, which has 10 places taken, including one guest, and 3 people waiting. The 9 members going and the 3 waiting each get one email saying it is cancelled, and no reminder follows. The walk stays in the list marked cancelled, organisers can still see who was on it, and pressing cancel again sends nothing.

**Client:** Fine.

**Example 22.** **Clicking sign-up twice.** Kim signs up for a walk, then presses the button again. Kim is shown the same answer, "going", takes only one place and gets only one confirmation email.

**Client:** Fine.

**Example 23.** **Dropping out twice.** Kim drops out of a walk and then presses drop out again. The second press succeeds and shows that Kim is not on the trip. No second email is sent, nobody else moves up and nothing more is added to the history.

**Client:** Fine.

**Example 24.** **Position in the queue with a pair ahead.** Tom and a guest are first on the waiting list, and Lena then joins it. Lena is told "position 2", because each booking counts as one place in the queue even when it includes a guest. The walk's count of places taken does not include anyone waiting.

**Client:** Fine.

**Example 25.** **Two changes saved together.** An organiser changes a walk's title and start time in one go. Each person going or waiting gets one email listing both the old and new title and the old and new time, not two emails.

**Client:** Fine.

**Example 26.** **Moving a trip into the past.** An organiser mistypes the year when moving next month's walk, giving a date that has already passed. The change is refused with a message saying the start must be in the future. Nothing changes and nobody is emailed.

**Client:** Fine.

**Example 27.** **Clocks changing.** A walk is set for 09:00 UK time on Sunday 28 March 2027, the morning the clocks go forward. The email about it says 09:00, and the reminder goes at 09:00 on Friday 26 March, still on winter time.

**Client:** Fine.

**Example 28.** **Contacts and who can be one.** An organiser tries to make Kim, an ordinary member, a contact for a walk, and it is refused. Changing the contacts to other organisers is saved and recorded in the history, and nobody is emailed about it. Replies to emails sent from then on go to the new contacts.

**Client:** Fine.

**Example 29.** **No contacts left for a late drop-out.** The only contact for Saturday's walk has stopped being an organiser, and on Friday evening Carol drops out. The email telling organisers a place has come free goes to the club contact address instead, so someone can still ring round.

**Client:** Fine.
