# Questions put to the client, and the client's answers

**Q1.** Who can see which claims: can an ordinary member see every member's claims via GET /claims and GET /claims/{id}, or only their own (with treasurers seeing all)? What should a member get when asking for someone else's claim, 403 or 404?

**A.** A member sees only their own claims; treasurers see all of them. What people spend, and what they get turned down for, is their own business. Asking for another member's claim must give exactly the same answer as a claim that doesn't exist: 404 with the same words. Claim numbers run in order, and a different answer would tell a member that someone else claimed.

**Q2.** Can a treasurer approve, reject or pay their own claim, or must a different treasurer do it? If there is only one treasurer, what then? Should claims above some amount need a second treasurer to approve?

**A.** A treasurer cannot approve their own claim; another treasurer has to, because it must not look as if they pay themselves. Rejecting or paying their own, or what happens with only one treasurer, I haven't thought about. Your call. Over £100.00 a claim needs two different treasurers, like the bank mandate. £100.00 exactly needs one. Call the setting `second_approval_over`.

**Q3.** Can there be more than one treasurer, and can a treasurer make another member a treasurer or remove that status through the API, or is the role only ever set by TREASURER_EMAIL at first start? Should a role change take effect immediately for existing sessions?

**A.** Yes, there are two or three of us. How the role is given or taken away, and what happens to existing sessions, I haven't thought about. Your call.

**Q4.** Must at least one treasurer always remain? Can the last treasurer be deleted or lose the role, can a treasurer delete themselves or another treasurer, or must the role be removed first?

**A.** The last treasurer can't be removed, not even by themselves. With no treasurer nobody can approve or add one, and it would need the developer. With two, one can remove the other, but the one left then can't be removed. Whether the role must come off first I haven't thought about. Your call.

**Q5.** If TREASURER_EMAIL is changed on a later start, should that person be added as a treasurer, replace the old one, or be ignored because the first start already set it up?

**A.** I haven't thought about that. Your call.

**Q6.** When the treasurer role changes hands, should the old treasurer lose rights immediately, and should claims they approved but have not yet paid stay valid for the next treasurer to pay?

**A.** I haven't thought about that. Your call.

**Q7.** When a member is deleted, what should happen to their claims: keep them for the records, visible to the treasurer? What about their open (submitted or approved) claims and those already paid? Should they be cancelled or rejected automatically, or left for the treasurer to decide? Can the treasurer still approve, reject or pay them, and should emails still go out?

**A.** Their claims stay, and nothing is cancelled. The treasurer still sees them, can approve and pay them, and the mails still go to that person's old address. They left the group, but the group still owes them the money.

**Q8.** When a member is deleted, should their active sessions stop working immediately (401), and should unused login links already emailed to them stop working too?

**A.** A removed member can't log in or send new claims any more, so yes, they shouldn't get in.

**Q9.** What should POST /members do when the email already exists (including case differences), and if a deleted member's email is added again, should they be a fresh member with a new id and no access to old claims, or get their old identity and claims back?

**A.** I haven't thought about that. Your call.

**Q10.** Is there a maximum amount for a single claim (e.g. £500), and if a claim is over it, should the submission be rejected with an error or accepted but flagged for the treasurer?

**A.** Yes, £500.00. Anything bigger is refused, not flagged, because it goes to a committee vote and is paid by invoice. Call the setting `largest_claim`.

**Q11.** Is there a minimum amount, and should zero or negative amounts be refused?

**A.** Yes, a claim for nothing or less than nothing is refused. There's no other minimum.

**Q12.** Which amount formats are valid? Should more than two decimal places (e.g. '12.505') be refused or rounded, and should '12', '£12.50' or '1e2' be accepted?

**A.** Take them the way people write them: a leading `£`, no decimals, one or two decimals, and spaces around. So `12` and `£12.50` are fine, and they're shown back as `12.50`. A third decimal, a comma, or anything like `1e2` is refused, never rounded. Rounding someone's money without telling them is how a treasurer loses trust.

**Q13.** Should spent_on be refused if it is in the future (relative to now.txt) or older than some limit (e.g. 60 or 90 days, or a year)? What is the age limit?

**A.** A spend date in the future is refused, and so is anything more than 60 days back. Day 60 is still in time, counted in UK dates. Claims from last summer turn up after the accounts are closed. Call the setting `claim_window_days`.

**Q14.** What should happen for missing or empty description, malformed dates (e.g. 2027-02-30) or wrong field types: 400 for all? Is there a maximum description length (e.g. 500 characters)?

**A.** A description is at most 140 characters, because that's the width of the column in the spreadsheet. The status codes are your call.

**Q15.** Can a member edit or withdraw their own claim while it is still submitted before the treasurer has looked at it? If so, what are the rules and any time limit, and should that be a call I add or is it out of scope?

**A.** A member can withdraw their own claim while it's still `submitted`. After that nothing more can happen to it, and it saves the treasurer a rejection. Add `POST /claims/{id}/withdraw` with body `{}`, and the status becomes `withdrawn`. Editing a submitted claim I haven't thought about.

**Q16.** Are approve and reject final, or can the treasurer later reverse a decision (e.g. approve a rejected claim, un-approve an approved one) if a mistake is found?

**A.** An approved claim can still be rejected, with a reason, until it's paid. A paid claim is final. Approvals by mistake happen, but once the money has left the service can't get it back, so it shouldn't pretend to.

**Q17.** What should happen when approve, reject or paid is called on a claim in the wrong state (e.g. paid before approved, approve after rejected, reject after paid, or repeating the same action)? Refuse with 409, or be idempotent for repeats?

**A.** Reject after paid is refused, because a paid claim is final. For the other cases and the status codes, that's your call.

**Q18.** Should a paid claim record the payment date and an optional payment reference?

**A.** Yes, but the reference isn't optional: marking paid without a `reference` is refused, since without it nobody can match the claim to the bank statement. `paid_on` is optional and defaults to today. The claim shows both, and the `paid` mail carries the reference.

**Q19.** Is a rejection reason required (what if empty or missing), and should it be included in the email to the member and shown on the claim?

**A.** Yes, a reason is required. Missing or blank is refused. The `rejected` mail carries the reason word for word, because a bare "rejected" makes the member phone.

**Q20.** How long should a login link stay valid, may it be used only once, and if a member requests several links do earlier ones stop working?

**A.** Thirty minutes, and once only. This is about money, and half an hour is enough to find the email. If someone asks again, only the newest link works and the older unused ones stop. People ask three times and then click the oldest mail.

**Q21.** How long should a session last before it returns 401, and is it a fixed time or extended with use?

**A.** A treasurer's session lasts 8 hours, because they may use the shared laptop in the hall. A member's lasts 30 days, so they don't have to log in again each time on their own phone. Add `POST /logout` to end one at once. Whether use extends it I haven't thought about.

**Q22.** Is there any limit on how many login emails or sessions one address can request in a given time (e.g. 5 per hour)?

**A.** I haven't thought about that. Your call.

**Q23.** If someone requests a login link for an email that is not a member (or is a removed member), should we return 200 and send nothing (so membership isn't revealed), return an error, or send them a notice?

**A.** Tell them, with a 404 and a line saying to ask the treasurer, and send no mail. The membership list is pinned on the hall noticeboard, and a silent "check your email" leaves people waiting for a mail that never comes.

**Q24.** Who should be emailed when a new claim is submitted: all treasurers, only the one in TREASURER_EMAIL, or nobody? Should the member also get a confirmation email?

**A.** Nobody is mailed when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing the claims waiting, and none on a day with nothing waiting. After the plant sale twenty claims come in an hour.

**Q25.** What should the approved, rejected and paid emails say? Should each include the claim amount, description and date, and should emails address the member by name, be plain text, and show amounts as '£12.50'?

**A.** The subject of the `approved`, `rejected` and `paid` mails should have the claim's number and the amount written like `£37.25`. "Your claim was approved" three times over tells nobody anything. The rest of the wording is your call.

**Q26.** Should the login email have a fixed subject and wording (e.g. 'Your garden login link', valid for N minutes)?

**A.** I haven't thought about that. Your call.

**Q27.** Should a newly added member get a welcome email with a login link, or nothing until they request a login themselves?

**A.** I haven't thought about that. Your call.

**Q28.** Should a removed member get an email saying they were removed, and should anyone be emailed when the treasurer role changes (all treasurers, nobody, or just the person affected)?

**A.** I haven't thought about that. Your call.

**Q29.** Should a reminder be sent for approved claims that remain unpaid after some days? If so, after how many days, how often, and to whom (treasurer or member)?

**A.** Yes. When a claim has been approved for 10 days and is still unpaid, each treasurer gets one mail of kind `overdue` naming the claim. It goes once per claim, never to the member. Approving feels like finishing, the transfer gets forgotten, and the member is too polite to ask.

**Q30.** Should a claim left in 'submitted' for a long time trigger a reminder to the treasurer or be automatically expired? If so, after how long, how often, and what happens to it?

**A.** I haven't thought about that. Your call.

**Q31.** Should the server record who approved, rejected or paid each claim and when, and should that audit trail appear on the claim in replies?

**A.** Yes. The claim carries a `history` field: a list of `{"at", "by", "what"}`, with each step, who took it and when. The examiner asks this every year.

**Q32.** What should GET /claims return in terms of order, and should it be filterable (e.g. by status or member)? Is paging needed with about 80 members?

**A.** Oldest first, by when the claim was sent in, because claims are paid in the order they came in. Filter by status with `GET /claims?status=approved`. Paging and filtering by member I haven't thought about.

**Q33.** Should an apparently identical claim (same member, amount, date, description) submitted twice be flagged or refused as a likely duplicate, or accepted both times?

**A.** Refuse it, with 409 and `duplicate_of` naming the first claim, while the first isn't rejected or withdrawn. People press the button twice, and paying twice is the mistake that's hard to undo.

**Q34.** Should a claim need a receipt or other evidence (e.g. a receipt reference or number), or is a description enough?

**A.** A claim of £10.00 or more must say where its receipt is, as a short text field called `receipt`, like "paper, in the green tin". Under £10.00 nothing is asked for, because nobody keeps the receipt for a ball of twine. Call the setting `receipt_from`.

**Q35.** Is there a cap on how much one member can claim in total (per month, per year, or while claims are unpaid)? If so, what limit and period, and which claims count towards it?

**A.** I haven't thought about that. Your call.

**Q36.** Is there a limit on how many claims a member can have open (submitted but not yet decided) at once, and what should happen when they hit it?

**A.** I haven't thought about that. Your call.

**Q37.** Should the group have an overall budget (e.g. a yearly pot) such that approving a claim is refused or warned about once it would be exceeded? If so, what amount and when does the year start?

**A.** I haven't thought about that. Your call.

**Q38.** For an unknown or invalid claim ID should we return 404, and should a non-treasurer calling a treasurer endpoint get 403?

**A.** Yes, an unknown claim is 404. The 403 is your call.

**Q39.** Should there be a limit on how many reminder or notification emails are sent per claim, or is one email per status change always right? Is there a limit on the number of members (the group is about 80)?

**A.** I haven't thought about that. Your call.

**Q40.** For a claim over £100.00, must the two approvals come from two different treasurers, with the claimant excluded? If only one eligible treasurer exists, should the claim simply stay `submitted` and wait?

**A.** Yes, two different treasurers, and when a treasurer sent the claim in, both approvals must come from other treasurers. What happens when there is only one eligible treasurer I haven't thought about. Your call.

**Q41.** For a claim over £100.00 with one approval that still needs a second, what `status` should it show (`submitted` or `approved`), and what reply should the first approval give? Should the member's `approved` mail go out after the first approval or only after the second? What happens if a different treasurer rejects it in between?

**A.** After the first approval the claim still shows `submitted`, and that first `POST /claims/{id}/approve` answers 200. The member gets the `approved` mail only after the second approval, because until then it isn't approved. A rejection in between I haven't thought about. Your call.

**Q42.** If an approved claim over £100.00 is rejected and later approved again, do the earlier approvals still count, or are two fresh approvals needed?

**A.** Two fresh approvals are needed. A rejected claim comes back through `POST /claims/{id}/resubmit`, and earlier approvals don't carry over.

**Q43.** Does an approval still count if the treasurer who gave it is removed or loses the role before the second approval? May the same treasurer approve twice (refuse with 409, or ignore)?

**A.** Whether an approval still counts after its treasurer is removed I haven't thought about. Your call. The same treasurer approving twice changes nothing, because it has to be two people. Whether you refuse it or ignore it is your call.

**Q44.** Should the 18:00 UK digest list only `submitted` claims, or also claims still waiting for a second approval and claims approved but not yet paid? Should a claim waiting for a second approval count as waiting for every treasurer?

**A.** The digest lists the claims waiting, and a claim over £100.00 with only one approval is still waiting, so it is listed. Approved but unpaid claims aren't waiting. Whether each treasurer's list is shaped differently I haven't thought about. Your call.

**Q45.** For the 10-day `overdue` mail, is the clock counted from the final approval (the latest one if there are two)? Is it exactly 10×24 hours or the 10th UK calendar day? If a claim is rejected and re-approved, can it get another overdue mail, and should a pending overdue mail be cancelled if the claim is rejected before it is sent?

**A.** The ten days run from the approval that made the claim `approved`, which is the second one when two are needed. It goes once ten days have passed since that moment. If the claim is rejected or paid before then, no mail goes. A second overdue mail after a re-approval I haven't thought about. Your call.

**Q46.** Should the digest and `overdue` mails go to every treasurer, including one who is the claimant of a listed claim, or should their own claims be left out of what they are mailed?

**A.** I haven't thought about that. Your call.

**Q47.** If the clock jumps over several days at once, should there be one digest per missed 18:00 or just one?

**A.** I haven't thought about that. Your call.

**Q48.** When a member withdraws a claim, should anyone be emailed (the member as confirmation, the treasurers), or nobody?

**A.** I haven't thought about that. Your call.

**Q49.** For the duplicate check, do descriptions that differ only in capitals or surrounding spaces count as identical? Does the first claim still block a duplicate once it is approved or paid?

**A.** Yes, descriptions are compared without regard to capitals or spaces at the ends. The first claim still blocks a duplicate once it is approved or paid. Only a rejected or withdrawn first claim lets the same one through, because paying twice is what we're guarding against.

**Q50.** When marking paid, should `paid_on` be refused if it is in the future or earlier than the claim's `spent_on`? What if `reference` is only spaces?

**A.** I haven't thought about that. Your call.

**Q51.** Are the 60-day claim window and 'today' for `paid_on` counted in UK local dates (including daylight saving)? Should the settings (second_approval_over, largest_claim, claim_window_days, receipt_from) be read from environment variables or be constants in the code?

**A.** The 60 days are counted in UK dates, and day 60 is still in time. The settings are neither environment variables nor constants. A treasurer changes them through `GET /settings` and `PUT /settings`: `receipt_from`, `second_approval_over`, `claim_window_days`, `largest_claim` and `mileage_rate`. A change applies at once and survives a restart, because the committee votes on these at the annual meeting.

**Q52.** Should `GET /claims?status=` with an unknown value (e.g. `status=banana`) be refused with 400 or return an empty list? Can `status=withdrawn` be filtered like the other statuses?

**A.** Yes, `withdrawn` can be filtered like any other status with `GET /claims?status=withdrawn`. What to do with `status=banana` I haven't thought about. Your call.

**Q53.** Is there any cap on a member's total claims (per month/year or unpaid total) or on the number of open claims? If not, I will set none.

**A.** I haven't thought about that. Your call.

**Q54.** Is a login link still valid at exactly 30 minutes after it was sent, or already expired? The same question for the 8-hour and 30-day session lengths at the exact boundary.

**A.** I haven't thought about that. Your call.
