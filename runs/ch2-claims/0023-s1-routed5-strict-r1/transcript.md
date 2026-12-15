# Questions put to the client, and the client's answers

**Q1.** Can a regular member see other members' claims (amounts, descriptions, who claimed) via GET /claims and GET /claims/{id}, or only their own, with treasurers seeing all? What should a member get for someone else's claim (403 or 404)?

**A.** Only their own. Treasurers see all of them. What people spend, and what they get turned down for, is their own business. For someone else's claim a member gets exactly the same 404 and the same words as for a claim that doesn't exist, because the numbers run in order and anything else would give away that someone claimed.

**Q2.** Which claim status changes are allowed? E.g. submitted→approved/rejected and approved→paid only. Can a treasurer change their mind (approve then reject, reject then approve, approve twice, undo an approval before payment), or re-open a rejected claim? Can /paid be called on a submitted or rejected claim? What status code should an invalid change return (e.g. 409)?

**A.** A treasurer can still reject an approved claim, with a reason, right up until it's paid. Once it's paid it's final, because the money has gone and the service can't get it back. A rejected claim isn't re-opened by the treasurer: the member corrects it and sends it again with `POST /claims/{id}/resubmit`, and it keeps its number. The other changes and the status code I haven't thought about. Your call.

**Q3.** May a treasurer approve, reject or mark paid their own claim, or must another treasurer do it? What happens when there is only one treasurer?

**A.** A treasurer can't approve their own claim. Another treasurer has to. The treasurer buys more than anyone, and it mustn't look as if they pay themselves. Rejecting or paying their own, and the case of a single treasurer, I haven't thought about. Your call.

**Q4.** What should happen to a deleted member's claims that are still submitted or approved but unpaid: keep them and still processable/payable, auto-reject or cancel them, or something else?

**A.** Keep them. They can still be approved and paid, and the mails still go to that person's address. They've left the group, but the group still owes them the money.

**Q5.** When a member is deleted (DELETE /members/{id}), should their open sessions and unused login links stop working immediately (401), and should they be blocked from logging in again?

**A.** A removed member can't log in any more or send new claims. The claims they already have stay, though.

**Q6.** How long should a login link stay valid, and is it single-use? What should happen on a second use or after expiry (e.g. 4xx)?

**A.** Thirty minutes, and once only. This is about money, and half an hour is enough to find the email. The exact error code I haven't thought about. Your call.

**Q7.** How long should a session last before it expires (401)? Is it a fixed time from login or does it expire after inactivity?

**A.** A treasurer's session lasts 8 hours, because they may be on the shared laptop in the hall. A member's lasts 30 days, so they don't have to log in on their own phone every time. `POST /logout` ends a session at once. Fixed time against inactivity I haven't thought about. Your call.

**Q8.** Should /login/request always return 200 with no difference in response for unknown or deleted emails, sending mail only to known members, so membership is not revealed? Or should it return an error?

**A.** Tell them. An unknown address gets a 404 with a line telling them to ask the treasurer, and no mail goes. The membership list is pinned to the hall noticeboard, and a silent 'check your email' leaves people waiting for a mail that never comes.

**Q9.** Can there be more than one treasurer, and can a treasurer promote or demote another member (e.g. POST /members with "treasurer": true, or a separate endpoint to change the flag)? How should the role be handed over when the treasurer steps down?

**A.** Yes, there are two or three of us. How someone is made a treasurer or stops being one I haven't thought about. Your call.

**Q10.** Must the group always keep at least one treasurer? Should deleting or demoting the last treasurer be refused, and may a treasurer delete or demote themselves?

**A.** The last treasurer can't be removed, themselves included. With nobody to approve or add a treasurer, it would need the developer. With two, one can remove the other, and the one left then can't be removed. Demoting I haven't thought about.

**Q11.** What amounts are valid? Should zero, negative, non-numeric, missing values and more than two decimals (e.g. "12.505") be refused? Is there a minimum, and is there a maximum per claim (e.g. £500)? If there is a maximum, should a larger claim be refused with an error or accepted but flagged?

**A.** Nothing at zero or below. The largest single claim is £500.00, and anything bigger is refused, not flagged, because those go to a committee vote and are paid by invoice. That limit is the setting `largest_claim`. Words, a comma or a third decimal like 12.505 are refused, never rounded, but '£12.5' or ' 7 ' is fine and kept as 12.50 and 7.00.

**Q12.** Should a spent_on date in the future (compared with the clock) or one that is not a real date (e.g. 2027-02-30) be refused?

**A.** Yes, refuse a spend date in the future, and refuse a date that isn't a real date.

**Q13.** Is there a claim deadline, i.e. should a spent_on older than some limit (e.g. 90 days or 6 months before the current date) be refused?

**A.** Sixty days from the day the money was spent, counted in UK dates, and day 60 is still in time. Claims from last summer turn up after the accounts are closed. Make it the setting `claim_window_days`.

**Q14.** If TREASURER_EMAIL changes on a later start, should the new address also become a treasurer, should the old one lose the role, or does it only apply on the very first start? Is the treasurer email matched case-insensitively?

**A.** I haven't thought about that. Your call.

**Q15.** POST /members with an email that already exists (including different upper/lower case, or a previously deleted member): refuse with 409 or allow re-adding? Should emails be compared ignoring case? If a deleted member is re-added, should they get the same member id or a new one?

**A.** I haven't thought about that. Your call.

**Q16.** Should a reject call require a non-empty reason? Should the reason be shown on the claim and in the email to the member, and is there a maximum length?

**A.** Yes, no rejection without a reason, and a blank one doesn't count. The `rejected` mail carries the reason word for word, because a bare 'rejected' just makes the member phone. A maximum length I haven't thought about.

**Q17.** Is an empty or missing description refused, and is there a maximum length (e.g. 500 characters)?

**A.** An empty description is refused, and 140 characters is the most. That's the width of the column in the spreadsheet.

**Q18.** Does the 'timed work' in the contract imply something to build? E.g. should a claim left in 'submitted' too long trigger a reminder to the treasurer or be auto-rejected/expired, and after how many days? What emails should go out?

**A.** Treasurers get no mail when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing the claims waiting, and none on a day with nothing waiting. After the plant sale twenty claims come in an hour. Ask me about specifics.

**Q19.** Should an approved claim that has not been paid for a long time trigger a reminder to the treasurer or member, or expire automatically, and after how many days?

**A.** Ten days after it was approved and still not paid, each treasurer gets one mail of kind `overdue` naming the claim, once per claim. The member isn't sent it. Approving feels like finishing, the transfer gets forgotten, and the member is too polite to ask.

**Q20.** Should login requests be rate limited per email or address (e.g. 5 per hour, or one per minute)? What should happen once the limit is hit: an error, or silently no email?

**A.** I haven't thought about that. Your call.

**Q21.** Should a new login request invalidate earlier unused links (and sessions), or can several be valid at once?

**A.** Only the newest link works. Asking for a new one ends that person's older unused links, because people ask three times and then click the oldest mail.

**Q22.** Should claims carry an audit trail and timestamps (who approved/rejected/paid and when, created_at, approved_at, paid_at, reject reason), exposed on the claim to the treasurer?

**A.** Yes. The claim carries its `history`: each step with when it happened, who took it and what it was. The examiner asks who approved what and when every year.

**Q23.** After a member is deleted, should their past claims stay visible (for the accounts), and should they still get emails about them (e.g. a 'paid' email for an approved claim)?

**A.** Yes, they stay, and they can still be approved and paid. The mails still go to that person's address. The group still owes them the money.

**Q24.** Can a member withdraw or edit their own claim while it is still submitted, or are claims never editable?

**A.** They can withdraw their own claim while it's still `submitted` with `POST /claims/{id}/withdraw`, and after that nothing more can happen to it. It saves the treasurer a rejection. Editing a claim that's still submitted I haven't thought about.

**Q25.** Should the same member be blocked from submitting a duplicate claim (same amount, description and date), or are such claims accepted as separate claims?

**A.** Refused. Same member, same amount, same spend date and same description, while the first isn't rejected or withdrawn, gets a 409 with `duplicate_of` naming the first claim. Paying twice is the mistake that's hard to undo.

**Q26.** What should happen when two treasurer actions arrive at the same moment on the same claim (e.g. approve and reject)? Should the first win and the second get a 4xx?

**A.** I haven't thought about that. Your call.

**Q27.** What should a non-treasurer calling a treasurer-only endpoint get (403 assumed), and what should a claim id that does not exist get (404 assumed)?

**A.** I haven't thought about that. Your call.

**Q28.** Is there a limit on how much one member can claim per month or year (or in total awaiting payment)? What happens when they hit it?

**A.** I haven't thought about that. Your call.

**Q29.** Is there a limit on how many claims one member can have in 'submitted' status at once, and what happens when it is reached?

**A.** I haven't thought about that. Your call.

**Q30.** Is there a group-wide budget or cap (per month or year) on total approved/paid claims? What should happen when approving a claim would exceed it?

**A.** I haven't thought about that. Your call.

**Q31.** Should claims over a certain value need a second treasurer's approval, i.e. is there a limit on what a treasurer can approve alone?

**A.** Yes. Over £100.00 needs two different treasurers, the same as the bank mandate, and £100.00 exactly needs one. After the first approval it's still `submitted`, and the member is only told after the second. Make the limit the setting `second_approval_over`.

**Q32.** Should emails be kept minimal (no names, amounts or claim details), given that email is not a secure channel?

**A.** I haven't thought about that. Your call.

**Q33.** When a treasurer leaves or is removed, should the other treasurers or the group be notified by email, and if so, who?

**A.** I haven't thought about that. Your call.

**Q34.** Should GET /claims return everything with no limit, or should the list be capped or paged (e.g. 50 per page)?

**A.** I haven't thought about that. Your call.

**Q35.** If the clock file now.txt moves backwards, is missing, or has invalid content, what should happen (fall back to real time, or ignore the bad value)?

**A.** I haven't thought about that. Your call.

**Q36.** Should the claim id be a number or a string?

**A.** A string: the year and a count, like `2027-001`, starting again each calendar year and never used twice. It matches the numbers on the paper forms in my folder.

**Q37.** Is there a cap on the number of members (the group has about 80), and should adding beyond it be refused?

**A.** I haven't thought about that. Your call.

**Q38.** A treasurer's own claim over £100.00 needs two different approvers, and the claimant can't be one of them. With only one or two treasurers it can never be approved. Should it be refused on submission, stay stuck until another treasurer exists, or may a single other treasurer approve it alone? May a treasurer reject or pay their own claim, or must another treasurer do that?

**A.** On a treasurer's own claim over £100.00, both approvals have to come from other treasurers. A single other treasurer can't approve it alone. Whether it's refused when it's sent in or waits until there's another treasurer, I haven't thought about, and the same goes for a treasurer rejecting or paying their own claim. Your call.

**Q39.** When a rejected claim is resubmitted, which fields can the member change (amount, description, spent_on)? Is it checked again against the £500.00 limit, the future-date rule, the duplicate rule and the 60-day window (counted from the original spend date, as of the resubmit day)? Does it need fresh approvals from scratch?

**A.** The member may change `amount`, `description`, `spent_on`, `receipt`, `category` or `miles` with `POST /claims/{id}/resubmit`, and whatever they don't send stays as it was. The 60 days aren't counted again, and sending a rejected claim again isn't a duplicate. Earlier approvals don't carry over, so it needs its approvals from scratch. Whether the £500.00 limit and the future-date rule are checked again I haven't thought about. Your call.

**Q40.** When a treasurer rejects a claim after one or both approvals, do earlier approvals and the claim history reset? Can a treasurer reject at any time before payment, even after approving? Should the same treasurer approving twice be refused (4xx), and can a treasurer who rejected a claim approve it again after resubmission?

**A.** Yes, a treasurer can reject an approved claim, with a reason, any time until it's paid. Once paid it's final, because the money has gone. The `history` keeps every step, but earlier approvals don't count again after a resubmit. The same treasurer approving twice changes nothing, though I haven't thought about whether that's an error code. A treasurer who rejected it approving after resubmission I haven't thought about either. Your call.

**Q41.** If a treasurer who gave the first of two approvals on a claim over £100.00 is later demoted or deleted, does that approval still count, or must two currently serving treasurers approve?

**A.** I haven't thought about that. Your call.

**Q42.** Should /paid return 409 for a claim that is still only submitted, or for a claim over £100.00 with only one approval?

**A.** I haven't thought about that. Your call.

**Q43.** For the 10-day overdue reminder: does the clock start when the claim becomes approved (for a claim over £100.00, the second approval), is it exactly 10×24 hours, and is it cancelled if the claim is rejected or paid first?

**A.** The ten days run from the approval that made it `approved`, so on a claim over £100.00 that's the second one. It's ten days, and if the claim is rejected or paid first, no `overdue` mail goes.

**Q44.** Do the 60-day window and the future-date check use UK calendar dates (Europe/London, BST/GMT), with the window ending at the end of UK day 60 after spent_on? Is the window checked only at submission, or also at approval time (for example submitted on day 59, approved on day 70)?

**A.** Yes, UK dates, summer and winter, and day 60 is still in time. That's the setting `claim_window_days`. Checking it again at approval time I haven't thought about. Your call.

**Q45.** How is a member made a treasurer or stopped being one? Should POST /members with "treasurer": true create a treasurer, and should there be a separate promote/demote endpoint? Is stepping down a demotion (they stay a member and can still claim) rather than a deletion? May a treasurer demote themselves while another remains, and should the last treasurer be impossible to demote or delete?

**A.** The last treasurer can't be removed, because then nobody could approve or add one. How someone is made a treasurer or stops being one, and demoting, I haven't thought about. Your call.

**Q46.** What should the 18:00 digest list: only submitted claims (including those with one of two approvals), claims still needing approval from that particular treasurer, and/or approved-but-unpaid claims? Should a treasurer's own claims appear, should waiting claims be listed again every day, and do digest and overdue mails go to whoever holds the treasurer role at that moment (new ones included, removed ones excluded)?

**A.** The `digest` lists the claims still waiting for approval, each with its number and description. A claim over £100.00 that has only one approval is still waiting, so it's listed. Own claims, repeats and who exactly receives it I haven't thought about. Your call.

**Q47.** If the clock jumps past 18:00 (or several days at once), or the server starts after 18:00 with no digest sent that day, should it send one digest per missed day, only one for the current day, or wait for the next 18:00? What should happen if the clock file is missing (real UTC time?) or moves backwards?

**A.** I haven't thought about that. Your call.

**Q48.** How are the settings `largest_claim`, `claim_window_days` and `second_approval_over` supplied: upper-case environment variables, a file in DATA_DIR, or constants in the code? And in what format (for example `500.00`)?

**A.** They're settings a treasurer can change without a developer, through `GET /settings` and `PUT /settings`, because the committee votes on them at the annual meeting. A change applies at once and is kept. Money values are strings like `"500.00"`, and `claim_window_days` is a whole number.

**Q49.** When a member is deleted or removed: can they still withdraw a submitted claim or resubmit a rejected one? If it is a treasurer with open claims, do those claims stay approvable and payable by the other treasurers, with mails still going to their address? If the same email is re-added, do they get their old member id back or a new one?

**A.** A removed member can't log in or send new claims, but their claims stay. That goes for a treasurer's too: the others can still approve and pay them, and the mails go to that person's address. The group still owes them the money. The member id on re-adding I haven't thought about. Your call.

**Q50.** When a treasurer is removed or demoted, should their open sessions end immediately (401), and should a demoted treasurer lose treasurer powers at once even inside a running 8-hour session? Is session and login-link expiry measured from creation time on the now.txt clock, and does a member who becomes a treasurer later keep their original session length?

**A.** I haven't thought about that. Your call.

**Q51.** If TREASURER_EMAIL is changed on a later start, should the new address also become a treasurer while the old one keeps the role (only the first start counts, handover done through the members calls)?

**A.** I haven't thought about that. Your call.

**Q52.** Should the remaining treasurers get an email (kind of my choosing) when a treasurer is added, demoted or removed, so a role change is never silent?

**A.** I haven't thought about that. Your call.
