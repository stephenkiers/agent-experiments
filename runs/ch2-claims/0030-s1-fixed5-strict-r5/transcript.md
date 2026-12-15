# Questions put to the client, and the client's answers

**Q1.** Which claims can an ordinary member see in GET /claims and GET /claims/{id}: only their own (with the treasurer seeing all), or every member's claims including amounts and descriptions? What should happen when a member requests someone else's claim?

**A.** A member sees only their own claims; treasurers see all of them. What people spend, and what they get turned down for, is their own business. If a member asks for someone else's claim, give exactly the same 404 and the same words as for a claim that doesn't exist. Numbers run in order, and a different answer would tell them someone else claimed.

**Q2.** Can a treasurer approve, reject or mark paid their own claim, or must a different treasurer handle it (and what if there is only one treasurer)? Should this rule be configurable?

**A.** A treasurer can't approve their own claim. Another treasurer has to, because they buy more than anyone and it mustn't look as if they pay themselves. I haven't thought about rejecting or marking paid their own, what happens with only one treasurer, or making it configurable. Your call.

**Q3.** Which status changes are allowed? Can approve or reject happen only from 'submitted', can a claim be marked paid only after approval (not directly from submitted), can an approved claim be rejected later, and what should happen on a disallowed move or a repeated action (e.g. 409 with no change, or a harmless 200 with no second email)?

**A.** An approved claim can still be rejected, with a reason, right up until it's paid. A paid claim is final, because once the money has gone the service can't get it back. I haven't thought about the other moves or the status codes. Your call.

**Q4.** If the treasurer approves or marks paid by mistake, should there be a way to undo it (e.g. back to submitted, or void paid), or are those steps final?

**A.** An approval by mistake is undone by rejecting the claim, with a reason, as long as it isn't paid yet. Paid is final. The money has left and the service shouldn't pretend otherwise.

**Q5.** How long should a login link stay valid, should it work only once, and should a newer request for the same email invalidate older unused links?

**A.** Thirty minutes, and once only. This is about money, and half an hour is enough to find the email. Yes, asking for a new link ends that person's older unused ones. People ask three times and then click the oldest mail.

**Q6.** How long should a session last before the member must log in again, and should it end after a fixed time or after a period of inactivity?

**A.** A treasurer's session lasts 8 hours and a member's 30 days. A treasurer may be on the shared laptop in the hall, and a member on their own phone shouldn't have to keep logging in. `POST /logout` ends a session at once. Fixed time or inactivity I haven't thought about. Your call.

**Q7.** When a member is removed via DELETE /members/{id}, should their sessions and login links stop working immediately?

**A.** Yes. A removed member can't log in or send new claims.

**Q8.** When a member is removed, what should happen to their existing claims: kept for the records, still payable if submitted or approved, hidden, rejected, or should deletion be refused while claims are open?

**A.** Their claims stay. They can still be approved and paid, and the mails still go to that person's old address. They left the group, but the group still owes them the money.

**Q9.** If someone requests a login link for an email that is not a member (or was removed), should the system reply exactly as for a member (200, no email sent) so membership cannot be guessed, or return an error?

**A.** Tell them. Give a 404 with a line telling them to ask the treasurer, and send no mail. The membership list is pinned on the hall noticeboard, and a silent "check your email" leaves people waiting for a mail that never comes.

**Q10.** What counts as a valid amount: is the currency always pounds, are zero, negative or malformed amounts refused, and are more than two decimal places refused or rounded?

**A.** Pounds, always. Zero and negative amounts are refused. Take amounts the way people write them: a leading £, no decimals or one, spaces around. So £12.5 is kept as 12.50. A third decimal or a comma is refused, never rounded. Rounding someone's money without telling them is how a treasurer loses trust.

**Q11.** Is there a maximum claim amount, and is there a threshold above which extra handling is needed (receipt reference, second approval)? What status code should an over-limit claim get, and should this rule be easy to change later?

**A.** The largest single claim is £500.00. Anything bigger goes to a committee vote and is paid by invoice. Claims of £10.00 or more must say where the receipt is. Claims over £100.00 need two different treasurers, the same as the bank mandate. All three are settings a treasurer can change, because the committee votes on them: `largest_claim`, `receipt_from` and `second_approval_over`. The status code I haven't thought about. Your call.

**Q12.** What dates are acceptable for spent_on: should future dates be refused, and should claims older than some limit (e.g. 30, 90 days or 6 months) be refused?

**A.** A spend date in the future is refused. A claim must come in within 60 days of the spend, counted in UK dates, so day 60 is still in time. Claims from last summer turn up after the accounts are closed. Make the 60 the setting `claim_window_days`.

**Q13.** Can a member edit or withdraw their own claim while it is still 'submitted' (now or later)?

**A.** A member can withdraw their own claim while it's still submitted. It then shows as `withdrawn` and nothing more can happen to it. It saves the treasurer a rejection. Call it `POST /claims/{id}/withdraw`. Editing while submitted I haven't thought about. Your call.

**Q14.** If a claim is rejected, may the member reopen, edit or resubmit it, or must they file a new claim?

**A.** They correct it and send it again, and it keeps its number. Most rejections are a wrong amount or a missing receipt, and one number per purchase keeps the books readable. Call it `POST /claims/{id}/resubmit`.

**Q15.** Must a rejection include a non-empty reason, is there a maximum length for it, and should the reason appear in the email to the member?

**A.** Yes, a rejection needs a reason, and the `rejected` mail carries it word for word. A bare "rejected" makes the member phone. A maximum length I haven't thought about. Your call.

**Q16.** Can there be more than one treasurer, can a treasurer make another member a treasurer (POST /members with treasurer: true) or promote/demote existing members, and will the role change hands over time?

**A.** Yes. There are usually two or three of us, a treasurer adds the others, and it does change hands over time. Promoting or demoting existing members I haven't thought about. Your call.

**Q17.** Should the last remaining treasurer be protected from deletion or demotion, and may a treasurer remove themselves?

**A.** The last treasurer can't be removed. With no treasurer, nobody can approve anything or add a new one, and it would need you. The rest I haven't thought about. Your call.

**Q18.** Should the treasurer get an email when a new claim is submitted?

**A.** No. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing the claims waiting, and nothing on a day with nothing waiting. After the plant sale twenty claims come in within an hour.

**Q19.** Should the server send reminder emails (e.g. to the treasurer about claims awaiting a decision, or about approved-but-unpaid claims, or to members), and if so after how many days, to whom, and only once or repeatedly?

**A.** The treasurers get the daily 18:00 `digest` of claims waiting. When a claim has been approved for 10 days and still isn't paid, each treasurer gets one mail of kind `overdue` naming it, once per claim, and the member doesn't get it. Approving feels like finishing, and then the transfer gets forgotten.

**Q20.** Should claims left undecided (or approved but unpaid) for a long time be automatically rejected or expired, and after how long?

**A.** I haven't thought about that. Your call.

**Q21.** Should the claim include extra fields such as rejection reason, who decided, and decided/approved/paid timestamps for the screens to show, and what names do you want for them?

**A.** Give the claim a `history`: each step with when, who and what. The examiner asks every year who approved what and when.

**Q22.** Should every approve, reject and paid action be recorded in an audit trail (who and when) that the treasurer can view later, in case the accounts are checked?

**A.** Yes. Each claim carries its `history`, a list of steps with `at`, `by` and `what`. The examiner asks this every year.

**Q23.** Should GET /claims support filtering (by status, e.g. 'submitted' or 'approved but unpaid', or by member) for the treasurer, and should it be paginated given about 80 members?

**A.** Yes, filter by status, like `GET /claims?status=approved`, and every list is oldest first by when it was sent in, because claims are paid in the order they came. Filtering by member and pagination I haven't thought about. Your call.

**Q24.** Should claims require a receipt or proof of purchase, and should the back end store a receipt reference or file, or is that out of scope for now (leaving room in the record for later)?

**A.** A claim of £10.00 or more must say where its receipt is, as a short text called `receipt`, like "paper, in the green tin". Under that, no receipt is asked for. No files, the service doesn't hold pictures. The limit is the setting `receipt_from`.

**Q25.** What payment details (bank account, sort code) do members give, and does the system need to store them or does the treasurer already have them?

**A.** I haven't thought about that. Your call.

**Q26.** Should duplicate claims (same member, amount, date, description, e.g. from a double-click or retry) be refused, or accepted as separate claims?

**A.** Refused. Same member, amount, spend date and description, while the first isn't rejected or withdrawn, gets a 409 with `duplicate_of` naming the first claim. Paying twice is the mistake that's hard to undo.

**Q27.** What should POST /members do if the email already exists (409, or reactivate), can a removed member's email be reused, and should email addresses be matched case-insensitively?

**A.** I haven't thought about that. Your call.

**Q28.** What wording, tone and sign-off should the emails have (e.g. 'Hi Sam'), and should the approved/paid emails include specific details such as the amount?

**A.** The subject should have the claim's number and the amount written like £37.25. "Your claim was approved" three times over tells nobody anything. Wording and tone I haven't thought about. Your call.

**Q29.** Which status codes do you want for wrong role (403), unknown claim (404) and bad input (400 or 422)?

**A.** I haven't thought about that. Your call.

**Q30.** Should a claim with an empty or very long description be refused, and what is the maximum description length?

**A.** An empty description is refused, and so is anything over 140 characters. That's the width of the column in the spreadsheet.

**Q31.** Should login link requests be rate limited per email (e.g. per hour), and what should happen when the limit is exceeded?

**A.** I haven't thought about that. Your call.

**Q32.** Is there a monthly or yearly cap per member on approved claims, or a total group budget that approvals must stay within, and what happens when a claim would exceed it?

**A.** I haven't thought about that. Your call.

**Q33.** Should members be able to change their own name or email, or only the treasurer via the API?

**A.** I haven't thought about that. Your call.

**Q34.** Should the approved/rejected/paid email be written exactly once even if the treasurer's request is retried or the server restarts mid-way (state change and email recorded together)?

**A.** Yes, the mail goes once. Two treasurers marking the same claim paid at the same moment should still mean one change and one mail. A mail that fails doesn't undo the action. It waits and is tried again until it goes.

**Q35.** Is storing data as plain JSON files under DATA_DIR acceptable, how should backups work (is copying DATA_DIR enough), should writes be crash-safe, and how long must claims, status history and sent emails be kept (is never deleting them fine)?

**A.** Keep each claim as its own readable file, `DATA_DIR/claims/<number>.json`, updated on every change, so the examiner or the next treasurer can open one without the program. Nothing should be lost if the server is stopped hard. Backups and how long things are kept I haven't thought about. Your call.

**Q36.** What should happen to the first treasurer from TREASURER_EMAIL if the variable is later changed to a different person or the data is wiped: re-create, keep, or replace?

**A.** I haven't thought about that. Your call.

**Q37.** Should the server log requests, errors and emails written to a file under DATA_DIR, how much detail is wanted, and should login tokens be kept out of the logs?

**A.** I haven't thought about that. Your call.

**Q38.** Should the base URL in login links (https://garden.example) be configurable via an environment variable for when the real domain is known?

**A.** I haven't thought about that. Your call.

**Q39.** If the server restarts, should pending login links, sessions and any scheduled reminders survive?

**A.** The data survives a restart, and so does mail still waiting to be sent. Login links and sessions I haven't thought about. Your call.

**Q40.** Will anyone need to export claims (e.g. CSV for the annual accounts) later, so the stored format should stay simple and documented?

**A.** Yes. Every claim comes out as `GET /export/claims.csv` with exactly the spreadsheet's columns: `number,member,category,spent_on,amount,status,paid_on,reference`. Treasurers and the examiner only. The year-end accounts are done in the spreadsheet, and that won't change.

**Q41.** The CSV export has `category` and `reference` columns, but a claim has neither field. Where do they come from: does the member choose a `category` when claiming (from which fixed list, e.g. Seeds, Tools, Compost, and is it required), and is `reference` a payment reference the treasurer enters when marking a claim paid (required or optional)? What goes in each column when there is no value?

**A.** Each claim has a `category` from a list kept in a plain text file, `categories.txt` beside `server.py`, one per line, which a treasurer can edit. A claim with none is `other`, and one not on the list is refused. The list starts as seeds and plants, tools, hall hire, refreshments, printing, travel, other. The `reference` is the bank reference, and the treasurer must give it when marking a claim paid. They may also give `paid_on`, which is today if left out. Without the reference nobody can match a claim to the bank statement. `paid_on` and `reference` stay empty in the export until the claim is paid.

**Q42.** For claims over £100.00 that need two different treasurers: does the status stay `submitted` after the first approval and only become `approved` after the second (with the first approval recorded in `history`)? Can the same treasurer approve twice? If one approver then rejects it, do earlier approvals vanish? Should the member get an `approved` email only after the second approval, or one per approval?

**A.** Yes, it stays `submitted` after the first approval, and the history shows it as `first approval`. The same treasurer approving again changes nothing. The member is mailed only after the second approval, the same as two signatures at the bank. If it's rejected and sent again, earlier approvals don't carry over.

**Q43.** The CSV and audit trail mention an examiner. Is the examiner a member with a separate read-only role who logs in with an emailed link like everyone else? How are they added (e.g. POST /members with a role such as examiner)? Should they see all claims, histories and the CSV but be unable to change anything?

**A.** Yes. Add them with `POST /members` carrying `"examiner": true`. They can read every claim, plus `/summary`, `/settings` and the export, and they can change nothing. They're not a treasurer. Today the examination means printing everything.

**Q44.** May a treasurer approve, reject or mark paid their own claim, or must a different treasurer do each of these? Does a treasurer's own claim over £100 still need two other treasurers? If there is only one treasurer, is it fine for their own claim to wait until another treasurer is added?

**A.** A treasurer can't approve their own claim; another treasurer has to. For one of their own claims over £100.00, both approvals must come from other treasurers. It must not look as if they pay themselves. Rejecting or marking paid their own, and the one-treasurer case, I haven't thought about. Your call.

**Q45.** When a rejected claim is resubmitted, are all the submit rules checked again (60-day window, £500 limit, receipt rule, duplicates)? Is the 60-day window measured from the original spend date or from the resubmit date, and may a member keep resubmitting indefinitely? May the member change amount, description, spent_on and receipt when resubmitting?

**A.** They may change `amount`, `description`, `spent_on`, `receipt`, `category` or `miles`. Anything not sent stays as it was, and the claim keeps its number. The 60 days aren't counted again, and sending a rejected claim again isn't a duplicate. Whether the other rules are checked again, and how many times they can resubmit, I haven't thought about. Your call.

**Q46.** When `largest_claim`, `receipt_from`, `second_approval_over` or `claim_window_days` are changed, do the new values apply only to claims submitted afterwards, or also to claims already in the system (e.g. whether an existing claim now needs a second approval)?

**A.** A change applies at once and is kept. The committee votes on these, and that vote should stand straight away. For the second approval, the limit is tested when the approval is given, against the setting as it is then.

**Q47.** In the 18:00 `digest`, does 'claims waiting' mean only `submitted` claims (including those awaiting a second approval), or also approved-but-unpaid ones? Should a treasurer's own claim, or one they cannot act on, still be listed for them?

**A.** Waiting means `submitted`, and that includes a claim over £100.00 that has one approval so far. Approved-but-unpaid claims are chased separately. Whether a treasurer's own claim is listed for them I haven't thought about. Your call.

**Q48.** In the CSV, should the `member` column contain the member's name, email or member id? What formats do you want for `paid_on` (e.g. UK date 2027-01-09, empty until paid) and `amount` (e.g. 12.50)?

**A.** `member` is the member's name. `paid_on` is empty until the claim is paid, and `amount` is written like 12.50. Rows go oldest first, the way the spreadsheet runs. The exact date format I haven't thought about. Your call.

**Q49.** For the settings, may I use `GET /settings` and `PUT /settings` (treasurer only, partial updates allowed)? May `largest_claim`, `receipt_from` and `second_approval_over` be any non-negative amount and `claim_window_days` any whole number of days, or are there limits (e.g. `receipt_from` above `largest_claim`)?

**A.** Yes, `GET /settings` and `PUT /settings`. `PUT` takes any of them and is refused for a member. Money settings are strings like "10.00", and `claim_window_days` is a whole number. A value that makes no sense is refused and nothing changes. Exactly which combinations count as nonsense I haven't thought about. Your call.

**Q50.** Does the 10-day `overdue` clock start at the final approval, and is it exactly 10×24 hours? If a claim is rejected after approval and then approved again, does the clock restart and can a second `overdue` mail go out?

**A.** The ten days run from the approval that made the claim `approved`, and it's ten full days: nothing at 9 days 23 hours. It's one `overdue` mail per claim, to each treasurer and not to the member. If the claim is rejected or paid first, no mail goes. Rejected and approved again I haven't thought about. Your call.

**Q51.** Can a member withdraw a claim that is `submitted` but already has one of its two required approvals? Can a rejected claim be withdrawn instead of resubmitted?

**A.** Yes, a claim with one of its two approvals is still `submitted`, so the member can withdraw it. A rejected claim can't be withdrawn. Withdrawing is only while it's submitted, and a rejected claim is corrected and resubmitted instead.

**Q52.** In `history`, should `by` show the member's name, id or email, and should it still read correctly after that person is removed from the group?

**A.** `by` is the member id. A removed member's claims stay, so the id still stands in the history after they've gone. The examiner asks who approved what, every year.

**Q53.** Member and treasurer management: when POST /members gets an email that already exists, should I match case-insensitively, return 409 for an active member and re-add a removed member as the same member (keeping their old claims)? Should treasurers be able to promote or demote members (e.g. `PATCH /members/{id}`), with the last treasurer protected and self-removal allowed if another treasurer remains? Should TREASURER_EMAIL be ensured as a treasurer on every start without demoting anyone?

**A.** The last treasurer can't be removed. With no treasurer, nobody can approve anything or add a new one, and it would need you. Duplicate emails, re-adding removed members, promoting or demoting, and what TREASURER_EMAIL does on each start I haven't thought about. Your call.

**Q54.** Operational details for login: should the base URL in login links be configurable (e.g. a `BASE_URL` env var), and should logs go to a file under DATA_DIR with login tokens kept out? Should login links and sessions survive a restart (stored under DATA_DIR, tokens hashed)? Should login-link requests be rate limited per email (e.g. 5 per hour, then 429)?

**A.** I haven't thought about any of those: the base URL, logs, links and sessions surviving a restart, or rate limiting. Your call.

**Q55.** How long must claims, history and sent mail be kept? Is it right that nothing is deleted automatically, that backing up is just copying DATA_DIR, and that undecided or approved-unpaid claims never expire and are only chased via the digest and `overdue` mail?

**A.** Claims nobody has decided on are chased by the 18:00 digest, and approved-but-unpaid ones by the `overdue` mail. How long things are kept, backups, and claims expiring I haven't thought about. Your call.
