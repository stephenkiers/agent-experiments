# Questions put to the client, and the client's answers

**Q1.** Should a member see only their own claims in GET /claims and GET /claims/{id}, or can all members see every claim (names, amounts, descriptions)? Treasurers presumably see all.

**A.** A member sees only their own claims. Treasurers see all of them. What people spend, and what they get turned down for, is their own business.

**Q2.** Can a treasurer approve, reject or pay their own claim, or must another treasurer decide it? Is this rule likely to change?

**A.** A treasurer cannot approve their own claim; another treasurer has to. The treasurer buys more than anyone, and it must not look as if they pay themselves. I haven't thought about rejecting or paying their own, or whether the rule will change. Your call.

**Q3.** Which status transitions are allowed? For example, submitted to approved or rejected, and approved to paid. Should /paid work only on approved claims? Should approving or rejecting an already-decided claim, or repeating an action, be refused with an error? Can a treasurer reverse a decision, or are approved, rejected and paid final?

**A.** An approved claim can still be rejected, with a reason, right up until it's paid. Mistaken approvals happen. A paid claim is final, because once the money has left we can't get it back. A rejected claim isn't quite final either: the member can correct it and send it again. The rest I haven't thought about. Your call.

**Q4.** Can a member edit or withdraw a claim after submitting it, and until when? Or can only the treasurer act on it?

**A.** A member can withdraw their own claim while it's still `submitted`, with `POST /claims/{id}/withdraw`. It then shows as `withdrawn` and nothing more can happen to it. That saves the treasurer a rejection. They don't edit it otherwise. A rejected claim can be corrected and sent again with `POST /claims/{id}/resubmit`, and it keeps its number.

**Q5.** Should a rejection reason be required, shown to the member in the rejection email and on the claim, and hidden from other members?

**A.** Yes, a claim can't be rejected without a reason, and a blank one doesn't count. The `rejected` mail carries the reason word for word. A bare 'rejected' just makes the member phone.

**Q6.** When a member is deleted, what happens to their open and past claims (kept, cancelled or hidden, and still payable)? Should their sessions and unused login links stop working immediately?

**A.** Their claims stay. They can still be approved and paid, and the mails still go to that person's old address, because we still owe them the money. They can't log in or send new claims once removed.

**Q7.** Can a treasurer make other members treasurers or remove treasurer status? Should the last treasurer be protected from removal or demotion?

**A.** The last treasurer cannot be removed. With no treasurer nobody could approve anything or add another one, and it would need you. I haven't thought about who can make or unmake treasurers. Your call.

**Q8.** How long should a login link stay valid, and should it be single-use? Might this change, for example longer sessions on phones?

**A.** Thirty minutes, and once only. This is about money, and half an hour is enough to find the email.

**Q9.** How long should a session last before the member must log in again? Should it expire at a fixed time from login or after inactivity?

**A.** A treasurer's session lasts 8 hours and a member's lasts 30 days. `POST /logout` ends one at once. A treasurer may be on the shared laptop in the hall, and a member on their own phone shouldn't have to keep logging in. Fixed time against inactivity I haven't thought about. Your call.

**Q10.** If someone requests a login link for an email that is not a member (or a deleted member), should the response reveal that, or look the same as for a member (200, no email sent)?

**A.** Tell them. Give a 404 with a line telling them to ask the treasurer, and send no mail. The membership list is pinned on the hall noticeboard, and a silent 'check your email' leaves people waiting for a mail that never comes.

**Q11.** Is there a maximum claim amount, or an amount above which something extra (such as a second approver) is needed?

**A.** The largest single claim is £500.00, the setting `largest_claim`; anything bigger goes to a committee vote and is paid by invoice. Over £100.00 needs two different treasurers to approve, the setting `second_approval_over`. It's the same as the bank mandate, and £100.00 exactly needs one.

**Q12.** Should amounts be validated: greater than zero, at most two decimal places, with a clear error for values like '12.505' or '-5'?

**A.** Zero or less is refused. Take amounts the way people write them: a leading £, no decimals or one, spaces around. Show them back as `12.50`. A third decimal or a comma is refused, never rounded. Rounding someone's money without telling them is how a treasurer loses trust.

**Q13.** How old can the spent_on date be (for example no more than 3 or 6 months), and should future dates be refused?

**A.** Within 60 days of the day the money was spent, and day 60 is still in time. Future dates are refused. Claims from last summer turn up after the accounts are closed. Call the setting `claim_window_days`.

**Q14.** Should a claim require or allow a receipt or proof of purchase, even just a link, note or reference, or is the description enough?

**A.** A claim of £10.00 or more must say where its receipt is, as a short text field `receipt`, like 'paper, in the green tin'. Under £10.00 nothing is asked. Nobody keeps the receipt for a ball of twine.

**Q15.** Which claim rules are likely to change (spending limit, receipt requirement, second approver, claim deadline after the spend date)? If none yet, I'll keep them as simple rules in a single place.

**A.** The money limits and day counts will change; the committee votes on them at the annual meeting. A treasurer should be able to change them without a developer, through `GET /settings` and `PUT /settings`: `receipt_from`, `second_approval_over`, `claim_window_days`, `largest_claim`, `mileage_rate`. A change applies at once and is kept.

**Q16.** Should the treasurer be emailed when a new claim is submitted, and should members get a confirmation email on submission? Should any other events send emails?

**A.** No mail to treasurers when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing what's waiting, and nothing on a day with nothing waiting. After the plant sale twenty claims come in an hour. The member is mailed when their claim is approved, rejected or paid. A confirmation on submission I haven't thought about.

**Q17.** Should the server record who approved, rejected or paid each claim and when (audit trail), and include this in the claim JSON?

**A.** Yes. The claim carries its `history`: each step with `at`, `by` and `what`. The examiner asks this every year.

**Q18.** Should GET /claims support filtering (by status, member or date) or paging, so treasurers can see what needs approval or payment?

**A.** Yes, by status: `GET /claims?status=approved` gives just those. Every list is oldest first, because claims are paid in the order they came in. Filtering by member or date, or paging, I haven't thought about. Your call.

**Q19.** Should likely duplicate claims (same member, amount, date and description, or an accidental double submit) be blocked, flagged or accepted?

**A.** Refused. Same member, amount, spend date and description, while the first isn't rejected or withdrawn, gets a 409 with `duplicate_of` naming the first claim. Paying twice is the mistake that's hard to undo.

**Q20.** Should login requests and failed token attempts be rate-limited (for example 5 per email per hour), and what limits are acceptable?

**A.** I haven't thought about that. Your call.

**Q21.** Should the treasurer be reminded by email about claims waiting for a decision, or approved but unpaid, and after how many days? Should members also get a reminder?

**A.** Claims waiting for a decision go in the treasurers' daily 18:00 digest. When a claim has been approved for 10 days and still isn't paid, each treasurer gets one mail of kind `overdue` naming it, once per claim. Approving feels like finishing, and the transfer gets forgotten. The member isn't sent it.

**Q22.** Should emails be treated as case-insensitive for login, and should POST /members with an existing email be refused with a 4xx (409)?

**A.** I haven't thought about that. Your call.

**Q23.** Should the approval, rejection and paid emails show the claim amount and description, and should the paid email include how it was paid or a reference?

**A.** The subject has the claim's number and the amount written like `£37.25`. 'Your claim was approved' three times over tells nobody anything. The `paid` mail carries the bank reference. The description I haven't thought about.

**Q24.** Should the approval steps stay fixed (submitted, then approved or rejected, then paid), or might you add states later such as 'withdrawn', 'needs more info' or 'partially paid'?

**A.** `withdrawn` isn't for later. Members need it now, to withdraw their own submitted claim. Anything beyond that I haven't thought about.

**Q25.** Is storing data as JSON files or SQLite under DATA_DIR acceptable, given the small volume (about 80 members, a few claims a month)? Must data survive a restart or a crash mid-write, and might the group later move to a real database?

**A.** Keep each claim as its own readable file, `DATA_DIR/claims/<number>.json`, updated on every change. Then the examiner or the next treasurer can open one claim without the program. Yes, it must survive a restart, and nothing should be lost if the server is stopped hard. A real database later I haven't thought about.

**Q26.** If an approve, reject or paid action succeeds but the email cannot be written (for example disk full), should the action still succeed and retry the email later, or should the whole action fail?

**A.** The action still succeeds. The mail waits and is tried again, at least once a minute, until it goes, and it goes once. Otherwise approvals fail when the mail is down and nobody knows which ones to redo.

**Q27.** Is it acceptable that login-link emails are stored as plain files in DATA_DIR/outbox, and should I restrict DATA_DIR permissions to the owner only?

**A.** I haven't thought about that. Your call.

**Q28.** Should payment record more detail now or later, such as a paid-at timestamp, who marked it paid, a bank reference, or a batch of claims paid together?

**A.** Now. The treasurer must give the bank `reference` when marking paid, and may give `paid_on`; without one it's today. Without the reference nobody can match a claim to the bank statement. Batches I haven't thought about.

**Q29.** What are the maximum lengths for the claim description and the rejection reason?

**A.** A description is at most 140 characters, the width of the column in the spreadsheet. The rejection reason I haven't thought about. Your call.

**Q30.** Is the currency always pounds, or might other currencies or amount formats be needed later?

**A.** Pounds and pence. Anything else I haven't thought about.

**Q31.** Should there be a way to change a member's email or name after creation?

**A.** I haven't thought about that. Your call.

**Q32.** Should members receive an email when they are added or removed?

**A.** I haven't thought about that. Your call.

**Q33.** Is email the only notification channel for the foreseeable future, or might SMS, chat or a weekly treasurer digest be added? Should members be able to opt out of emails?

**A.** How mail is sent will change, because we're moving to the web host's mail service next year. When `MAIL_COMMAND` is set, each mail goes to that command as JSON on its standard input instead of the outbox. Opting out I haven't thought about.

**Q34.** Should claims be refused or auto-expired if not decided or paid within a certain time, or is there any other scheduled work the server should do?

**A.** The scheduled work is the treasurers' daily digest at 18:00 UK time. Nothing expires on its own. That's not something I've thought about.

**Q35.** How long should data be kept (claims, outbox files, expired tokens and sessions)? Is cleanup of old tokens and sessions fine?

**A.** I haven't thought about that. Your call.

**Q36.** What is `mileage_rate` for? Can members claim mileage (e.g. send miles instead of an amount), and if so what fields does the claim take, what is the default rate per mile, how is the amount worked out and rounded from the rate, and does it count toward the £100.00 and £500.00 limits?

**A.** Yes, a member can claim mileage: send `miles`, a whole number, instead of `amount`, and the claim shows `miles` and the worked-out amount. It's paid at 45p a mile, the setting `mileage_rate` starting at "0.45", because that's the tax office's rate and nobody argues with it. A claim with both miles and an amount is refused, and so is half a mile. How it's rounded and whether it counts toward the £100 and £500 limits I haven't thought about. Your call.

**Q37.** For a claim over `second_approval_over` (£100.00), what status does it show after the first approval (still `submitted`, or something new)? Should the member be emailed after the first approval or only when fully approved? Can the same treasurer's second approval be refused with a clear error, and can a claim with only one approval be marked paid (I plan to refuse until all approvals are in)? If the claim is rejected after a first approval, or a treasurer undoes their approval, does the first approval stand, reset, or count again after resubmission?

**A.** After the first approval it stays `submitted`, and the first `POST /claims/{id}/approve` still answers 200. The member is told only after the second. The same treasurer approving again changes nothing. Whether that comes back as an error is your call. Paying a claim with only one approval I haven't thought about, and the same goes for undoing an approval. If it's rejected and sent again, earlier approvals don't carry over.

**Q38.** When a rejected claim is resubmitted, can the member change the amount, description, spent_on and receipt? Does it go through all the checks again (60-day window, £500 limit, duplicates, receipt), and is the window counted from the original spend date or the resubmission day? Does it return to `submitted` and need fresh approvals?

**A.** Yes. With `POST /claims/{id}/resubmit` they can change the amount, description, spent_on, receipt, category or miles, and whatever they don't send stays as it was. It goes back to `submitted` and needs fresh approvals. Earlier ones don't carry over. The 60 days aren't counted again, and sending a rejected claim again isn't a duplicate. Whether the other checks run again I haven't thought about. Your call.

**Q39.** Can a treasurer approve, reject or mark paid their own claim, or must another treasurer do so? (I propose they can do none of the three on their own claim.)

**A.** A treasurer can't approve their own claim. Another treasurer has to, so it doesn't look as if they pay themselves. Rejecting or paying their own I haven't thought about. Your call.

**Q40.** Who may make or remove treasurer status, and through which endpoints (POST /members with a treasurer flag, and a new PUT /members/{id} to change name, email or treasurer)? Can the last treasurer be demoted or removed? When a treasurer is removed or demoted, should their sessions end at once and should they stop receiving digest and overdue mails? For a removed member, should their old sessions and login links stop working, can their claims still be seen, and may re-adding their email restore the same member? If the first treasurer in TREASURER_EMAIL is removed or the variable changes on a later start, what happens (I propose it only creates the treasurer if no member with that email exists)?

**A.** The last treasurer can't be removed. With no treasurer nobody could approve anything or add another one. A removed member can't log in or send new claims, but their claims stay and can still be seen, approved and paid. Who makes or unmakes treasurers, demotion, re-adding an email and changes to `TREASURER_EMAIL` I haven't thought about. Your call.

**Q41.** Settings: who can view and change them (any treasurer)? What are the starting values (receipt_from £10.00, second_approval_over £100.00, claim_window_days 60, largest_claim £500.00, mileage_rate?)? Is PUT /settings partial, are amounts sent as strings like '100.00', and should invalid values (negative, non-numeric, `second_approval_over` above `largest_claim`) be refused? Should changes be recorded with who and when, and should claims already submitted be judged by the rules in force when they were submitted or by the new rules at the time of each action?

**A.** Treasurers change them with `PUT /settings`, which takes any of them, and a member's PUT is refused. The examiner can read them too. They start at receipt_from "10.00", second_approval_over "100.00", claim_window_days 60, largest_claim "500.00" and mileage_rate "0.45", with money as strings. A value that makes no sense is refused and nothing changes, and the approval limit is judged against the setting at the moment the approval is given. Recording who changed them, and the other rules' timing, I haven't thought about.

**Q42.** For the daily 18:00 digest, which claims count as waiting: only those awaiting a decision (including approved-once awaiting second approval), or also approved-but-unpaid ones? What should each line show (number, member name, amount, age/status)? Should a treasurer's own claims be left out of their own digest? If the server was down at 18:00 (or an overdue mail was due), should it send late on restart or skip, and must a mail already sent never be sent twice across restarts?

**A.** Waiting means waiting for a decision, and that includes a claim over £100 with one approval. Each line has the claim's number and description, kind `digest`. Leaving a treasurer's own claims out, sending late after downtime and repeats across restarts I haven't thought about. Your call.

**Q43.** Time handling: should the `claim_window_days` limit be measured against the server's current date (from now.txt) in UK or UTC time? Is 18:00 UK time meant to follow British Summer Time? If now.txt jumps backwards or is malformed or empty, should the server fall back to the last good time or the system clock, and keep running?

**A.** Days are counted in UK dates, and 18:00 is UK clock time, summer and winter. What to do if now.txt jumps backwards or is broken I haven't thought about. Your call.

**Q44.** When MAIL_COMMAND is set and the command fails, exits non-zero, is missing or hangs, should it be retried every minute like the outbox (and after how long is a hung command treated as failed, e.g. 30 seconds)? Should such a mail then never also be written to the outbox, should unsent mail survive a restart, and should login-link mails also go through the command?

**A.** A non-zero exit means the mail failed, so it waits and is tried again at least once a minute until it goes, once. When `MAIL_COMMAND` is set nothing goes to the outbox. Login mails go through the command too. Unsent mail is kept through a restart. How long before a hung command counts as failed I haven't thought about. Your call.

**Q45.** Should email addresses be matched case-insensitively (and with surrounding spaces ignored) for login and duplicate-member checks, with a duplicate POST /members refused with 409? (I propose yes.)

**A.** I haven't thought about that. Your call.

**Q46.** Should login requests and failed token attempts be rate-limited (I propose 5 link requests per email per hour and about 10 failed token tries per hour, answering 429), and is that acceptable for volunteers who mistype or can't find the email? What is the maximum length of a rejection reason (I propose 500 characters)?

**A.** Rate limits I haven't thought about. Your call. The length of a rejection reason I haven't thought about either. Your call.

**Q47.** What should a member see when they try something not allowed (opening someone else's claim, withdrawing an approved claim, claiming over £500)? I propose 404 for another member's claim, 409 for wrong-state actions, and 422 with a message naming the field for bad input. Is that fine?

**A.** Someone else's claim gets exactly the same 404, with the same words, as a claim that doesn't exist. Claim numbers run in order, and anything else gives that away. Every refusal has a `reason`, a plain sentence a member could be shown, and a `field` naming the input when one is at fault. The other status codes are your call.

**Q48.** What should be visible in the claim JSON: should members see their own rejection reason and `history` (including the names of treasurers who approved or rejected), and should treasurers see the `receipt` field and member name on claims in the list?

**A.** The claim carries its `history`, each step with `at`, `by` and `what`, and it shows its `receipt`. The examiner asks who approved what and when. Whether members see the treasurers' names in it I haven't thought about. Your call.

**Q49.** What should the `paid` email contain beyond claim number, amount and bank reference (e.g. the `paid_on` date)? Should `paid_on` be refused if in the future or before the claim was approved? Should members also get a confirmation email when they submit a claim, or is that unwanted?

**A.** The `paid` mail has the claim's number and amount in the subject, like `£37.25`, and it carries the bank reference. Putting `paid_on` in it, checking `paid_on` against the future or the approval date, and a mail on submission I haven't thought about. Your call.

**Q50.** Operational robustness: are plain sequential integer claim numbers (never reused, `id` as a number) fine? Is a single server process per DATA_DIR with a lock acceptable? If a data file is damaged or half-written, should the server refuse to start or skip it, log loudly and never overwrite it (my suggestion)? Should failures be logged to stderr only or also to a file under DATA_DIR? May expired tokens and sessions be cleaned up after about 30 days while claims and outbox files are kept? Should DATA_DIR be owner-only (700/600), and is a request body cap (e.g. 64 KB) with 400 on malformed JSON acceptable?

**A.** Not plain integers. The number is the year and a count, like `2027-001`, as a string `id`. The count starts again each calendar year, and a number is never used twice, to match the paper forms in the treasurer's folder. The rest is up to you.
