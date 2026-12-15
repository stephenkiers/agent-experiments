# Questions put to the client, and the client's answers

**Q1.** Should a member see only their own claims in GET /claims and GET /claims/{id} (other members' claims refused or 404), with only treasurers seeing everyone's? The contract says 'anyone logged in', which could mean all members see everyone's claims. Might this change later?

**A.** Yes. A member sees only their own claims and treasurers see all of them. What people spend, and what they get turned down for, is their own business. Asking for someone else's claim should give exactly the same 404 and the same words as a claim that doesn't exist, because the numbers run in order. Whether that changes later I haven't thought about.

**Q2.** Can a treasurer approve, reject or mark as paid their own claim, or must a different treasurer do it? (Note the group may have only one treasurer.)

**A.** A treasurer cannot approve their own claim. Another treasurer has to. I'm the one buying most for the garden, and it must not look as if I pay myself. As for a group with only one treasurer, I haven't thought about that. Your call.

**Q3.** Which status changes are allowed? I plan: submitted→approved or rejected, approved→paid only, and everything else refused with 409 (no paying a submitted or rejected claim). Is that right?

**A.** Not quite. A member can also withdraw their own claim while it's still `submitted`, with `POST /claims/{id}/withdraw`. It then shows as `withdrawn` and nothing more can happen to it. Ask me about specifics.

**Q4.** Can a treasurer undo or reverse a decision (e.g. approved back to submitted, or paid back to approved), or are decisions final?

**A.** An approved claim can still be rejected, with a reason, until it's paid. Approvals by mistake happen. A paid claim is final, because once the money has left, the service can't get it back.

**Q5.** Should a rejected claim be resubmittable by the member?

**A.** Yes. The member corrects it and sends it again with `POST /claims/{id}/resubmit`, and it keeps its number. Most rejections are a wrong amount or a missing receipt, and one number per purchase keeps the books readable.

**Q6.** Is there a maximum claim amount, or an amount above which extra approval is needed (e.g. a second treasurer)? What limit should apply?

**A.** The largest single claim is £500.00, the setting `largest_claim`. Anything bigger goes to a committee vote and is paid by invoice. Over £100.00 needs two different treasurers to approve, the setting `second_approval_over`. It's the same as the bank mandate, and £100.00 exactly needs one.

**Q7.** Should zero, negative or more-than-two-decimal amounts be rejected, and is a single currency (pounds) sufficient, or might other currencies be needed later?

**A.** Nothing or less than nothing is refused. A third decimal is refused, never rounded, because rounding someone's money without telling them is how a treasurer loses trust. Other currencies I haven't thought about. Your call.

**Q8.** Should spent_on be rejected if it is in the future or older than some limit (e.g. 6 or 12 months)?

**A.** A claim has to be sent within 60 days of the day the money was spent, the setting `claim_window_days`, and a spend date in the future is refused. Claims from last summer turn up after the accounts are closed.

**Q9.** Is a receipt or proof of purchase required, and if so should the service store a reference, link or file for it, or is a description enough?

**A.** A claim of £10.00 or more must say where its receipt is, as a short text in a field called `receipt`, like "paper, in the green tin". Under that, no receipt is asked for, and the limit is the setting `receipt_from`. No files. Nobody keeps the receipt for a ball of twine.

**Q10.** Can a member edit or withdraw a claim after submitting it (e.g. to fix a wrong amount), and until when (e.g. only while still 'submitted')?

**A.** They can withdraw it while it's still `submitted`. That saves me a rejection when they find the receipt was for the wrong thing. Editing a claim that's still waiting I haven't thought about. Your call.

**Q11.** Should the rejection reason be required, shown on the claim to the member, and included in the rejection email? Who else, if anyone, should be notified?

**A.** Yes, a reason is required, and a blank one is refused. The `rejected` mail carries it word for word, because a bare "rejected" makes the member phone. Anything beyond that I haven't thought about. Your call.

**Q12.** How long should a login link stay valid, and should it be single-use? (Proposed: 15 minutes, single-use.) Should this be configurable?

**A.** Thirty minutes, and once only. This is about money, and half an hour is enough to find the email. Making it configurable I haven't thought about. Your call.

**Q13.** How long should a session last before it expires and returns 401? (Proposed: 24 hours.) Should this be configurable?

**A.** A treasurer's session lasts 8 hours, because they may use the shared laptop in the hall. A member's lasts 30 days, so they don't have to log in again each time on their own phone. `POST /logout` ends one at once. Configurable I haven't thought about.

**Q14.** When a login link is requested for an unknown or removed email, should the server answer exactly as for a member (200, no email sent) so outsiders cannot discover who is a member?

**A.** No. Tell them, with a 404 and a line saying to ask the treasurer, and send no mail. The membership list is pinned on the hall noticeboard, and a silent "check your email" leaves people waiting for a mail that never comes.

**Q15.** Should login link requests be rate-limited per email or address (e.g. 5 per hour) to prevent mail flooding and token guessing?

**A.** I haven't thought about that. Your call.

**Q16.** When a member is removed, should their sessions and unused login links stop working immediately, and should their existing claims be kept for the records?

**A.** Their claims stay. A removed member can't log in or send new claims, but the group still owes them the money.

**Q17.** Can a removed member's submitted or approved-but-unpaid claims still be approved and paid by the treasurer, or should they be blocked or auto-rejected?

**A.** They can still be approved and paid, and the mails still go to that person's old address. They left the group, but the group still owes them the money.

**Q18.** Can a treasurer make other members treasurers (POST /members with treasurer:true) or demote them later, and will other roles (e.g. auditor, committee) or multiple treasurers ever be needed?

**A.** There's a third kind of person, the independent examiner. They can read every claim and change nothing, added with `"examiner": true` on `POST /members`. Today that means printing everything once a year. Who makes and demotes treasurers I haven't thought about.

**Q19.** Can the last remaining treasurer (or the first treasurer from TREASURER_EMAIL) be deleted, or should the server refuse so the group is never left without one? Can treasurers delete themselves?

**A.** The last treasurer cannot be removed, by themselves or anyone. With no treasurer, nobody can approve or add one, and it would need you.

**Q20.** Should member emails be matched case-insensitively and trimmed, and should POST /members with an existing email be refused with 409 (including the email of a previously removed member)?

**A.** I haven't thought about that. Your call.

**Q21.** Should the treasurer receive an email when a new claim is submitted (and to which address or addresses)?

**A.** No mail when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing the claims waiting, and none on a day with nothing waiting. After the plant sale twenty claims come in an hour, and the evening is when I sit down to it anyway.

**Q22.** Should the member receive a confirmation email when they submit a claim?

**A.** I haven't thought about that. Your call.

**Q23.** Do you want any timed work, such as reminders to the treasurer or member about claims waiting too long (including approved-but-unpaid)? If so, what intervals and who is emailed?

**A.** When a claim has been approved for 10 days and is still not paid, each treasurer gets one mail of kind `overdue` naming the claim, once per claim, and the member isn't sent it. Approving feels like finishing, and then the transfer gets forgotten.

**Q24.** Should the paid email include details such as amount, payment reference or the date the money was sent, and should 'paid' record who paid and when (and possibly bank/payment details later)?

**A.** When marking it paid, the treasurer must give the bank `reference`, and may give `paid_on`, which is today if left out. The claim shows both, and the `paid` mail carries the reference. Without the reference nobody can match a claim to the bank statement.

**Q25.** Is it fine for emails to include the claim amount and description, or should they only say the status changed (email is not private)?

**A.** That's fine. The `rejected` mail even carries the reason word for word, because that's what lets them fix it.

**Q26.** Should I keep an audit trail of who approved, rejected or paid each claim, when, and why (and of member additions and removals), and should it be visible on the claim and to whom (e.g. treasurers only)?

**A.** Yes. The claim carries its `history`, a list of `{at, by, what}` for each step: submitted, approved, paid and so on, with who and when. The examiner asks that every year. Who else sees it, and member additions, I haven't thought about.

**Q27.** Should GET /claims support filtering (by status, by member), a defined sort order, or pagination so treasurers can quickly find what needs approving or paying?

**A.** Yes, `GET /claims?status=approved` and so on, and every list is oldest first by when the claim was sent in. Claims are paid in the order they came in. Paging and filtering by member I haven't thought about.

**Q28.** How many members and claims should the service cope with in the long run, so I can decide whether paging is needed?

**A.** About 80 members, small sums, a budget of a few thousand pounds a year. Paging is your call.

**Q29.** Should the treasurer be warned about or blocked from possible duplicate claims (same member, amount and date)?

**A.** The same claim sent twice is refused: same member, amount, spend date and description, while the first isn't rejected or withdrawn. Give a 409 with `duplicate_of` naming the first claim. People press the button twice, and paying twice is hard to undo.

**Q30.** Should I cap the length of descriptions and reasons (e.g. 1,000 or 2,000 characters) and the request body size to prevent abuse?

**A.** A description is at most 140 characters. That's the width of the column in my spreadsheet. The rest I haven't thought about. Your call.

**Q31.** Is storing data as JSON files under DATA_DIR with atomic writes (surviving restarts and crashes) acceptable, or do you expect growth or a move to a database or another host so storage should be isolated behind an interface?

**A.** Each claim should be its own readable file, `DATA_DIR/claims/<number>.json`, holding the claim as the service shows it and updated on every change. The examiner or the next treasurer can open one claim without the program. The rest is up to you.

**Q32.** If two treasurers act on the same claim at once (e.g. approve vs reject), is it acceptable that exactly one wins and the other gets 409?

**A.** I haven't thought about that. Your call.

**Q33.** If writing an email file to the outbox fails (disk full, permissions), should the state change still succeed or the whole call fail and roll back?

**A.** The action stands. The mail waits and is tried again, at least once a minute, until it goes, and it goes once. Otherwise nobody knows which approvals have to be done again.

**Q34.** Should outbox files be named so they sort in order of sending, and is it fine to never delete them?

**A.** That's up to you.

**Q35.** Which claim rules are likely to change (e.g. second approver above a limit, receipt required, claim deadline, one claim per day), and should any be configurable now? Might new claim states (withdrawn, queried, part-paid) be added later?

**A.** The money limits and day counts must be settings a treasurer can change without you, through `GET` and `PUT /settings`: `receipt_from`, `second_approval_over`, `claim_window_days`, `largest_claim` and `mileage_rate`. The committee votes on these at the annual meeting. Ask me about specifics.

**Q36.** Which emails might you want to reword or add later, and should templates be editable without code changes (e.g. files under DATA_DIR)?

**A.** I haven't thought about that. Your call.

**Q37.** Will the login method likely change later (e.g. passwords, SSO)?

**A.** I haven't thought about that. Your call.

**Q38.** Is the 'https://garden.example' login link base URL going to change, and should it be set via an environment variable?

**A.** I haven't thought about that. Your call.

**Q39.** Will the front-end need extras later, such as a GET /me endpoint or receipt uploads, so I should leave room for them in the API shape?

**A.** No receipt uploads. The receipt is words, like "photo sent to the treasurer", and the service doesn't hold pictures. A `GET /me` I haven't thought about.

**Q40.** What is the mileage_rate setting for? Can a claim be for mileage (e.g. a `miles` field instead of `amount`, with the amount computed as miles × rate)? If so, what fields does a mileage claim send, what unit and format is the rate in (pence or pounds per mile), what is its starting value, and does a mileage claim count toward the £500.00 and £100.00 limits and the receipt rule? If there is no mileage claim, should it be just a stored setting with no effect?

**A.** Yes, a claim can be for mileage. The member sends `miles`, a whole number, in place of `amount`, and it's paid at the setting `mileage_rate`, which starts at "0.45" in pounds. A mileage claim never needs a receipt, and one with both miles and an amount is refused. 45p is the tax office's rate, so nobody argues about it. Whether it counts toward the £500 and £100 limits I haven't thought about. Your call.

**Q41.** For a claim over £100.00 that needs two different treasurers, does each treasurer call POST /claims/{id}/approve once, and what status does the claim show after the first approval (stays `submitted` with a partial-approval record, or `approved`) until the second? Must the two approvers be different people (the same treasurer approving twice is refused)? Can the claimant be neither approver? Does a rejection by either treasurer reject it immediately, and can a treasurer who approved later reject? If there is no second eligible treasurer (e.g. the only treasurer submits a claim), should the claim be accepted and left waiting, or refused with a specific error telling them to add another treasurer?

**A.** Each treasurer calls `POST /claims/{id}/approve` once, and the first one answers 200. After that the claim stays `submitted` until a second, different treasurer approves, and the same treasurer approving again changes nothing. If a treasurer sent the claim in, both approvals must come from other treasurers, because it's the bank mandate rule. A treasurer can still reject a claim after it's approved, with a reason, until it's paid. Rejecting a half-approved claim, and the case where there's no second treasurer, I haven't thought about. Your call.

**Q42.** When a rejected (or approved-then-rejected) claim is resubmitted, what may the member change (amount, description, spent_on, receipt)? Are earlier approvals cleared so it must be approved afresh from zero, and does the history keep the earlier rejection? Do all rules (60-day window, £500.00 limit, duplicate check, receipt) apply again measured at resubmission time rather than the original submission? Separately, may the receipt (or other details) be edited while a claim is still `submitted`, or is the only fix to withdraw and submit a new claim?

**A.** On resubmit they may change `amount`, `description`, `spent_on`, `receipt`, `category` or `miles`, and anything they don't send stays as it was. Earlier approvals don't carry over. The 60 days aren't counted again, and sending a rejected claim again isn't a duplicate. History and the other rules at resubmission I haven't thought about. Editing a claim that's still waiting I haven't thought about either. Your call.

**Q43.** Who may call GET /settings and PUT /settings: treasurers only for PUT, and may examiners and ordinary members read them (so screens can show the £500.00 limit, 60-day window and receipt threshold)? Should PUT accept partial updates (one setting at a time), what are the valid ranges and constraints (e.g. second_approval_over below largest_claim), and should changes be recorded in a history? Does a changed setting apply only to claims submitted afterwards, or also to claims already waiting (e.g. second_approval_over lowered while a claim has one approval), and should a claim record which rules it was judged under?

**A.** Only a treasurer can `PUT /settings`, and a member's is refused. The examiner can read them. `PUT` takes any of the settings on their own. A change applies at once and is kept. A value that makes no sense is refused and nothing changes. The two-approval limit is tested when the approval is given, against the setting as it is then. Members reading them, ranges, and a settings history I haven't thought about. Your call.

**Q44.** What exactly can the examiner do? Can they read everything a treasurer reads (all claims with `history`, the members list, settings), and are they refused with 403 on all write calls, including submitting their own claims? Can someone be both examiner and member or treasurer? Can the examiner log in with the same link flow, and should their session last 30 days like a member's or 8 hours like a treasurer's?

**A.** The examiner can read every claim and change nothing. Their approve, reject, paid and add-member calls are refused. They can also read `/summary`, `/settings` and the export. An examiner isn't a treasurer. Submitting claims, holding two roles, how they log in and how long their session lasts I haven't thought about. Your call.

**Q45.** How are roles managed? Can POST /members create another treasurer or examiner? Can the treasurer and examiner flags be changed after creation (promote/demote), or is that out of scope for now? May a treasurer demote or remove other treasurers (with the last one still protected), and if not, who may? Should a removed or demoted person's existing session stop working at once?

**A.** `POST /members` can carry `"examiner": true` to add an examiner. The last treasurer can never be removed. Who makes or demotes treasurers I haven't thought about, the same as I said before. A removed person can't log in. Your call on the rest.

**Q46.** For removed members: should a login link request for a removed member's email return the same 404 as for an unknown email (accepting that it reveals who is or isn't a member)? If the email is later re-added via POST /members, should it be a fresh member with a new id and no access to old claims, or the old member restored with their id and claims? Is a removed member blocked from reading everything, including their own withdrawn or rejected claims?

**A.** A removed member can't log in or send new claims, though their claims stay and the group still owes them the money. Which answer the login request gets, and what happens if they're added back, I haven't thought about. Your call.

**Q47.** What goes in the 18:00 `digest` mail? Does 'claims waiting' mean only `submitted` claims or also approved-but-unpaid ones? Should it include claims from removed members, leave a treasurer's own claims off their digest, and count claims already approved by that treasurer and awaiting a second approval? Should a removed treasurer stop receiving digest and overdue mails, and should the examiner receive none? Should the mails list the claimant's name, amount, description and id (they go to treasurers only)?

**A.** The `digest` lists each waiting claim with its number and description. A claim over £100.00 with one approval is still waiting, so it's listed. Removed members' claims, a treasurer's own claims, removed treasurers and the examiner I haven't thought about. Your call.

**Q48.** Timing of scheduled mail: should the 18:00 digest follow UK time with daylight saving (Europe/London, 17:00 UTC in summer), and is that the only zone ever needed? Should the digest hour be a setting? If the server is down or the clock jumps (e.g. now.txt moved forward several days) past an 18:00 digest or a claim's 10-day overdue point, should it send the missed mail once on next run, one digest per missed day, just one for the current day, or skip it?

**A.** 18:00 is UK clock time, summer and winter, so Europe/London is right. A setting for the hour, and missed digests, I haven't thought about. Your call.

**Q49.** Overdue rules: does the 10-day clock start at the final approval (the second one for claims needing two)? Is the `overdue` mail truly once per claim ever, or may the clock restart and a new mail be sent if a claim is rejected and later re-approved (or rejected, resubmitted and re-approved)? Is it sent to every treasurer, including one whose own claim it is?

**A.** The ten days run from the approval that made the claim `approved`, which for a big claim is the second one. If it's rejected or paid before then, no mail goes. It's once per claim, to each treasurer, never to the member. A fresh clock after re-approval, and a treasurer's own claim, I haven't thought about. Your call.

**Q50.** Validation details: is the 60-day window counted inclusively from spent_on to the day of submission (60 days ago accepted, 61 refused), using UK-time days or UTC days? Is the receipt rule 'at or above £10.00 needs a non-blank receipt', and is the receipt shown on the claim? May `paid_on` be in the future or before the approval date? Should `reference` have any format or length limit? May I cap request body size (my plan: 64 KB, then 413) and the lengths of receipt, reason, reference and names (my plan: 500 characters)?

**A.** Days are counted in UK dates, and day 60 is still in time. A claim of £10.00 or more must say where its receipt is in `receipt`, and the claim shows it. Descriptions are at most 140 characters. Dates for `paid_on`, a format for `reference`, and the other caps I haven't thought about. Your call.

**Q51.** Who may see a claim's `history`: only the owning member, treasurers and examiners, or everyone who can see the claim? Should members see the names of the treasurers who acted and the reasons, or only status and reason? Should entries show `by` as the member id (my plan) rather than name or email, so removed or renamed people stay identifiable?

**A.** `by` is the member id, yes. Who else sees the history I haven't thought about. Your call.

**Q52.** Login links: may I limit requests per email and per client address (my plan: 5 per hour per email, then 429 with no mail sent)? Should a new link invalidate older unused links for the same email? Is it fine that links are only ever mailed to the member's own address, so a treasurer can log in by link without a password? Should the base URL `https://garden.example` be an environment variable (e.g. `LOGIN_BASE_URL`) with that as default?

**A.** Rate limiting is your call. Yes, asking for a new link ends that person's older unused links, so only the newest works. People ask three times and then click the oldest mail. Links for treasurers and the base URL I haven't thought about. Your call.

**Q53.** Mail handling: on a claim awaiting a second approval, does the first approver's `approved` mail go to the member at once or only after the final approval? If a mail cannot be written, how long should retrying continue, and should failed mails be kept somewhere visible (e.g. a pending folder in DATA_DIR) so a restart sends each exactly once? May I make the email wording and templates editable files under DATA_DIR?

**A.** On a claim needing two approvals, the member is told only after the second. A failed mail is tried again, at least once a minute, until it goes, and it goes once. Mail still waiting is kept through a restart, and where you keep it is up to you. Editable templates I haven't thought about. Your call.

**Q54.** What error shape do you want for refusals (e.g. a stable machine-readable `error` code plus a message) so the front-end can rely on it? Do you expect other claim types or fields soon besides mileage (e.g. categories or budget lines for the accounts), so I should leave the claim record open to extra fields?

**A.** Every refusal has `reason`, a plain sentence a member could be shown. When one input is at fault it also has `field` naming it, so the screen can put the message beside the right box. Yes, each claim has a `category` from a list in `categories.txt` beside `server.py`, which a treasurer can edit. The accounts are reported by category, and the committee adds one most years.
