# Questions put to the client, and the client's answers

**Q1.** Should ordinary members see only their own claims in GET /claims and GET /claims/{id}, with treasurers seeing all, or should everyone logged in see everyone's claims? Could this change later?

**A.** A member sees only their own claims, and treasurers see all of them. What people spend, and what they get turned down for, is their own business. Whether that changes later, I haven't thought about.

**Q2.** Can a treasurer approve, reject or mark paid their own claim, or must a different treasurer do it (bearing in mind there is only one treasurer at first)?

**A.** A treasurer can't approve their own claim. Another treasurer has to, because they buy more than anyone and it mustn't look as if they pay themselves. Reject, paid and the one-treasurer start I haven't thought about. Your call.

**Q3.** Which claim status changes are allowed? For example submitted→approved/rejected and approved→paid only, with anything else refused (409), including paid before approval and repeating the same action. Should paid be final?

**A.** Roughly that. The one thing I'd add is that a member can withdraw their own claim while it's still submitted. It then shows as `withdrawn` and nothing more can happen to it. Ask me about specifics.

**Q4.** Can a treasurer undo or correct a decision (reopen a rejected claim, change approved to rejected or the reverse, un-mark paid), and can a rejected claim be resubmitted?

**A.** An approved claim can still be rejected, with a reason, up until it's paid. Approvals by mistake happen. A paid claim is final, because once the money has gone the service can't get it back. A rejected claim can be corrected and sent again by its member with `POST /claims/{id}/resubmit`, and it keeps its number. Turning a rejection back into an approval I haven't thought about.

**Q5.** When a member is removed (DELETE /members/{id}), what happens to their existing claims (kept as history, still payable, cancelled or deleted), their open sessions and login links, and can the same email be re-added later?

**A.** Their claims stay, and can still be approved and paid. The mails still go to that person's address, because they left the group but we still owe them the money. They can't log in or send new claims. Re-adding the same email I haven't thought about. Your call.

**Q6.** Can a treasurer make other members treasurers or demote them, and should the last treasurer (or the one set by TREASURER_EMAIL) be protected from removal?

**A.** The last treasurer can't be removed. With no treasurer nobody can approve or add one, and it would need you. Promoting and demoting I haven't thought about. Your call.

**Q7.** How long should a login link stay valid, and should it be single-use?

**A.** Thirty minutes, and once only. This is about money, and half an hour is enough to find the email.

**Q8.** How long should a session last before the member must log in again, and should logging out or removal end sessions immediately?

**A.** A treasurer's session lasts 8 hours, because they may be on the shared laptop in the hall. A member's lasts 30 days on their own phone. `POST /logout` ends a session at once, and a removed member can't log in.

**Q9.** Should a login request for an unknown or removed email give the same reply as a known one (200, no email sent) so nobody can discover who is a member?

**A.** No. Tell them the address isn't on the list, with a 404 and a line telling them to ask the treasurer, and send no mail. The membership list is pinned to the hall noticeboard anyway, and a silent 'check your email' leaves people waiting for a mail that never comes.

**Q10.** Must members, claims, sessions, pending login links and queued emails survive a server restart or crash?

**A.** Yes, everything should survive a restart, including mail that's still waiting to go.

**Q11.** What are the limits on a claim amount: must it be greater than zero, is there a maximum, which formats are accepted (e.g. '12.5', '1,000', 'abc'), and is it pounds only?

**A.** Above zero, and no more than £500.00. Anything bigger goes to a committee vote and is paid by invoice. Call that setting `largest_claim`. Take amounts the way people write them, like `£12.5`, `7` or with spaces around, and show them back as `12.50`. A comma, a third decimal or words are refused, never rounded. It's pounds only.

**Q12.** What limits apply to the spent_on date: may it be in the future, and how old may it be (e.g. no more than X days or months)?

**A.** A future date is refused. A claim must come in within 60 days of the spend, and day 60 is still in time, counted in UK dates. Call the setting `claim_window_days`. Claims from last summer turn up after the accounts are closed.

**Q13.** Should rejecting require a non-empty reason, and should the reason be shown on the claim and in the email to the member?

**A.** Yes, a reason is required and a blank one is refused. The `rejected` mail carries it word for word. A bare 'rejected' makes the member phone.

**Q14.** Should treasurers be emailed when a new claim is submitted, or only members?

**A.** No mail to treasurers when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time listing the claims waiting, mail kind `digest`, and nothing on a day with nothing waiting. After the plant sale twenty claims come in an hour.

**Q15.** Can a member edit or withdraw a claim after submitting it, and until which status?

**A.** A member can withdraw their own claim while it's still `submitted`, with `POST /claims/{id}/withdraw`. People find the receipt was for the wrong thing. Editing a claim in flight I haven't thought about.

**Q16.** Is a receipt or proof of purchase required or supported (an uploaded file, a link or reference, or just the description)?

**A.** A claim of £10.00 or more must say where its receipt is, as a short text field called `receipt`, like 'paper, in the green tin'. No file uploads. Under £10 nobody keeps the receipt for a ball of twine. The limit is the setting `receipt_from`.

**Q17.** Should each claim keep an audit trail of who approved, rejected or paid it and when (approved_by, decided_at, paid_at, status history), visible to the treasurer?

**A.** Yes. The claim carries its `history`, a list of entries with `at`, `by` and `what`, for each step. The examiner asks who approved what and when every year.

**Q18.** Should the treasurer be able to record a payment reference, date or method when marking a claim paid, and should it appear on the claim and in the email?

**A.** The bank reference is required when marking paid, and `paid_on` is optional and defaults to today. The claim shows both, and the `paid` mail carries the reference. Without it nobody can match a claim to the bank statement.

**Q19.** Should duplicate claims (same member, amount, date and description) be blocked or just warned about?

**A.** Blocked. Refuse it with a 409 and `duplicate_of` naming the first claim, as long as the first isn't rejected or withdrawn. Paying twice is the mistake that's hard to undo.

**Q20.** Should login link requests be rate-limited (e.g. 5 per hour per email), and should failed or repeated token attempts be throttled or logged?

**A.** I haven't thought about that. Your call.

**Q21.** Should email addresses be matched case-insensitively and be unique across members (duplicates refused with 409)?

**A.** I haven't thought about that. Your call.

**Q22.** Should claims above a certain amount need extra approval, such as a second approver?

**A.** Yes. Over £100.00 needs two different treasurers, and £100.00 exactly needs one. It's the same as the bank mandate. Call the setting `second_approval_over`.

**Q23.** Is there a maximum description length (e.g. 1000 characters)?

**A.** 140 characters, which is the width of the column in the spreadsheet. Longer is refused.

**Q24.** Should removed members still receive emails about claims already in progress (e.g. a payment)?

**A.** Yes. The mails still go to their address. We still owe them the money.

**Q25.** Should the treasurer get reminder emails for claims left unreviewed or unpaid for too long, and if so after how many days, how often and to whom?

**A.** When a claim has been approved for 10 days and isn't paid, each treasurer gets one mail of kind `overdue` naming it, once per claim and not to the member. Approving feels like finishing, and then the transfer gets forgotten. Unreviewed claims are already on the daily list.

**Q26.** What sender name/address should emails use, any wording or tone preferences for volunteers, and should templates live in editable files rather than in code?

**A.** I haven't thought about that. Your call.

**Q27.** Should GET /claims support filtering (e.g. by status or member) and paging, and might other systems need to be notified of changes (webhooks)?

**A.** Yes, filter by status with `GET /claims?status=approved`, and every list is oldest first, because claims are paid in the order they came in. Paging, member filters and webhooks I haven't thought about.

**Q28.** If writing an email fails, or an action is repeated by a retry, should the claim change still go through, and should duplicate emails be avoided?

**A.** The action stands even if the mail fails. The mail waits and is tried again at least once a minute until it goes, and it goes once. Otherwise nobody knows which approvals need doing again.

**Q29.** Should members get a welcome email with a login link when they are added?

**A.** I haven't thought about that. Your call.

**Q30.** Should the treasurer be able to approve a different amount than claimed (partial approval)?

**A.** I haven't thought about that. Your call.

**Q31.** Should claims be tagged with a category, project or budget (seeds, tools, etc.)?

**A.** Yes. Each claim has a `category` from a list kept in a plain text file, `categories.txt` beside `server.py`, that a treasurer can edit. No category means `other`, and an unknown one is refused. The accounts are reported by category.

**Q32.** Should there be a treasurer report or summary (totals owed/paid by period or member, weekly summary, CSV export)?

**A.** Yes to both. `GET /summary` gives three sums: waiting, owed and paid this year, exact to the penny. `GET /export/claims.csv` gives the spreadsheet's columns. Both are for treasurers and the examiner only.

**Q33.** Which claim rules are most likely to change (maximum amount, receipt requirement, time limit, second approver), and should each be a single easy-to-edit setting?

**A.** The committee votes on these at the annual meeting, so a treasurer should be able to change them without a developer, and the change should apply at once and be kept. They are `receipt_from`, `second_approval_over`, `claim_window_days`, `largest_claim` and `mileage_rate`, through `GET` and `PUT /settings`.

**Q34.** Is the set of statuses likely to grow (e.g. needs more info, withdrawn, cancelled, part-paid), so the status flow should be an extendable table rather than the four listed?

**A.** I haven't thought about that. Your call.

**Q35.** Will other currencies, income or other kinds of money be handled later, so claims should leave room for a currency field?

**A.** I haven't thought about that. Your call.

**Q36.** Could other roles be needed later, such as a read-only auditor?

**A.** Yes, the independent examiner. They can read every claim and change nothing. Add them with `"examiner": true` on `POST /members`. Today that means printing everything.

**Q37.** Is email the only way you might notify people in future (SMS, chat), so sending should sit behind one swappable piece?

**A.** How mail is sent will change, because we're moving to the web host's mail service next year. When `MAIL_COMMAND` is set, hand each mail to that command as JSON on standard input and write nothing to the outbox. SMS or chat I haven't thought about.

**Q38.** Do you expect the data to outgrow simple files (e.g. move to a real database), so storage should sit behind a swappable layer?

**A.** Each claim should be kept as its own readable file, `DATA_DIR/claims/<number>.json`, updated on every change, so the examiner or the next treasurer can open one claim without the program. Beyond that, that's up to you.

**Q39.** Should login link and session durations be settings the treasurer can change without a code release?

**A.** I haven't thought about that. Your call.

**Q40.** For claims over £100.00 that need two treasurers: after the first approval, does the claim stay `submitted` (with the approver recorded in `history`), so the member gets the `approved` mail only after the second? The same treasurer cannot approve twice (409). Can a treasurer who has already approved later reject it, or must another treasurer do that? Does one rejection end the claim regardless of earlier approvals, and does the count start again after a rejection and resubmission? Does a first approval still count if that treasurer is later removed or demoted?

**A.** Yes, it stays `submitted` after the first approval, which shows in `history` as `first approval`, and the member gets the `approved` mail only after the second. The same treasurer approving again changes nothing. It is the bank mandate: two signatures over £100. After a rejection and resubmission the earlier approvals don't carry over, so it needs two again. Who may reject after approving, and whether a removed treasurer's approval still counts, I haven't thought about. Your call.

**Q41.** A treasurer's own claim over £100.00 needs two other treasurers to approve it. If the group has only two treasurers (or one), the claim cannot be approved until another is added. Is that acceptable? If not, how should it work? When it is refused, should the message tell them to ask for another treasurer, and with what status code (I'd use 403)?

**A.** Yes, that's acceptable. A treasurer's own claim over £100.00 needs both approvals from other treasurers, so it waits until there are enough of them. It must not look as if they pay themselves. The wording and the status code I haven't thought about. Your call.

**Q42.** When a rejected claim is resubmitted, may the member change the amount, description, date, category and receipt? Are the 60-day window, £500 limit, duplicate check and receipt rule re-checked, and against which date (the original `spent_on` or the resubmission date)? Are approvals from the first round discarded, and does the 10-day overdue clock restart?

**A.** They may change `amount`, `description`, `spent_on`, `receipt`, `category` or `miles`, and whatever isn't sent stays as it was. Approvals from the first round don't carry over. The 60 days aren't counted again, and sending a rejected claim again is not a duplicate. The ten days for the overdue mail run from whichever approval makes it `approved`, so a fresh approval starts them fresh. Re-checking the other rules I haven't thought about. Your call.

**Q43.** When a treasurer changes a setting (e.g. `largest_claim`, `second_approval_over`, `claim_window_days`), should it apply only to claims submitted afterwards, with existing claims judged by the rules in force when they were submitted, or should existing claims be judged by the current values when acted on?

**A.** A change applies at once, because the committee votes on them and expects them to take effect. For the second approval, the limit is tested when the approval is given, against the setting as it is then. For the others, I haven't thought about it. Your call.

**Q44.** What is `mileage_rate` for? Can a claim be for miles driven (e.g. a `miles` field instead of `amount`, with the amount computed as miles × rate)? What is the rate's unit and starting value, and how should a member send it? Do mileage claims still need a description, receipt and the £500 limit? Separately, for the receipt rule: is exactly £10.00 'receipt required', and does a blank or whitespace-only receipt count as missing?

**A.** Yes, it's for mileage. A claim can send whole `miles` in place of `amount`, paid at `mileage_rate`, which starts at "0.45", pounds per mile. That's the tax office's rate, so nobody argues. Sending both miles and an amount is refused, and a mileage claim never needs a receipt. On the receipt rule, £10.00 exactly needs one, because the limit is "from" £10.00. Description and the £500 limit for mileage, and whether a blank receipt counts as missing, I haven't thought about. Your call.

**Q45.** Is the examiner a member who logs in by emailed link like everyone else, and with what session length? Can they also hold the treasurer role or submit claims, or are they read-only? Can they see all claims, `GET /summary` and the CSV export?

**A.** The examiner can read every claim and change nothing, and they can see `/summary`, `/settings` and the export. An examiner is not a treasurer. Today checking the accounts means printing everything. How they log in, their session length, and whether they can send claims I haven't thought about. Your call.

**Q46.** What starting values should settings have beyond the stated ones (`second_approval_over` £100.00, `largest_claim` £500.00, `claim_window_days` 60, `receipt_from` £10.00)? May `PUT /settings` change one setting at a time, treasurer-only write with examiner/member read? Should login-link lifetime (30 min), session lifetimes (8 h treasurer, 30 days member), the 10-day overdue period and the 18:00 digest time be editable settings or fixed in code? Should settings changes be logged (who, what, when) where the examiner can read them, and should edits to `categories.txt` apply without a restart?

**A.** `mileage_rate` starts at "0.45", and the other four are as you have them. `PUT /settings` can take any one of them or several, money as strings like "10.00", and a treasurer can write them while a member's `PUT` is refused. A value that makes no sense is refused and nothing changes. `categories.txt` is read when the server starts. Making the link and session times, the overdue days or the digest time editable, and logging settings changes, I haven't thought about. Your call.

**Q47.** In `GET /summary`, does 'paid this year' mean the UK calendar year or a financial year (which start date), and is it judged by `paid_on` or by when the claim was marked paid? Does 'owed' mean approved-but-unpaid claims and 'waiting' mean only `submitted` claims?

**A.** The group's year runs 1 April to 31 March, because that's the year in our constitution, and `paid` counts claims paid in the current one. `owed` is approved and not paid, and `waiting` is claims still to be decided. Whether it goes by `paid_on` or by when it was marked, I haven't thought about. Your call.

**Q48.** In the 18:00 daily digest, does 'claims waiting' mean only `submitted` claims, or also those awaiting a second approval, resubmitted claims and approved-but-unpaid ones? What details should each line show (e.g. id, member name, amount, description)?

**A.** Waiting means claims still `submitted`. That includes a resubmitted claim and a claim over £100.00 that has only one approval. Approved-but-unpaid claims are not on it. Each line has the claim's number and description, and anything more is your call.

**Q49.** For `GET /export/claims.csv`, which columns in what order, and should it include all statuses (withdrawn, rejected) and all paid claims forever? Should it include member names and email addresses or only a member number? Similarly, on a member's own claim, should `history` show treasurers' names or only that a treasurer acted (the examiner and treasurers see names either way)?

**A.** The header is exactly `number,member,category,spent_on,amount,status,paid_on,reference`. It has one row per claim, oldest first. `member` is the member's name, not their email, and `paid_on` and `reference` stay empty until it's paid. The year-end accounts are done in that spreadsheet. On the `history` question, I haven't thought about it. Your call.

**Q50.** Scheduling: should the 18:00 digest and the 10-day overdue mail follow UK time (GMT/BST), with 'today' for `paid_on` and the 60-day window also in UK dates? If the server is down at 18:00 or when a claim reaches 10 days approved, should missed mails be sent on restart (one digest or one per missed day) or skipped? For a claim needing two approvals, does the 10-day overdue clock start at the first or the final approval?

**A.** Yes, 18:00 UK clock time summer and winter, and the 60-day window is counted in UK dates. The overdue clock starts at the approval that made the claim `approved`, so the second one. Sending missed mails after downtime I haven't thought about. Your call.

**Q51.** Mail: if `MAIL_COMMAND` exits non-zero or hangs, should it be retried (every minute, indefinitely) and after what timeout (e.g. 30 seconds) is a call treated as hung? Besides approved, rejected and paid, should members also get an email when they withdraw or resubmit a claim?

**A.** A non-zero exit means the mail failed. It waits and is tried again at least once a minute until it goes, and it goes once. Otherwise nobody knows which mails were lost. The timeout for a hung command, and mails on withdraw or resubmit, I haven't thought about. Your call.

**Q52.** Roles and login: can a treasurer promote or demote members via a field on `PUT /members/{id}`, may they demote themselves if another treasurer remains, and should demoting the last treasurer be refused like removal? If a member requests a new login link while an earlier one is still valid, should the earlier link be cancelled so only the latest works?

**A.** Promoting and demoting I haven't thought about. Your call. On login links, yes, only the newest link works, and asking for a new one ends that person's older unused ones. People ask three times and then click the oldest mail.

**Q53.** Removed members: once they have no claims left to settle, should their name and email be erased, and after how long, or kept for the accounts? If re-added with the same email, do they get their old member id and claims back or a fresh membership? Should their open login links and sessions be killed immediately, and should removed treasurers stop receiving digest and overdue mails?

**A.** Their name still shows in the export, so it's kept for the accounts. They can't log in once removed. Erasing, re-adding and treasurers' mails after removal I haven't thought about. Your call.

**Q54.** Operations: is a plain 409 with a short message fine for actions on a claim in the wrong state (already paid, withdrawn)? Should simultaneous requests on the same claim be serialised (one wins, the other gets 409)? What is the expected scale (claims per year, bursts) and is reading all claim files per request acceptable? If `DATA_DIR` files are corrupted or hand-edited, should the server refuse to start, skip the claim, or carry on and log? Should failures be logged to stdout or a file, and should old sessions, used login tokens and sent mail files be cleaned up or kept forever?

**A.** Every refusal should have `reason`, a plain sentence a member could be shown, plus `field` when one input is at fault. The screen has to put the message by the right box. Two treasurers paying the same claim at once must pay it once, with one change and one mail, because we often work the list on the same evening. We're about 80 members, and after the plant sale twenty claims come in an hour. Corrupted files, logging and cleanup I haven't thought about. Your call.
