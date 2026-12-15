# Questions put to the client, and the client's answers

**Q1.** Who can see which claims: may a regular member see only their own claims in GET /claims and GET /claims/{id} (with treasurers seeing all), or can any logged-in member see every member's claims? If members see only their own, should asking for someone else's claim return 403 or 404?

**A.** A member sees only their own claims, and treasurers see all of them. What people spend, and what they get turned down for, is their own business. If a member asks for someone else's claim, give exactly the same 404 and the same words as for a claim that doesn't exist. Claim numbers run in order, so a different answer would tell them someone else claimed.

**Q2.** Can a treasurer approve, reject or mark paid their own claim, or must another treasurer do it? If there is only one treasurer, may they handle their own claims?

**A.** A treasurer can't approve their own claim. Another treasurer has to, even if there is only one treasurer, because it must never look as if they pay themselves. I haven't thought about rejecting or marking paid their own. Your call.

**Q3.** Which claim status transitions are allowed? For example, is submitted→approved/rejected and approved→paid the only path, never submitted→paid? What should happen on any other attempt (e.g. approving an already approved, rejected or paid claim): a 4xx error or an ignored 200?

**A.** A member can withdraw their own claim while it's still `submitted`, with `POST /claims/{id}/withdraw`. After that it shows as `withdrawn` and nothing more can happen to it. Ask me about specifics. As for 4xx or 200 on a repeated or wrong step, I haven't thought about that. Your call.

**Q4.** Can a decision ever be reversed or corrected (approved→rejected, undoing a paid mark, a rejected claim becoming approved)? If so, who may do it and under what conditions, or are rejected and paid claims final?

**A.** An approved claim can still be rejected by a treasurer, with a reason, until it's paid. Approvals by mistake happen. A paid claim is final, because once the money has left the service can't get it back. A rejected claim can be corrected and sent again by its member with `POST /claims/{id}/resubmit`, and it keeps its number.

**Q5.** When a member is deleted via DELETE /members/{id}, what happens to their open claims (submitted, or approved but unpaid)? Are they kept and still processable and payable (with the 'paid' email still sent), auto-rejected or frozen, or must deletion be refused? Should their claim history be kept for the accounts?

**A.** Their claims stay. They can still be approved and paid, and the mails still go to that person's address. They left the group, but the group still owes them the money. Their name still shows in the export.

**Q6.** When a member is deleted, should their existing sessions and unused login links stop working immediately (401)?

**A.** Yes. A removed member can't log in or send new claims.

**Q7.** Can there be more than one treasurer? Can POST /members create other treasurers (treasurer: true), can an existing treasurer promote or demote other members later, and is there a maximum number? Do you want a specific endpoint for handing over the role?

**A.** Yes, there are usually two or three treasurers. I haven't thought about promoting, demoting, a maximum or a handover call. Your call.

**Q8.** Should the system refuse to delete or demote the last remaining treasurer? Can a treasurer delete themselves, and what happens to their role and sessions if so?

**A.** Yes, the last treasurer can't be removed. With no treasurer nobody could approve or add one, and fixing it would need the developer. With two, one can remove the other or themselves. I haven't thought about what happens to their sessions. Your call.

**Q9.** If a treasurer is demoted or removed, should their sessions lose treasurer powers immediately or only at next login? Should claims waiting in the queue be flagged or reassigned, or does any remaining treasurer simply handle the whole queue?

**A.** I haven't thought about that. Your call.

**Q10.** How long should a login link stay valid, and is it single-use? What should happen when it is used twice, used after expiry, or when a newer link has been requested for the same email (does the older one stop working)? (One proposal: 15 minutes, single-use.)

**A.** Thirty minutes, and it works once only. This is about money, and half an hour is enough to find the email. Used twice or after that, it's refused. Asking for a new link ends the older unused ones, so only the newest works. People ask three times and then click the oldest mail.

**Q11.** How long should a session last before it expires (401), and does it renew? Does logging in again invalidate earlier sessions, and is there a limit on active sessions per member? (One proposal: 12 hours, no renewal.)

**A.** A treasurer's session lasts 8 hours, because they may use the shared laptop in the hall. A member's lasts 30 days, so they don't have to log in again each time on their own phone. `POST /logout` ends a session at once. I haven't thought about renewal or limits. Your call.

**Q12.** Should POST /login/request for an email that is not a member (or is a deleted member) give the same reply as for a member (200, no email sent) so membership cannot be probed, or return an error?

**A.** Tell them, with a 404 and a line saying to ask the treasurer, and send no mail. The membership list is pinned to the hall noticeboard, so it's no secret. A silent "check your email" leaves people waiting for a mail that never comes.

**Q13.** Should login requests be rate-limited per email and per client (e.g. max 5 per hour per email, replying 429) to prevent mail flooding, and should repeated failed token attempts be throttled? Is there any per-member daily email limit, or should every event always send an email?

**A.** I haven't thought about that. Your call.

**Q14.** What amount values are valid? Please confirm whether positive only, a minimum, at most two decimals, and how to treat inputs like '12.5', '12', '0.00', '-5', '1e3', ' 12.50 ' and '12.505' (reject or normalise to 2 decimals).

**A.** Take amounts the way people write them: a leading `£`, no decimals or one, and spaces around. So '12.5' becomes `12.50`, '12' becomes `12.00`, and ' 12.50 ' becomes `12.50`. A third decimal like '12.505', a comma, or words like '1e3' are refused, never rounded. Zero and negative amounts are refused.

**Q15.** Is there a maximum claim amount (e.g. £10,000)? What should happen above it or above some threshold: refuse with 4xx, accept but flag, or require extra steps such as a second approver?

**A.** Yes, £500.00 is the most for a single claim, and anything bigger is refused. Bigger sums go to a committee vote and are paid by invoice. Make it a setting called `largest_claim`. Separately, anything over £100.00 needs two different treasurers to approve it, like the bank mandate. That one is the setting `second_approval_over`.

**Q16.** Is a receipt or proof of purchase required, and should the service store a receipt reference or file with a claim?

**A.** A claim of £10.00 or more must say where its receipt is, as a short text field `receipt`, like "paper, in the green tin". Under that, no receipt is asked for, because nobody keeps the receipt for a ball of twine. It's words, not a file. The limit is the setting `receipt_from`.

**Q17.** What should be refused for spent_on: a date in the future relative to the clock, a malformed or impossible date (e.g. 2027-02-30), or a date older than some limit (e.g. 90 days, 6 or 12 months)? What limit do you want?

**A.** A claim must be sent within 60 days of the spend date, counted in UK dates, and day 60 is still in time. A future date is refused, and so is an impossible one. Claims from last summer otherwise turn up after the accounts are closed. Make it the setting `claim_window_days`.

**Q18.** Are empty, whitespace-only or missing description fields refused with 400? What maximum length applies to description and reject reason, and should longer text be refused?

**A.** An empty description is refused. A description is at most 140 characters, and longer is refused, because that's the width of the column in the spreadsheet. I haven't thought about a length for the reject reason. Your call.

**Q19.** Is a reason required when rejecting (empty or missing refused)? Should it be shown on the claim and included in the rejection email to the member?

**A.** Yes, a reason is required, and a missing or blank one is refused. The `rejected` mail carries it word for word. A bare "rejected" just makes the member phone, and the reason is what lets them fix it.

**Q20.** Can a member withdraw or edit their own claim while it is still 'submitted'? May a rejected claim be edited or resubmitted by the member?

**A.** A member can withdraw their own claim while it's `submitted`, with `POST /claims/{id}/withdraw`. A rejected claim can be corrected and sent again with `POST /claims/{id}/resubmit`, and it keeps its number. Most rejections are a wrong amount or a missing receipt. I haven't thought about editing a claim that's still submitted. Your call.

**Q21.** Should treasurers be emailed when a new claim is submitted, and if there are several treasurers, should all of them receive it? Who else should receive notification emails?

**A.** No mail when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing the claims waiting, and nothing on a day with nothing waiting. After the plant sale twenty claims come in an hour. The member gets a mail when their claim is approved and when it's paid.

**Q22.** If the email in TREASURER_EMAIL changes between restarts or the server restarts with existing data, should the new address become an additional treasurer, replace the old one, or be ignored? Should data persist across restarts?

**A.** Data must survive a restart. I haven't thought about a changed `TREASURER_EMAIL`. Your call.

**Q23.** Should duplicate member emails be refused (409), compared case-insensitively and with surrounding whitespace trimmed (also for login requests)?

**A.** I haven't thought about that. Your call.

**Q24.** Can a removed member be re-added later with the same email, and do they get their old id and claims back or start fresh?

**A.** I haven't thought about that. Your call.

**Q25.** Should the paid step record anything, such as payment date, method or reference? Can a claim be paid for less than the approved amount (partial payments), or is paid always the full amount?

**A.** The treasurer must give the bank reference, called `reference`. They may give the date it was paid, `paid_on`, which is today if not given. The claim shows both, and the `paid` mail carries the reference. Without the reference nobody can match a claim to the bank statement. I haven't thought about partial payments. Your call.

**Q26.** Should the treasurer be allowed to change the amount when approving (e.g. approve a lower amount), and if so should the member be told?

**A.** I haven't thought about that. Your call.

**Q27.** Should GET /claims support filtering (e.g. by status or member, such as all approved but unpaid, to prepare payments), ordering with a default order, and pagination or a limit? Is there a cap on the number of members (about 80 expected)?

**A.** Yes, `GET /claims?status=approved` gives only those. Every list is oldest first, by when the claim was sent in, since claims are paid in the order they came. I haven't thought about pagination or a cap on members. Your call.

**Q28.** Should claims that sit too long be handled by timed work: a reminder email to the treasurer or member, or automatic expiry for submitted claims never decided or approved claims never paid? If so, after how many days and what exactly happens?

**A.** When a claim has been approved for 10 days and still isn't paid, each treasurer gets one mail of kind `overdue` naming the claim, once per claim. The member isn't sent it. Approving feels like finishing, the transfer gets forgotten, and the member is too polite to ask. I haven't thought about expiring claims. Your call.

**Q29.** Should duplicate claims from the same member (same amount, description and date) be refused, and how is a duplicate defined?

**A.** Yes, refuse it with a 409 and `duplicate_of` naming the first claim's id. A duplicate is the same member, amount, spend date and description, ignoring capitals and spaces at the ends, while the first isn't rejected or withdrawn. People press the button twice, and paying twice is hard to undo.

**Q30.** Should there be a limit on the number of open claims per member, or on the total amount a member can claim per period (month or year)? What happens when a new claim would exceed it?

**A.** I haven't thought about that. Your call.

**Q31.** Is there a group-wide budget or total cap on approved or paid claims (per month or year) that should block approval when it would be exceeded?

**A.** I haven't thought about that. Your call.

**Q32.** Should the server keep an audit trail of who approved, rejected or paid each claim and when, visible to the treasurer (e.g. as extra fields on the claim)?

**A.** Yes. Each claim carries its `history`, a list of `{at, by, what}` entries for each step. The examiner asks every year who approved what and when.

**Q33.** Should a member's email address and name be visible to other members, or only to the treasurer?

**A.** I haven't thought about that. Your call.

**Q34.** Should emails to members avoid including claim descriptions (which may contain personal details), or is including them fine?

**A.** I haven't thought about that. Your call.

**Q35.** Are these status codes OK: 404 unknown claim id, 403 wrong role, 400 invalid body, 409 invalid state change?

**A.** I haven't thought about that. Your call.

**Q36.** If an email cannot be written to the outbox (e.g. disk problem) after a status change, should the status change still stand, or should a claim change and its email be one all-or-nothing step?

**A.** The status change stands. The mail waits and is tried again at least once a minute until it goes, and it goes once. Otherwise approvals fail when the mail is down, and nobody knows which ones to redo.

**Q37.** Should two simultaneous requests on the same claim (e.g. approve and reject at the same moment) be guaranteed so only one wins? Is serialising all changes with a lock acceptable?

**A.** Yes, only one wins. Two treasurers marking the same claim paid at once must pay it once, with one change and one mail, and nothing lost if the server stops hard just after. How you do that is up to you.

**Q38.** What should happen if now.txt contains an invalid time or the clock moves backwards: keep the last valid time, or just use the new value?

**A.** I haven't thought about that. Your call.

**Q39.** Should claim and member ids be integers or strings, can ids be reused after deletion, and is the member name required or may it be empty?

**A.** A claim's id is a string of the year and a count, like `2027-001`. The count starts again each calendar year, and a number is never used twice. It matches the paper forms in the treasurer's folder. I haven't thought about member ids or names. Your call.

**Q40.** Is it OK that the login token appears only in the emailed link and that tokens and sessions are stored hashed on disk?

**A.** That's up to you.

**Q41.** For a claim over £100.00 that needs two different treasurers: after the first approval, should the status stay `submitted` (with the first approver recorded in `history`), and should the member's `approved` mail go only after the second approval? And if the same treasurer approves twice, should that be refused with a 409?

**A.** Yes, after the first approval it stays `submitted`, and the member gets the `approved` mail only after the second one. Record the first one in `history` as `first approval`. If the same treasurer approves again, nothing changes. I haven't thought about whether that's a 409 or not. Your call.

**Q42.** A treasurer cannot approve their own claim. If a treasurer sends in a claim over £100.00 and only one other treasurer exists, it can never get two approvals. Should it stay stuck until a third treasurer is added, or should the one other treasurer's approval be enough in that case?

**A.** It stays stuck until there's another treasurer. Both approvals have to come from treasurers other than the one who sent it in, otherwise it looks as if they're paying themselves.

**Q43.** If a claim over £100.00 has one approval and is then rejected (or rejected and resubmitted), or an approved claim is rejected, are the earlier approvals thrown away so that two fresh approvals are needed?

**A.** Yes. When a rejected claim is sent again, earlier approvals don't carry over, so it needs fresh approvals.

**Q44.** If a treasurer gives the first approval on a claim over £100.00 and is then removed or demoted before the second approval, should their approval still count, or must two currently serving treasurers approve?

**A.** I haven't thought about that. Your call.

**Q45.** When a member resubmits a rejected claim, may they change the amount, description, spend date and receipt? Are all the limits (`largest_claim`, `receipt_from`, the 60-day window, duplicate check) checked again? Is the 60-day window counted from the resubmit date or from the original spend/send-in date? Does the claim keep its original place in the oldest-first order?

**A.** They may change `amount`, `description`, `spent_on`, `receipt`, `category` or `miles`, and anything not sent stays as it was. The 60 days aren't counted again, and a resubmitted claim isn't a duplicate of itself. I haven't thought about the other limits or its place in the order. Your call.

**Q46.** May a removed member still withdraw or resubmit their existing claims, or should this be refused with 401/403 because their sessions are dead?

**A.** No. A removed member can't log in, so they can't do anything with their claims themselves. Their claims still stay and can be approved and paid by a treasurer. The exact status code is your call.

**Q47.** What must be true before a claim can be marked paid? Does it need `approved` status with all required approvals done (otherwise 409)? Should `paid` be refused with 400 if `reference` is blank or `paid_on` is in the future or before the spend date? Is the claim `amount` fixed once submitted, so that the paid amount always equals the full claim amount?

**A.** Marking paid needs the bank reference, `reference`, and is refused without it, because otherwise nobody can match the claim to the bank statement. `paid_on` is optional and defaults to today. I haven't thought about the other checks or partial payments. Your call.

**Q48.** May the treasurer who approved a claim also be the one who marks it paid, or must the payer be a different treasurer when another is available?

**A.** I haven't thought about that. Your call.

**Q49.** In the 18:00 digest, does 'claims waiting' mean only `submitted` claims awaiting a decision, or also approved-but-unpaid claims? Should it include claims waiting for a second approval, or only those the receiving treasurer can still act on? Should a treasurer's own claims be left out of their own digest? Should the `digest` and `overdue` mails list claim amounts or only claim ids and member names?

**A.** Waiting means claims still `submitted`, including one over £100.00 that has only its first approval. The `digest` lists each one by its number and description. I haven't thought about approved-but-unpaid claims, leaving out a treasurer's own claims, or amounts. Your call.

**Q50.** If the server was down at 18:00 UK time or the clock jumps past several 18:00 times, should each treasurer get one digest per missed day, or a single digest the first time it runs after 18:00 on each UK day?

**A.** I haven't thought about that. Your call.

**Q51.** Is the 10-day overdue clock counted from the final approval (the second one for claims over £100.00), and does it stop or reset if the claim is later rejected and then approved again?

**A.** Yes, it runs from the approval that made the claim `approved`, so for a claim over £100.00 that's the second one. If the claim is rejected or paid before the ten days are up, no `overdue` mail goes. I haven't thought about a claim that is approved again later. Your call.

**Q52.** How are the settings `largest_claim`, `second_approval_over`, `receipt_from` and `claim_window_days` supplied (environment variables in capitals, a config file in DATA_DIR, or fixed defaults of 500.00, 100.00, 10.00 and 60)? When a setting changes, should it apply only to new claims and not to claims already in the system?

**A.** They're settings a treasurer can change without a developer, through `GET /settings` and `PUT /settings`. They start at 500.00, 100.00, 10.00 and 60, and money values are strings like `"10.00"`. The committee votes on them at the annual meeting. A change applies at once and is kept through a restart. The two-approval limit is checked when the approval is given, against the setting as it is then.

**Q53.** Please confirm the boundaries: exactly £500.00 is accepted, exactly £100.00 needs only one treasurer (since the rule says 'over'), and exactly £10.00 needs a receipt. Should the 60-day window and the 'future date' checks use the UK date at the moment of the call, taking BST into account?

**A.** Yes to all three: £500.00 is taken, £100.00 needs one treasurer, and £10.00 needs a receipt. Days are counted in UK dates, summer and winter, and day 60 is still in time.

**Q54.** Should the server enforce any of these extra limits: a cap on the total a single member may have in open (submitted or approved, unpaid) claims (e.g. £500.00; otherwise no cap), a maximum length for `receipt` text (and is it still required on resubmit at £10.00 or more), and rate limits of 5 login-link requests per email per hour (429 above that) and about 10 failed token attempts per hour?

**A.** I haven't thought about any of those. Your call.
