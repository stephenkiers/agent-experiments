# Questions put to the client, and the client's answers

**Q1.** May a treasurer approve or turn down their own claim, or must a different treasurer do it?

**A.** A different treasurer has to approve it. The treasurer buys more than anyone, and it must not look as if they pay themselves.

**Q2.** If treasurers may not decide their own claims, what should happen when there is only one treasurer: does the claim wait until a second one is added, or is an exception allowed?

**A.** I haven't thought about that. Your call.

**Q3.** Who should be able to see a claim: only the member who made it and the treasurers, or every member? Does the same apply to the reason for turning a claim down?

**A.** Only the member who made it, and the treasurers. The same goes for the reason it was turned down, because what people spend and what they get turned down for is their own business.

**Q4.** Is there a largest or smallest amount for a single claim? If so, what is it, and is a claim for exactly that amount allowed?

**A.** The largest is £500.00, and exactly £500.00 is allowed. Call the setting `largest_claim`. Anything bigger goes to a committee vote and is paid by invoice. Nothing at zero or below, of course.

**Q5.** Do claims above a certain amount need a second treasurer to approve them? If so, what amount, does a claim for exactly that amount need it, and what happens if there are not two treasurers free to decide?

**A.** Yes. Anything over £100.00 needs two different treasurers, and exactly £100.00 needs only one. It's the same as the bank mandate, two signatures over £100. Call the setting `second_approval_over`. As for there not being two treasurers free, I haven't thought about that. Your call.

**Q6.** Is there a deadline for claiming after the money was spent (for example, within 90 days of the spent date)? If so, how long is it, and is the last day itself still allowed?

**A.** Sixty days from the day the money was spent, counted in UK dates, and day 60 is still in time. Claims from last summer turn up after the accounts are closed. Call the setting `claim_window_days`.

**Q7.** If a claim misses the deadline or goes over a limit, should it be refused outright, or accepted and flagged so that a treasurer can allow it as a special case?

**A.** Refused outright, with a reason that tells them what to do next.

**Q8.** Is there a limit on how much one member can claim in total over a period (for example per month or per year)? If so, how much, which claims count towards it (all sent in, or only approved and paid), and does the spent date or the date sent in decide the period?

**A.** I haven't thought about that. Your call.

**Q9.** When a member is removed, what should happen to their claims that are still waiting or approved but unpaid: can they still be decided and paid, or should they be cancelled?

**A.** Their claims stay, and they can still be approved and paid. They left the group, but the group still owes them the money.

**Q10.** When a member is removed, should they be locked out immediately, including anywhere they are already logged in and any login links they have not used yet?

**A.** A removed member can't log in or send new claims. Past that, I haven't thought about it. Your call.

**Q11.** Are approvals, rejections and payments final, or should a treasurer be able to undo a mistake, and if so should the claimant be told?

**A.** An approved claim can still be rejected, with a reason, until it's paid, and the member gets the rejection mail. Once it's paid it's final. The money has left, and the service can't get it back.

**Q12.** Can a member change or withdraw a claim after sending it in, and if so, up to what point (for example until it is decided)?

**A.** They can withdraw their own claim while it's still submitted, with `POST /claims/{id}/withdraw`. After that it's `withdrawn` and nothing more can happen to it. They can't change it in the meantime. Correcting a claim is only for one that's been rejected.

**Q13.** May a treasurer mark their own claim as paid once someone else has approved it, or must another treasurer do that too?

**A.** I haven't thought about that. Your call.

**Q14.** For a claim from someone else, may the same treasurer both approve it and mark it paid, or do you want two different people involved?

**A.** I haven't thought about that. Your call.

**Q15.** Can a treasurer approve only part of a claim (say £30 of £50), or is it always the full amount or nothing?

**A.** I haven't thought about that. Your call.

**Q16.** Must a treasurer always give a reason when turning a claim down, and should the email to the member include that reason word for word?

**A.** Yes, always, and a blank reason doesn't count. The rejection mail carries it word for word. A bare "rejected" makes the member phone.

**Q17.** Do all treasurers have equal powers, including adding and removing other treasurers, or should there be one main treasurer or other restrictions?

**A.** I haven't thought about that. Your call.

**Q18.** Must there always be at least one treasurer, so that the system refuses to remove the last one?

**A.** Yes, the last treasurer can't be removed. With nobody left, nobody can approve or add one, and it would need the developer.

**Q19.** Can any treasurer make a new or existing member a treasurer, and can a treasurer go back to being an ordinary member while keeping their claims?

**A.** I haven't thought about that. Your call.

**Q20.** Does the group have an overall budget that claims come out of? If so, how much is it, for what period, and should approval be blocked or just flagged when it would be exceeded?

**A.** I haven't thought about that. Your call.

**Q21.** When does your financial year start, and must spending from one year be claimed by a cut-off date after the year ends?

**A.** Our year runs 1 April to 31 March. That's what the constitution says. I haven't thought about a year-end cut-off beyond that. Your call.

**Q22.** When a claim is sent in, should treasurers get an email straight away, a regular summary, or nothing, and if they are emailed, should it go to all of them or only some?

**A.** No mail when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time listing the claims waiting, and none on a day with nothing waiting. Call its kind `digest`. After the plant sale twenty claims come in an hour.

**Q23.** Should treasurers be reminded about claims that have waited too long for a decision, or that are approved but not marked paid? If so, after how many days, and should the reminder repeat?

**A.** When a claim has been approved for 10 days and still isn't paid, each treasurer gets one mail of kind `overdue` naming it. It goes once per claim, and not to the member. Approving feels like finishing, and then the transfer gets forgotten. About claims waiting for a decision, I haven't thought about reminders. Your call.

**Q24.** Do you need a permanent record of who approved, turned down or paid each claim and when, and who should be able to see it: treasurers only, or the claimant too?

**A.** Yes. Each claim carries its `history`: every step with when, who and what. The examiner asks this every year. It's part of the claim, so whoever can see the claim can see it.

**Q25.** How long should claims and the personal details of removed members be kept, and should anything be erased automatically after that?

**A.** I haven't thought about that. Your call.

**Q26.** How long should an emailed login link work before it expires (for example 15 minutes or an hour), and should it work only once?

**A.** Thirty minutes, and once only. This is about money, and half an hour is enough to find the email.

**Q27.** If someone asks for a second login link before using the first, should the first one stop working, or should both work until they expire?

**A.** Only the newest one works. Asking again ends the older unused ones. People ask three times and then click the oldest mail.

**Q28.** How long should someone stay logged in before needing a new link, and should that run from when they logged in or from when they last used the service?

**A.** A treasurer stays logged in for 8 hours, because of the shared laptop in the hall. A member stays logged in for 30 days on their own phone. `POST /logout` ends a session at once. Whether that runs from login or from last use, I haven't thought about. Your call.

**Q29.** If someone asks for a login link with an email that is not a member's, should we send nothing and give the same reply as usual, so that outsiders cannot find out who is a member, or send that address a note saying it is not registered?

**A.** Tell them it isn't on the list, with a 404 and a line saying to ask the treasurer, and send no mail. The membership list is pinned on the hall noticeboard anyway, and a silent reply leaves people waiting for a mail that never comes.

**Q30.** If someone sends in what looks like the same claim twice (same amount, date and description), should the second be refused, or accepted with a warning for the treasurer to judge?

**A.** Refused, and the refusal names the first claim: a 409 with `duplicate_of` holding its number. That only applies while the first claim isn't rejected or withdrawn. Paying twice is the mistake that's hard to undo.

**Q31.** If a claim is turned down and the member disagrees or wants to correct it, can they send it in again, and does the original deadline still apply?

**A.** Yes, they can correct it and send it again with `POST /claims/{id}/resubmit`, and it keeps its number. The 60 days aren't counted again. One number per purchase keeps the books readable.

**Q32.** Should someone who has been removed still get emails about their remaining claims being approved, turned down or paid?

**A.** Yes, the mails still go to their address. We still owe them the money.

**Q33.** Which details should appear in emails to members (amount, description, date spent, claim number, rejection reason), or should they only say that something has changed, in case someone else can read the inbox?

**A.** Each mail should say which claim it's about: the claim number and the amount, written like £37.25, in the subject. "Your claim was approved" three times over tells nobody anything.

**Q34.** Are claims always in pounds, with anything bought in another currency converted by the member before they send it in?

**A.** I haven't thought about that. Your call.

**Q35.** Can a claim have a spent date in the future, for example for a pre-order, and should 'today' and deadlines follow UK local time?

**A.** No, a spent date in the future is refused. Days are counted in UK dates.

**Q36.** When a treasurer marks a claim paid, is the payment date always that moment, or do they need to enter an earlier date when the money actually went out?

**A.** They may give the date it was paid, and without one it's today. They must give the bank reference, though. Without it nobody can match the claim to the statement.

**Q37.** If someone who was removed is added again with the same email, should they get their old claims and history back, or start as a new member?

**A.** I haven't thought about that. Your call.

**Q38.** If the only treasurer becomes unreachable, who should be able to appoint a new one: is it acceptable that whoever runs the server does this by changing the treasurer email in its settings?

**A.** I haven't thought about that. Your call.

**Q39.** Should there be a limit on how often someone can ask for a login link, for example no more than 5 an hour, to prevent their inbox being flooded?

**A.** I haven't thought about that. Your call.

**Q40.** Should emails go out the moment something happens at any hour, or should any of them be held to a certain time of day or grouped into one summary?

**A.** Treasurers get one list a day at 18:00 rather than a mail per claim. That's when they sit down to it anyway. Ask me about specifics.

**Q41.** When a rejected claim is corrected and sent again, what may the member change (amount, description, date spent), do the £500 limit and the duplicate check apply again to the new version, and does it always need fresh approval from the start (both treasurers again if over £100), with any earlier approval no longer counting?

**A.** They may change the amount, description, spent date, receipt, category or miles, and anything they don't send stays as it was. It always starts again from the beginning: earlier approvals don't count, so over £100 it needs two treasurers again. Resending a rejected claim isn't a duplicate of itself. Whether the £500 limit and the duplicate check against their other claims apply again, I haven't thought about. Your call.

**Q42.** For a claim over £100, is one treasurer enough to turn it down, even after one or two treasurers have already approved it?

**A.** An approved claim can still be turned down, with a reason, right up until it's paid. Approvals by mistake happen, but once the money has left it's final.

**Q43.** If a treasurer gives the first approval on a claim over £100 and then steps down or is removed before the second, does their approval still count, or must two current treasurers approve it?

**A.** I haven't thought about that. Your call.

**Q44.** For a claim over £100, what happens for the member after only the first approval: does it stay 'submitted' with no email until the second approval, or are they told, and can they still withdraw it at that point?

**A.** It stays `submitted` and the member isn't told anything until the second approval. Since it's still submitted, they can still withdraw it.

**Q45.** Is there a time limit on correcting and resending a rejected claim (for example 30 days after the rejection, or before that year's accounts close), and if the date spent is changed, is the 60-day rule checked against the day the claim was first sent in or the day it is resent?

**A.** I haven't thought about a time limit on resending. Your call. The 60 days aren't counted again when it's resent.

**Q46.** Does the duplicate check compare only a member's own claims, or also claims from other members (for example, a couple both claiming the same receipt)? If it covers other members, may the refusal reveal the other person's claim number?

**A.** Only the member's own claims. The same claim from another member is taken, so the refusal never has to show anyone else's claim.

**Q47.** How many treasurers do you have now and expect to have, given that a treasurer's own claim over £100 needs two others to approve it? If there aren't enough other treasurers to decide a claim, should the treasurers be emailed that it is stuck?

**A.** Two or three of us, and one does most of the work. Whether to mail the treasurers that a claim is stuck, I haven't thought about. Your call.

**Q48.** Must a member confirm they have a receipt, or give a receipt number, when they claim? Or do treasurers check receipts outside this service?

**A.** A claim of £10.00 or more must say where its receipt is, in a short text field called `receipt`, like "paper, in the green tin". Under £10.00 nobody is asked, because nobody keeps the receipt for a ball of twine. The service doesn't hold pictures; we check receipts ourselves.

**Q49.** May one bank reference be used for several claims, for example when one transfer covers three claims from the same member, or should a reference that has already been used be refused?

**A.** I haven't thought about that. Your call.

**Q50.** When a treasurer records a payment, should we refuse a paid date in the future or one before the claim was approved (or might you sometimes pay first and approve afterwards)? And may a wrong bank reference or date be corrected later, with the change shown in the history?

**A.** I haven't thought about that. Your call.

**Q51.** If a setting such as the £500 limit, the £100 second-approval level or the 60 days is changed later, do claims already sent in keep the old rules or follow the new ones?

**A.** A change applies at once, because the committee votes on these at the annual meeting. The £100 second-approval level is checked when the approval is given, against the setting as it is then.

**Q52.** If a member's email address changes, who may update it: the member, any treasurer, or both? And should the old address get a notice, since whoever controls the email can log in?

**A.** I haven't thought about that. Your call.

**Q53.** Does the yearly examiner need their own read-only login to see all claims and their history, or will a treasurer show them what they need?

**A.** Yes, they need their own login. The examiner is a third kind of person who can read every claim and change nothing; add them as a member with `"examiner": true`. Today that job means printing everything.

**Q54.** Should each treasurer's daily 18:00 list leave out claims they cannot act on (their own, and those over £100 they have already approved), with no mail if nothing else is waiting? And should it contain only claims waiting for a decision, or also approved claims waiting to be paid?

**A.** A claim over £100 with one approval is still waiting, so it's on the list. Whether to leave out a treasurer's own claims, or add approved claims waiting to be paid, I haven't thought about. Your call.

**Q55.** For the overdue mail, are the 10 days counted as exactly 240 hours from the final approval or in UK calendar dates (and if dates, at what time should it go out)? If a claim is later rejected, corrected and approved again, do the 10 days start afresh and may a second overdue mail be sent, or is it strictly one per claim ever?

**A.** The 10 days run from the approval that made the claim `approved`, and it's one `overdue` mail per claim, full stop. Whether that's counted in hours or in calendar dates, I haven't thought about. Your call.
