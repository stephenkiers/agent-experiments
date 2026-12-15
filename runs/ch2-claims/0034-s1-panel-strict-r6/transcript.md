# Questions put to the client, and the client's answers

**Q1.** Should an ordinary member see only their own claims in GET /claims and GET /claims/{id}, with treasurers seeing everyone's, or can any logged-in member see every claim?

**A.** A member sees only their own claims, and treasurers see all of them. What people spend, and what they get turned down for, is their own business.

**Q2.** Which status changes are allowed? For example, submitted→approved or rejected and approved→paid only, with anything else (paying an unapproved claim, approving twice) refused with 409. Must a claim be approved before it is marked paid?

**A.** A member can withdraw their own claim while it's still submitted, with `POST /claims/{id}/withdraw`. It then shows as `withdrawn` and nothing more can happen to it. Yes, a claim has to be approved before it's marked paid. Ask me about specifics.

**Q3.** Can a treasurer approve, reject or mark as paid their own claim, or must another treasurer do it?

**A.** A treasurer can't approve their own claim; another treasurer has to. They buy more than anyone, and it mustn't look as if they pay themselves. Rejecting or paying their own I haven't thought about. Your call.

**Q4.** Are decisions final, or can a treasurer reverse them (reopen a rejected claim, reject after approving, undo a mistaken paid)? If not, should the member raise a new claim?

**A.** An approved claim can still be rejected, with a reason, until it's paid. Mistaken approvals happen. A paid claim is final, because once the money has gone the service can't get it back. A rejected claim isn't reopened by the treasurer. The member corrects it and sends it again with `POST /claims/{id}/resubmit`, and it keeps its number, so no new claim.

**Q5.** When a member is removed with DELETE /members/{id}, what happens to their existing claims (keep as history? still pay approved ones and email them?), their open claims, and do their sessions and unused login links stop working immediately?

**A.** Their claims stay. They can still be approved and paid, and the mails still go to that person's address, because the group still owes them the money. They can't log in or send new claims once they're removed.

**Q6.** Can a treasurer create other treasurers via POST /members with treasurer true, and demote one later? Can a treasurer be removed (including themselves), and must the group always keep at least one treasurer?

**A.** The last treasurer can't be removed, not even by themselves. With no treasurer nobody can approve anything or add a new one, and it would need you. With two, one can remove the other. Adding and demoting treasurers I haven't thought about. Your call.

**Q7.** How long should a login link stay valid, and should it be single-use? What should someone see if they click an expired or used link? (Proposed default: 15 minutes, single-use.)

**A.** Thirty minutes, and once only, not fifteen. This is about money, and half an hour is enough to find the email. What they see on a dead link I haven't thought about. Your call.

**Q8.** How long should a session last before the member must log in again (and should that be counted from login or from last use)? Should these durations be configurable? Should logging in again end older sessions?

**A.** A treasurer's session lasts 8 hours and a member's lasts 30 days, and `POST /logout` ends one at once. A treasurer may be on the shared laptop in the hall, while a member on their own phone shouldn't have to keep logging in. From login or from last use, making it configurable, and ending older sessions I haven't thought about. Your call.

**Q9.** If an email not in the member list requests a login link, should the service reply 200 exactly as for a member and send nothing, so membership cannot be guessed?

**A.** No. Tell them, with a 404 and a line saying to ask the treasurer, and send nothing. The membership list is pinned to the hall noticeboard, so it's no secret, and a silent 'check your email' leaves people waiting for a mail that never comes.

**Q10.** What rules apply to claim amounts: must they be above zero, is there a maximum, and should more than two decimals be refused or rounded?

**A.** It must be more than zero. The most is £500.00, which is the setting `largest_claim`, because anything bigger goes to a committee vote and is paid by invoice. A third decimal is refused, never rounded. Rounding someone's money without telling them is how a treasurer loses trust.

**Q11.** Should a spent_on date be refused if it is in the future or older than some limit? Is there any submission deadline, or should unpaid or old claims expire?

**A.** A future date is refused, and a claim has to come in within 60 days of the spend, counted in UK dates, so day 60 is still in time. That's the setting `claim_window_days`. Claims from last summer turn up after the accounts are closed. Expiring old or unpaid claims I haven't thought about. Your call.

**Q12.** Can a member edit or withdraw a claim before the treasurer has decided on it?

**A.** They can withdraw it while it's still submitted, with `POST /claims/{id}/withdraw`. People claim and then find the receipt was for the wrong thing. Editing before a decision I haven't thought about. Your call.

**Q13.** Is a rejection reason required when rejecting a claim?

**A.** Yes. A rejection with no reason, or a blank one, is refused. A bare 'rejected' just makes the member phone.

**Q14.** Should the rejection reason be visible to the claimant, both in the email and in the claim data?

**A.** Yes. The `rejected` mail carries the reason word for word, because that's what lets them fix it.

**Q15.** Should every decision be recorded (who approved, rejected or paid and when, e.g. approved_by, decided_at, paid_at), stored with the claim and visible to the claimant and screens?

**A.** Yes. The claim carries a `history`, a list of `{at, by, what}` entries for each step, so you can see who did what and when. The examiner asks that every year.

**Q16.** Which other events should send email beyond approved, rejected and paid? For example, should the treasurer be emailed on each new claim, and should the member get a confirmation of receipt?

**A.** No mail to treasurers when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing the claims waiting, and nothing on a day with none. After the plant sale twenty claims come in an hour. A receipt confirmation to the member I haven't thought about. Your call.

**Q17.** Should reminders be sent to the treasurer for claims left undecided, or for approved but unpaid claims? If so, after how many days and how often, only once per claim, and how should reminders missed while the server was down be handled?

**A.** Undecided claims are covered by the daily 18:00 `digest`. When a claim has been approved for 10 days and still isn't paid, each treasurer gets one mail of kind `overdue` naming it, once per claim, and the member isn't sent it. Approving feels like finishing and the transfer gets forgotten. What to do about ones missed while the server was down I haven't thought about. Your call.

**Q18.** Should GET /claims support filtering by status or member, sorting (e.g. newest first) and paging, and will the accounts need an export such as CSV?

**A.** Yes to a status filter, `GET /claims?status=approved`, and every list is oldest first, not newest, because claims are paid in the order they came in. Member filter and paging I haven't thought about. Yes to an export: `GET /export/claims.csv` with exactly the columns `number,member,category,spent_on,amount,status,paid_on,reference`, for treasurers and the examiner only.

**Q19.** What should the emails contain? Should they show who decided, the amount and the description so the member knows which claim it is, or only a claim reference in case emails are read by others?

**A.** The subject of the `approved`, `rejected` and `paid` mails has the claim's number and the amount written like `£37.25`. 'Your claim was approved' three times over tells nobody anything. The rest I haven't thought about. Your call.

**Q20.** Do claims need receipts or attachments (photos, PDFs), now or later, so the claim should leave room for them?

**A.** No files. A claim of £10.00 or more must say in words where its receipt is, in a short text field `receipt`, like 'paper, in the green tin'. Under that, no receipt is asked for. Nobody keeps the receipt for a ball of twine.

**Q21.** Should duplicate claims (same member, amount, description and date) be refused, flagged, or accepted, for example a double-click within minutes?

**A.** Refused, with a 409 and `duplicate_of` naming the first claim, as long as the first isn't rejected or withdrawn. Paying twice is the mistake that's hard to undo.

**Q22.** Should adding a member with an email that already exists be refused with 409, and should emails be compared case-insensitively?

**A.** I haven't thought about that. Your call.

**Q23.** Should marking a claim paid record details such as payment date, method or bank reference, and should the paid email include them?

**A.** The treasurer must give the bank `reference`, and may give `paid_on`; without it, it's today. The claim shows both and the `paid` mail carries the reference. Without it nobody can match a claim to the bank statement.

**Q24.** If the server restarts or crashes, must all members, claims, sessions, login tokens and pending emails survive? Is plain files under DATA_DIR (with login tokens and sessions stored hashed) fine, or is a move to a real database likely so storage should sit behind an interface?

**A.** Yes, it all has to survive a restart, including mail still waiting. Keep each claim as its own readable file, `DATA_DIR/claims/<number>.json`, updated on every change, so the examiner or the next treasurer can open one claim without the program. The rest is up to you.

**Q25.** If two approvals arrive at the same moment (a double-click or two treasurers), should the second be refused with 409 and only one email sent?

**A.** I haven't thought about that. Your call.

**Q26.** Should login requests and attempts be rate-limited per address or client to prevent abuse and email flooding, and at what level (e.g. 5 per hour per address)?

**A.** I haven't thought about that. Your call.

**Q27.** If writing an email file fails (disk full, permissions), should the claim status change still go through with the email retried later, or should the whole action fail?

**A.** The action still goes through. The mail waits and is tried again at least once a minute until it goes, and it goes once. Otherwise nobody knows which approvals need doing again.

**Q28.** Are there limits on request body size and on the length of descriptions and rejection reasons (e.g. 64 KB body, 1000 characters)?

**A.** A description is at most 140 characters; that's the width of the column in the spreadsheet. The rest I haven't thought about. Your call.

**Q29.** Should there be a limit on how many open claims or how much total a member can have outstanding at once?

**A.** I haven't thought about that. Your call.

**Q30.** Is there a spending limit or approval threshold (e.g. claims over £X need two approvers), or might such rules be added later?

**A.** A claim over £100.00 needs two different treasurers to approve it; £100.00 exactly needs one. It's the same as the bank mandate. The limit is the setting `second_approval_over`.

**Q31.** Should claim states and transitions be easy to extend (e.g. 'queried', 'cancelled', 'part-paid'), or is the flow fixed?

**A.** I haven't thought about that. Your call.

**Q32.** Are amounts only in pounds sterling, or might other currencies be needed?

**A.** Pounds and pence only.

**Q33.** Will there be more roles than member and treasurer later (e.g. auditor, chair)?

**A.** Yes, a third: the independent examiner, added with `"examiner": true`. They can read every claim and change nothing. Today the yearly examination means printing everything.

**Q34.** Is it OK to log requests to stdout/stderr without any login tokens or session values in them?

**A.** I haven't thought about that. Your call.

**Q35.** Might notifications later go through another channel (SMS, chat) instead of or alongside email, so should delivery be pluggable?

**A.** How mail is sent will change. When `MAIL_COMMAND` is set, hand each mail to that command as JSON on its standard input, and write nothing to the outbox. We're moving to the web host's mail service next year.

**Q36.** Should the email wording be editable by the group without code changes (templates in files), or is fixed text fine?

**A.** I haven't thought about that. Your call.

**Q37.** For a claim over £100.00 that needs two treasurers: does its status stay 'submitted' until the second approval, with the 'approved' mail sent only then? Must the two approvers differ from each other and from the claimant? If the claim is rejected after one approval, or rejected and resubmitted, are the earlier approvals cleared so it starts fresh? Should a rejection or a withdrawal send a mail, and is it the same 'rejected' kind?

**A.** Yes, it stays `submitted` after the first approval, and the `approved` mail goes only after the second. The two approvers must be different treasurers, and if a treasurer sent the claim in, both approvals must come from other treasurers. It's the bank mandate: two signatures over £100. Earlier approvals don't carry over when a rejected claim is sent again, so it starts fresh. A rejection sends the `rejected` mail with the reason word for word; a mail on withdrawal I haven't thought about, your call.

**Q38.** When a rejected claim is resubmitted, does it go back to 'submitted'? May the member change amount, description, spent_on and receipt, or only resend as is? Are the 60-day window, duplicate rule and amount rules re-checked on the new values, and is the window counted from today or from the original spend date?

**A.** Yes, it goes back to `submitted` and keeps its number. With `POST /claims/{id}/resubmit` they may change `amount`, `description`, `spent_on`, `receipt`, `category` or `miles`, and whatever isn't sent stays as it was. The 60 days aren't counted again, and sending a rejected claim again isn't a duplicate. Re-checking the amount rules on the new values I haven't thought about. Your call.

**Q39.** Can a treasurer approve, reject or mark paid their own claim? (Proposals vary: no approving or paying their own but rejecting allowed, or another treasurer needed for reject too.) Does a treasurer's own claim over £100.00 need two other treasurers, and is a claim stuck if there is only one treasurer until another is added? May the same treasurer approve and later mark it paid?

**A.** A treasurer can't approve their own claim; another treasurer has to, and over £100.00 both approvals must come from other treasurers. It mustn't look as if they pay themselves. So with only one treasurer it waits until another is added. Rejecting or paying their own, and the same treasurer approving then paying, I haven't thought about. Your call.

**Q40.** How does the examiner work? Is the examiner a member who logs in with the same emailed link (what session length?), created via POST /members with "examiner": true? Can they see all claims and download the CSV (and are members refused the CSV with 403)? Is the examiner strictly read-only, or can they also be a treasurer or submit claims?

**A.** The examiner is added with `POST /members` carrying `"examiner": true`. They can read every claim, `/summary`, `/settings` and the export, and change nothing, so their approve, reject, paid and add-member calls are refused, and a member asking for the CSV is refused. An examiner isn't a treasurer. How they log in, their session length, and whether they can send claims I haven't thought about. Your call.

**Q41.** CSV export: is 'number' the claim id, and are claim ids plain integers counting up from 1, never reused, also used for the file name in DATA_DIR/claims? What does 'member' contain (id, name or email)? Where does 'category' come from (a field members send? free text or fixed list? required?) or should it be blank? Should 'paid_on' and 'reference' be blank for unpaid claims, and are withdrawn and rejected claims included?

**A.** `number` is the claim's `id`, a string of the year and a count, like `2027-001`. The count starts again each calendar year, a number is never used twice, and it's the file name in `DATA_DIR/claims`. It matches the paper forms. `member` is the member's name. `category` is the claim's `category` field, from the list in `categories.txt` beside `server.py`; with none it's `other`, and anything not on the list is refused. `paid_on` and `reference` are empty until it's paid. There's one row per claim, oldest first, so withdrawn and rejected ones are in too.

**Q42.** Input rules: is the duplicate check on description case-insensitive and whitespace-trimmed? Is receipt required and non-blank at exactly £10.00 or more (not £9.99)? What maximum lengths apply to description, receipt and rejection reason, and what request body size cap? Is 'today' for the 60-day window and future-date check the UK local date, and may paid_on be in the future or before approval?

**A.** Yes, descriptions are compared ignoring capitals and spaces at the ends. Yes, the `receipt` is needed at £10.00 or more and not at £9.99; that's the setting `receipt_from`. A description is at most 140 characters, the width of the spreadsheet column; other lengths and the body size I haven't thought about. Days are counted in UK dates. Whether `paid_on` can be in the future or before approval I haven't thought about. Your call.

**Q43.** Who may add or remove members, and may a treasurer create other treasurers or examiners via POST /members? Do you need an endpoint to promote or demote roles after creation, or only creation and removal (keeping at least one treasurer)? Can a member hold several roles at once, and should emails be matched case-insensitively with a duplicate on POST /members refused with 409?

**A.** Treasurers add and remove members, and an examiner is added with `"examiner": true` on `POST /members`. The examiner isn't a treasurer, and the last treasurer can't be removed. Making treasurers, promoting or demoting, several roles, and matching emails or refusing duplicates I haven't thought about. Your call.

**Q44.** When a member is removed or demoted, should their sessions and unused login links stop working immediately, with role checks made live on every request? Should their login request get the same 404 'ask the treasurer' as an unknown address? Can the email be re-added later, as a new member id? Do their submitted claims stay open for approval and payment, stay visible to them, and still trigger approved/rejected/paid mails? Should a mail already queued be sent unchanged?

**A.** A removed member can't log in or send new claims. Their claims stay, can still be approved and paid, and the `approved`, `rejected` and `paid` mails still go to their old address, because the group still owes them the money. Demotion, how their login request is answered, and re-adding them I haven't thought about. Your call.

**Q45.** Login links: should requests be limited (proposal: 5 per address per hour, answered with 429, counting only known members), and should repeated attempts on a bad token be limited too? Does a second link request cancel the first, or can both be used within 30 minutes? Does logging in again end older sessions?

**A.** A second request ends the first: only the newest unused link works. People ask three times and then click the oldest mail. Rate limits, bad-token attempts and ending older sessions I haven't thought about. Your call.

**Q46.** Is the 'overdue' 10 days counted from the final approval (the second one for claims over £100.00), as exactly 240 hours or by UK calendar date? If a claim is approved, rejected, then approved again, does the 10 days restart from the latest approval?

**A.** The ten days run from the approval that made the claim `approved`, so the second one over £100.00, and from the latest such approval if it was rejected and approved again. If it's rejected or paid first, no `overdue` mail goes. Calendar date against hours I haven't thought about.

**Q47.** For the 18:00 UK digest: does it list all claims still in 'submitted' status (including those with one of two approvals), oldest first, go to every current treasurer (including a claimant of a listed claim), and get skipped when the list is empty? Is it acceptable for digest and overdue mails to show claimant name, amount and number?

**A.** It lists every claim still waiting, including one over £100.00 with one approval, with each claim's number and description. Each treasurer gets one, and there's no mail on a day with nothing waiting. The order, treasurers who are the claimant, and what else it shows I haven't thought about. Your call.

**Q48.** If the server is down at 18:00 or at the 10-day overdue moment, should the missed digest or overdue mail be sent once on next start, or skipped? Should one scheduler record what it has already sent so nothing is duplicated or silently dropped?

**A.** I haven't thought about that. Your call.

**Q49.** How should settings (largest_claim, claim_window_days, second_approval_over, overdue days, digest time, session lengths) be supplied: environment variables, a file in DATA_DIR, or fixed defaults in one place? Should the email wording live in one templates file so the group can reword it?

**A.** The limits are settings a treasurer changes without a developer, through `GET /settings` and `PUT /settings`: `receipt_from`, `second_approval_over`, `claim_window_days`, `largest_claim` and `mileage_rate`. A change applies at once and is kept. The committee votes on them at the annual meeting. The overdue days, digest time, session lengths and email wording I haven't thought about. Your call.

**Q50.** MAIL_COMMAND: is it run through a shell or as a single executable split without a shell, and does it receive the same JSON (to, subject, body, kind)? Does a non-zero exit count as unsent and retry every minute like outbox failures? May the login token appear in the mail body only, never in logs?

**A.** Yes, the command gets one JSON object on standard input with `to`, `subject`, `body` and `kind`, the same as an outbox file. A non-zero exit means the mail failed, and it waits and is tried again like any other until it goes, once. Shell or not is up to you. Keeping tokens out of logs I haven't thought about.

**Q51.** What error shape and wording should refusals have (proposal: JSON {"error": code, "message": plain sentence} with 400/403/404/409), and should a member asking for someone else's claim get 404 rather than 403? Also: may claim files, tokens and sessions be stored owner-only with tokens hashed, should the CSV prefix cells starting with =, +, - or @ against formula injection, and should claim history show only a member id for the treasurer in 'by'?

**A.** Every refusal has `reason`, a plain sentence a member could be shown, and `field` naming the input when one is at fault, so the screen can put it by the right box. Another member's claim gets exactly the same 404 and words as one that doesn't exist, since numbers run in order. `by` in the history is a member id. Storage and hashing are up to you; the CSV formulas I haven't thought about.
