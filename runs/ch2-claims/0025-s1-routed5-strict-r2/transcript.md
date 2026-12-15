# Questions put to the client, and the client's answers

**Q1.** Can a treasurer approve, reject or pay their own claim, or must another treasurer do it? If there is only one treasurer, how should their own claims be handled (and should another treasurer be told or required)?

**A.** A treasurer can never approve their own claim; another treasurer has to. The treasurer buys more than anyone, and it must not look as if they pay themselves. I haven't thought about rejecting or paying their own, or about the case where there is only one treasurer. Your call.

**Q2.** Who can see which claims: does GET /claims return every claim to every logged-in member, or only the caller's own (with treasurers seeing all)? Should GET /claims/{id} for someone else's claim be 403, 404 or allowed?

**A.** A member sees only their own claims and treasurers see all of them. What people spend is their own business. Someone else's claim gives exactly the same 404, with the same words, as a claim that doesn't exist. Numbers run in order, so a different answer would give things away.

**Q3.** What should happen if the treasurer approves, rejects or marks paid a claim in the wrong state (e.g. approve an already-rejected claim, mark paid before approval, reject a paid claim, repeat the same action)? Should repeats be harmless (200) or refused with a 4xx?

**A.** Rejecting a paid claim is refused, and the claim stays paid. Once the money has left, the service can't get it back, so it shouldn't pretend to. I haven't thought about the other cases or about repeats. Your call.

**Q4.** Are decisions final? Can a treasurer undo an approval before payment, or change their mind (reject an approved claim, approve a rejected one)? Can a rejected claim be resubmitted or reopened, or must the member submit a new one? Is there a time limit?

**A.** An approved claim can still be rejected, with a reason, right up until it's paid; a paid claim is final. A rejected claim can be corrected and sent again by its member with `POST /claims/{id}/resubmit`, and it keeps its number so the books stay readable. No time limit is counted again on a resubmit.

**Q5.** When a member is deleted, what happens to their claims: are they kept for the records, rejected, or must the delete be refused while claims are unpaid? Should submitted or approved claims remain actionable (approve/reject/paid) so they can still be reimbursed?

**A.** Their claims stay. They can still be approved and paid, and the mails still go to that person's old address. They left the group, but the group still owes them the money.

**Q6.** When a member is deleted, should their active sessions and unused login links stop working immediately (401)?

**A.** Yes, a removed member can't log in or send new claims any more.

**Q7.** Can the last remaining treasurer be deleted or demoted, and can a treasurer delete or demote themselves? Must there always be at least one treasurer? If refused, which status code?

**A.** The last treasurer can't be removed. With no treasurer nobody could approve anything or add one, and it would need you. I haven't thought about demotion or the status code. Your call.

**Q8.** Can there be more than one treasurer, and can a treasurer make another member a treasurer or remove treasurer rights after the first one is set by TREASURER_EMAIL? How should handover to a successor work (promote then step down, or a one-step transfer)?

**A.** Yes, there'll be two or three treasurers. I haven't thought about how someone is made one or how handover works. Your call.

**Q9.** When a treasurer is removed or demoted, should their sessions immediately lose treasurer powers, and should claims they approved or paid stay valid?

**A.** I haven't thought about that. Your call.

**Q10.** How long should a login link stay valid, can it be used only once, and should a second use or an expired link get 401 or another 4xx? Should the login email state the expiry?

**A.** Thirty minutes, and it works once only. This is about money, and half an hour is enough to find the email. I haven't thought about the status code or what the mail says. Your call.

**Q11.** If a member requests several login links in a row, should earlier unused links stop working when a new one is issued, or all stay valid until they expire?

**A.** Only the newest link works. Asking for a new one ends any older unused ones. People ask three times and then click the oldest mail.

**Q12.** If a login link is requested for an email that is not a member (or belongs to a deleted member), should the call still return 200 and send nothing (not revealing who is a member), send a 'you're not a member' email, or return an error?

**A.** Tell them, with a 404 and a line telling them to ask the treasurer, and send no mail. The membership list is pinned on the hall noticeboard anyway, and a silent 'check your email' leaves people waiting for a mail that never comes.

**Q13.** How long should a session last, and does it expire at a fixed time after login or after a period of inactivity?

**A.** A treasurer's session lasts 8 hours and a member's lasts 30 days. A treasurer might be on the shared laptop in the hall, and a member on their own phone shouldn't have to keep logging in. I haven't thought about fixed versus inactivity. Your call.

**Q14.** What are the valid rules for amount: must it be strictly above zero, how many decimals are allowed (is '12.5' acceptable, is '12.505' refused or rounded), and is a format like '1,000.00' accepted?

**A.** Take it the way people write it: a leading £, no decimals or one, spaces around, so '£12.5' is kept as 12.50. A third decimal or a comma is refused, never rounded, so '12.505' and '1,000.00' are both refused. Zero or less is refused too.

**Q15.** Is there a maximum amount per claim, or an amount above which extra approval is needed (e.g. a second treasurer)?

**A.** The largest single claim is £500.00, the setting `largest_claim`; anything bigger goes to the committee and is paid by invoice. Over £100.00 needs two different treasurers to approve it, the setting `second_approval_over`. That's the same rule as the bank mandate, and £100.00 exactly needs one.

**Q16.** What should be refused for spent_on: dates in the future, invalid dates like 2027-02-30, and dates older than some cutoff (e.g. 90 days)? If there is a cutoff, what is it?

**A.** A date in the future is refused. A claim must be sent within 60 days of the day the money was spent, counted in UK dates, and day 60 is still in time. Make it the setting `claim_window_days`, because claims from last summer turn up after the accounts are closed. I haven't thought about impossible dates. Your call.

**Q17.** Is description required (are empty or whitespace-only values refused), and what maximum length is allowed?

**A.** Yes, it's required, and it's at most 140 characters. That's the width of the column in the spreadsheet.

**Q18.** Should a reason be required when rejecting (is a missing or empty reason refused), and should the reason be included verbatim in the rejection email? Should the email say anything else, such as how to query it?

**A.** Yes, a rejection without a reason, or with a blank one, is refused, and the `rejected` mail carries the reason word for word. The reason is what lets the member fix it. I haven't thought about anything else in that mail.

**Q19.** Can a member edit or withdraw a claim after submitting it but before the treasurer decides, and is there a time window? If these exist, should anyone be emailed about them?

**A.** A member can withdraw their own claim while it's still submitted, with `POST /claims/{id}/withdraw`. It then shows as `withdrawn` and nothing more can happen to it. I haven't thought about editing before a decision, or about mails for it.

**Q20.** Should the same email address be refused for two members (409), and should email matching ignore upper/lower case and surrounding spaces for login and member creation?

**A.** I haven't thought about that. Your call.

**Q21.** Can a deleted member's email be re-added later as a new member, or restored with their old claims, or is it blocked?

**A.** I haven't thought about that. Your call.

**Q22.** What status codes do you want for unknown claim or member ids (404), malformed JSON or missing fields (400 vs 422), and a member calling a treasurer-only endpoint (403)?

**A.** I haven't thought about that. Your call.

**Q23.** When a claim is submitted, should anyone be emailed (the treasurer(s) told a new claim is waiting, and/or the member getting a receipt)? If so, who and with what details?

**A.** No mail to treasurers when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing the claims waiting, and none on a day with nothing waiting. After the plant sale twenty claims come in an hour.

**Q24.** Which details should the approved, rejected and paid emails contain (amount, description, spent date, claim id, expected payment timing)? Should the paid email include payment details such as date or reference, and does the treasurer supply a payment reference when marking paid?

**A.** Each mail should say which claim it's about. When marking paid, the treasurer must give the bank `reference` and may give `paid_on`, which is today if left out, and the `paid` mail carries the reference. Without it nobody can match a claim to the bank statement.

**Q25.** Should there be any timed behaviour, such as reminders for claims left in 'submitted' or 'approved but unpaid' for N days, or automatic expiry of undecided claims? If so, what thresholds, how often, and who gets the email (members, all treasurers)?

**A.** Yes. When a claim has been approved for 10 days and still isn't paid, each treasurer gets one mail of kind `overdue` naming it, once per claim, and the member isn't sent it. Approving feels like finishing, and the transfer gets forgotten. Waiting claims are already in the daily digest. I haven't thought about automatic expiry.

**Q26.** Should the claim carry extra fields such as rejection reason, created/decided/paid timestamps, and who decided or paid it? Should that audit trail be kept and shown even if that treasurer later leaves?

**A.** Yes. The claim carries its `history`, a list of steps, each with `at`, `by` and `what`, and it stays there. The examiner asks every year who approved what and when.

**Q27.** Is a duplicate claim (same member, amount, description and spent_on submitted twice, e.g. a double-click) allowed, or refused or treated as the same claim?

**A.** Refused with a 409, with `duplicate_of` holding the first claim's number, as long as the first isn't rejected or withdrawn. People press the button twice, and paying twice is the mistake that's hard to undo.

**Q28.** Should GET /claims support filtering (by status, member) or sorting, and in what default order?

**A.** Yes, `GET /claims?status=approved` and so on gives only those, and members can filter their own. Every list is oldest first, by when the claim was sent in, because claims are paid in that order. I haven't thought about filtering by member.

**Q29.** Should members be able to attach receipts or a receipt reference to a claim, or is the description enough?

**A.** A claim of £10.00 or more must say where its receipt is, as a short text field called `receipt`, like 'paper, in the green tin'. No files. Under £10.00 nothing is asked for, with the limit as the setting `receipt_from`. Nobody keeps the receipt for a ball of twine.

**Q30.** Is there a cap on the total a member can claim per month or per year, and what happens when a claim would exceed it?

**A.** I haven't thought about that. Your call.

**Q31.** Is there a limit on how many claims a member can have waiting (submitted, undecided) at once, and what should happen when they hit it?

**A.** I haven't thought about that. Your call.

**Q32.** Is there a budget for the whole group (per month or year) that approved claims must stay within, and what should happen when approving a claim would go over it?

**A.** I haven't thought about that. Your call.

**Q33.** Is there a limit on how many login link emails can be requested for one address in a given period, and what should happen after it?

**A.** I haven't thought about that. Your call.

**Q34.** Is there a maximum number of members (about 80 now) or of treasurers?

**A.** I haven't thought about that. Your call.

**Q35.** When a member is added by the treasurer, should they get a welcome email (with a login link or instructions)? What should it say?

**A.** I haven't thought about that. Your call.

**Q36.** When a member is removed, should they be emailed, and should the treasurer or member be notified about their open (submitted/approved) claims?

**A.** I haven't thought about that. Your call.

**Q37.** If there are several treasurers, should every treasurer receive treasurer-directed notices, or only the one who acts or the first one?

**A.** Every treasurer gets them. The daily digest goes to each treasurer.

**Q38.** Should the treasurer (including the one who made a decision) get a copy of decision emails or be notified when a member is added or removed or a claim's status changes, or only the claim's member?

**A.** I haven't thought about that. Your call.

**Q39.** What tone, sender name, sign-off and subject lines should emails use (plain text only, greeting by member name)? How should amounts (e.g. £12.50) and dates (e.g. 9 January 2027) be formatted?

**A.** I haven't thought about that. Your call.

**Q40.** For a claim over £100.00 with only its first approval, should it stay `submitted` until the second approval (and be impossible to mark paid), or show another status? Should the member's `approved` email be sent only after the second approval? And what if the same treasurer approves twice?

**A.** It stays `submitted` after the first approval, so it can't be paid yet, and the member's `approved` mail goes only after a second, different treasurer approves. If the same treasurer approves again, nothing changes. It's the bank mandate rule: two signatures over £100, the setting `second_approval_over`.

**Q41.** If a treasurer gave the first of two approvals on a claim over £100.00 and is then removed or demoted before the second, does that approval still count, or must two current treasurers approve?

**A.** I haven't thought about that. Your call.

**Q42.** If a treasurer rejects a claim over £100.00 that already has an approval, or an approved claim is rejected and the member resubmits it, are earlier approvals wiped so two fresh approvals are needed?

**A.** When a claim is sent again with `POST /claims/{id}/resubmit`, earlier approvals don't carry over, so it needs its approvals afresh.

**Q43.** If a claim over £100.00 cannot get two approvers who aren't the claimant (e.g. the claimant is a treasurer and only one other treasurer exists, or the claimant is the only treasurer), should it stay stuck until enough treasurers exist, or is there a fallback such as one other treasurer being enough?

**A.** For a treasurer's own claim over £100.00, both approvals must come from other treasurers. I haven't thought about a fallback when there aren't enough. Your call.

**Q44.** For a treasurer's own claim: can another treasurer reject it and mark it paid, can the claimant treasurer count as one of the two approvers on someone else's claim over £100.00, can the claimant mark their own claim paid, and can the same treasurer both approve a claim and mark it paid?

**A.** On someone else's claim they're just another treasurer, so yes, they can be one of the two approvers. The rule is only that nobody approves their own. I haven't thought about rejecting or paying their own claim, or one treasurer both approving and paying. Your call.

**Q45.** Should a treasurer be able to promote another member to treasurer, or step down themselves, directly (handover = promote successor, then step down), as long as at least one treasurer remains?

**A.** I haven't thought about how someone is made a treasurer or how handover works. Your call.

**Q46.** For a withdrawn claim, which calls are refused and with what status? Can a member resubmit a withdrawn claim or only a rejected one? Does the duplicate check ignore withdrawn claims, and does resubmitting a rejected claim that now matches another live claim give a 409?

**A.** Once withdrawn, nothing more can happen to it. I haven't thought about the status code. Only a rejected claim can be sent again, not a withdrawn one. The duplicate check ignores withdrawn and rejected claims, and sending a rejected claim again isn't counted as a duplicate.

**Q47.** On resubmit, may the member change amount, description, spent_on and receipt, and are all rules rechecked (£500 cap, £100 two-approvals, receipt at £10, future date)? Is the 60-day window really not rechecked, and is earlier approval history kept?

**A.** They can change `amount`, `description`, `spent_on`, `receipt`, `category` or `miles`, and whatever isn't sent stays as it was. The 60 days aren't counted again, and earlier approvals don't carry over, though the `history` keeps a `resubmitted` step. I haven't thought about rechecking the other rules. Your call.

**Q48.** Which claims count as 'waiting' in the 18:00 digest: only `submitted`, or also claims awaiting a second approval and approved-but-unpaid ones? Should a treasurer's own claims be left out of their digest (so no mail if only theirs are waiting)? If the clock jumps several days, send one digest or one per missed day, and is it still 18:00 local on DST change days?

**A.** Waiting means still `submitted`, and that includes a claim over £100.00 with only one approval. It's still waiting, so it's listed. The 18:00 is UK clock time, summer and winter. I haven't thought about leaving a treasurer's own claims out or about missed days. Your call.

**Q49.** Is the 10-day overdue clock counted from the final approval (the second one for claims over £100.00)? Does the once-per-claim overdue mail reset if the claim is rejected, resubmitted and approved again? Should deleted treasurers stop receiving digest and overdue mails immediately, and should an overdue claim with no other treasurers still be mailed to the claimant treasurer?

**A.** The ten days run from the approval that made the claim `approved`, so the second one for a claim over £100.00. If it's rejected or paid first, no `overdue` mail goes. I haven't thought about resets, removed treasurers or the claimant treasurer. Your call.

**Q50.** Time handling: should 'today' for the 60-day window and the future-date check be the UK local date (BST/GMT, so 23:30 UTC in summer is the next day)? If the clock file is absent or unreadable, fall back to system time? If time moves backwards, should expiries and already-sent digests/overdue mails stay as done (not resent)?

**A.** Days are counted in UK dates, so yes, it's the UK date. I haven't thought about a missing clock or time going backwards. Your call.

**Q51.** When marking paid, may `paid_on` be in the future or before the spent date, and is a missing or blank `reference` a 400?

**A.** Marking paid without a bank `reference` is refused. Nobody could match it to the statement otherwise. I haven't thought about odd `paid_on` dates or the status code. Your call.

**Q52.** If a login link is requested for a member whose earlier link expired or was used, or an old token is used after a newer one was issued, should all give 401 with the same message? Does logging in again invalidate earlier sessions?

**A.** Only the newest link works, so an older one is refused once a newer one has been asked for. I haven't thought about the exact code and message, or about earlier sessions. Your call.

**Q53.** If a member's email is re-added after deletion, is it a new member with a new id and no access to old claims (old claims' mails still going to the old address)? Is a live member with the same address ignoring case a 409?

**A.** I haven't thought about that. Your call.

**Q54.** Should claim `amount` values like '£0.00', '12.', '.50', '+5', or JSON numbers (12.5) be refused with 400? Is `receipt` required at exactly £10.00, and does a blank receipt count as missing?

**A.** Take amounts the way people write them: a leading £, no decimals or one, spaces around. A third decimal or a comma is refused, never rounded, and £0.00 is refused as a claim for nothing. A receipt is needed at exactly £10.00, the setting `receipt_from`. I haven't thought about the other formats or a blank receipt. Your call.
