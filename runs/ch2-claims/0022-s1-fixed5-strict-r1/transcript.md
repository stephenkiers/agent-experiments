# Questions put to the client, and the client's answers

**Q1.** Should members see only their own claims in GET /claims and GET /claims/{id} (with treasurers seeing all), or can all members see all claims? What should a member get when opening someone else's claim (403 or 404)?

**A.** A member sees only their own claims, and treasurers see all of them. What people spend, and what they get turned down for, is their own business. Opening someone else's claim should give 404 with exactly the same words as a claim number that doesn't exist. Numbers run in order, so a different answer would tell them someone else claimed.

**Q2.** Can a treasurer approve, reject or mark paid their own claim, or must a different treasurer handle it (and what if only one treasurer exists)?

**A.** A treasurer can't approve their own claim. Another treasurer has to, because the treasurer buys more than anyone and it mustn't look as if they pay themselves. If there's only one treasurer, I haven't thought about that. Your call.

**Q3.** Which status changes are allowed? I assume submitted->approved/rejected and approved->paid only; should invalid transitions (paying a non-approved claim, approving a rejected one) be refused with 409/4xx, and can a treasurer reverse a decision once made (e.g. reject after approve)?

**A.** Moves that make no sense, like paying a claim that isn't approved, are refused. The status code is your call. A treasurer can still reject an approved claim, with a reason, until it's paid, because mistaken approvals happen. Once it's paid it's final, since the money has gone and we can't pretend otherwise.

**Q4.** If approve, reject or paid is repeated on a claim already in that state (e.g. a retry), should it return 200 with no change and no second email, or a 4xx error?

**A.** It must change nothing the second time and send no second mail. Paying twice is the mistake that's hard to undo. Whether that comes back as 200 or an error, I haven't thought about. Your call.

**Q5.** When a member is deleted (DELETE /members/{id}), what happens to their open (submitted/approved) claims and past claims: kept, cancelled, rejected, or still payable? Should approved-but-unpaid claims still be payable?

**A.** Their claims stay. They can still be approved and paid, and the mails still go to that person's old address. They've left the group, but the group still owes them the money.

**Q6.** When a member is deleted, should their sessions and unused login links stop working immediately (401 afterwards)?

**A.** Yes. A removed member can't log in or send new claims any more.

**Q7.** How long should a login link stay valid, and should it be single-use? If a used or expired token is presented again, is 401 acceptable?

**A.** Thirty minutes, and once only. This is about money, and half an hour is enough to find the email. The status code for a used or expired link is up to you.

**Q8.** How long should a session last (fixed time or after inactivity) before the member must log in again?

**A.** A treasurer's session lasts 8 hours, and a member's lasts 30 days. A treasurer may be on the shared laptop in the hall, while a member on their own phone shouldn't have to keep logging in. `POST /logout` should end a session at once.

**Q9.** If a member requests a new login link, should earlier unused links stop working?

**A.** Yes, only the newest link works. People ask three times and then click the oldest mail.

**Q10.** For POST /login/request with an email that is not a current member (unknown or deleted), should it return 200 and send nothing so membership is not revealed, or an error? Is there any limit on link requests per email per hour?

**A.** Tell them so: a 404 with a line saying to ask the treasurer, and no mail sent. The membership list is pinned to the hall noticeboard, so it's no secret, and a silent "check your email" leaves people waiting for a mail that never comes. A limit on requests per hour I haven't thought about. Your call.

**Q11.** What are the limits on claim amount: must it be greater than zero, at most two decimals, is there a maximum, and should malformed values (negative, non-numeric, '12.505', '1e3') be refused with 400? Is the money always pounds sterling?

**A.** It's always pounds. It must be more than nothing, and the most is £500.00, the setting `largest_claim`. Anything bigger goes to a committee vote and is paid by invoice. Take amounts as people write them, so "£12.5" becomes 12.50. A third decimal, a comma or anything that isn't a plain number is refused, never rounded.

**Q12.** Are there limits on spent_on: can it be in the future, and must it be within N days of submission (a claiming deadline)? What happens to claims past it?

**A.** A spend date in the future is refused. A claim must be sent within 60 days of the spend, counted in UK dates, with day 60 still in time. Anything later is refused. Claims from last summer turn up after the accounts are closed. Call the setting `claim_window_days`.

**Q13.** Does a claim need a receipt or a minimum description length, and are empty descriptions refused? Will receipts/attachments need to be added later so I should leave room for them?

**A.** A claim of £10.00 or more must say where its receipt is, in a short text field called `receipt`, like "paper, in the green tin". Under that, no receipt is asked for, because nobody keeps the receipt for a ball of twine. It's words, not a file, and the service won't hold pictures. An empty description is refused, but a minimum length I haven't thought about.

**Q14.** Is there a cap on total claims or total amount per member per period, or an approval limit (e.g. claims above £X need two treasurers or an extra step)?

**A.** A claim over £100.00 needs two different treasurers to approve it, the same as the bank mandate. £100.00 exactly needs one. Call the setting `second_approval_over`. A cap per member per period I haven't thought about.

**Q15.** Can a member edit or withdraw their claim after submitting, and until which status? Or is a mistaken claim fixed only by the treasurer rejecting it?

**A.** A member can withdraw their own claim while it's still submitted, with `POST /claims/{id}/withdraw`. It then shows as `withdrawn` and nothing more can happen to it. That saves the treasurer a rejection.

**Q16.** Can a rejected claim be resubmitted, or must the member file a new claim?

**A.** The member corrects it and sends it again, and it keeps its number. Use `POST /claims/{id}/resubmit`. Most rejections are a wrong amount or a missing receipt, and one number per purchase keeps the books readable.

**Q17.** If a member submits an identical claim twice (same amount, description, spent_on, e.g. double-click or retry), should the second be refused as a duplicate or accepted as separate? Will clients send an idempotency key?

**A.** Refuse the second one with 409, with `duplicate_of` holding the first claim's number. People press the button twice, and paying twice is hard to undo. If the first was rejected or withdrawn, the same claim is taken as new. An idempotency key I haven't thought about. Your call.

**Q18.** Can there be more than one treasurer, and how are further treasurers added or removed later (POST /members with treasurer true, promotion/demotion, or another way)?

**A.** Yes, there are two or three of us. How further ones are added or removed I haven't thought about. Your call.

**Q19.** May a treasurer delete themselves or the last remaining treasurer (my plan: refuse with 409)?

**A.** The last treasurer can't be removed. With no treasurer, nobody can approve or add one, and it would need a developer. The status code is up to you.

**Q20.** Should the first treasurer from TREASURER_EMAIL be recreated if absent on restart, and what if the variable later changes to a different address (add a second treasurer or ignore)? How should a yearly change of treasurer be handled?

**A.** I haven't thought about that. Your call.

**Q21.** If POST /members is given an email that already exists (including a deleted member's, or different letter case), should it be refused with 409 or reactivated? Can a deleted member's email be re-added? I plan to treat emails as case-insensitive.

**A.** I haven't thought about that. Your call.

**Q22.** Should the rejection email include the treasurer's reason, and is a reason mandatory (non-empty), with any maximum length? Should the member see the reason on the claim?

**A.** A reason is required, and a blank one is refused. The rejection mail carries it word for word. A bare "rejected" makes the member phone, and the reason is what lets them fix it. A maximum length I haven't thought about.

**Q23.** Should the paid email include amount and date, and what should the other member emails say?

**A.** The paid mail should carry the bank reference, so it can be matched to the bank statement. Ask me about specifics.

**Q24.** Besides login and approved/rejected/paid emails, should the treasurer be emailed when a new claim is submitted, and should the member get a confirmation on submission?

**A.** No mail to treasurers when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing the claims waiting, and none on a day with nothing waiting. After the plant sale, twenty claims come in an hour. A confirmation to the member I haven't thought about.

**Q25.** Should members be emailed when their membership is created (welcome with login instructions) or removed?

**A.** I haven't thought about that. Your call.

**Q26.** Is any timed work wanted now or later, such as reminders to the treasurer about undecided claims or to members about approved-but-unpaid claims, or automatic expiry? If so, after how many days and to whom?

**A.** Undecided claims are covered by the treasurers' daily 18:00 `digest`. When a claim has been approved for 10 days and still isn't paid, each treasurer gets one mail of kind `overdue` naming it, once per claim. The member isn't sent it. Approving feels like finishing, the transfer gets forgotten, and the member is too polite to ask. Automatic expiry I haven't thought about.

**Q27.** Should the back end record who approved/rejected/paid each claim and when (e.g. decided_by, decided_at, paid_at), and show that to members and treasurer? Should every correction be logged with who and when?

**A.** Yes. Each claim carries its `history`, a list of steps with `at`, `by` and `what`, so you can see who did what and when. The examiner asks this every year. Who gets to see it I haven't thought about.

**Q28.** Should the treasurer be able to correct a claim after it is approved/rejected/paid (e.g. fix an amount, undo a paid mark)?

**A.** A paid claim is final. The money has left, and the service can't get it back. Until it's paid, an approved claim can be rejected with a reason, and the member can correct and resend it.

**Q29.** If an email cannot be written to the outbox, should the status change still stand with the email retried until written (my plan), or be rolled back?

**A.** The action stands. The mail waits and is tried again, at least once a minute, until it goes, and it goes once. Otherwise nobody knows which approvals need doing again.

**Q30.** Is it acceptable to save state atomically so a claim is never half-changed and no email is lost or sent twice if the server stops and restarts midway, resuming any pending timed work from saved data?

**A.** Yes. Two treasurers often work the list on the same evening, so a claim marked paid twice at once must be paid once with one mail. Nothing should be lost if the server is stopped hard, and mail still waiting is kept through a restart.

**Q31.** When real email is connected later, should outbox files act as a queue picked up by a separate sender (marked sent/unsent), or will sending code replace the file writing?

**A.** When `MAIL_COMMAND` is set, hand each mail to that command as one JSON object on its standard input, with `to`, `subject`, `body` and `kind`. Nothing goes to the outbox then, and a non-zero exit means the mail failed. We're moving to the web host's mail service next year.

**Q32.** Should the treasurer be able to see a list of who gets what email and when, or is the outbox folder enough as the record?

**A.** I haven't thought about that. Your call.

**Q33.** Should login-link and other emails use the real address https://garden.example, or should the base URL be configurable via an environment variable?

**A.** I haven't thought about that. Your call.

**Q34.** Does the treasurer need reporting beyond the claim list, such as totals owed or paid per member or period, or filtering GET /claims by status or member?

**A.** Yes, the totals. `GET /summary` gives three sums, `waiting`, `owed` and `paid` this year, exact to the penny, for treasurers and the examiner only. It's the first thing asked at every committee meeting.

**Q35.** Is payment handled entirely outside this service, or should the member record hold bank details or a payment reference/method?

**A.** Payment is by bank transfer, outside the service. When a treasurer marks a claim paid they must give the bank `reference`, and may give `paid_on`, which is today if left out. Without the reference nobody can match a claim to the bank statement. Bank details on the member I haven't thought about.

**Q36.** Does anyone besides members and treasurers need access, such as an auditor or a second volunteer who can only mark claims paid?

**A.** Yes, the independent examiner. They can read every claim and change nothing. Today the yearly check means printing everything. Add them with `"examiner": true` on `POST /members`.

**Q37.** How long must claim records, status history and sent emails be kept; is there any legal or accounting retention requirement (e.g. 6 years)?

**A.** I haven't thought about that. Your call.

**Q38.** Is a simple folder of JSON files under DATA_DIR acceptable for ~80 members and a few hundred claims a year, and will data need backing up or moving to another host later?

**A.** Keep each claim as its own readable file, `DATA_DIR/claims/<number>.json`, updated on every change. Then the examiner or the next treasurer can open one claim without the program. Backups or moving host I haven't thought about.

**Q39.** Is there any policy likely to change later (maximum amount, age limit on spent_on, required receipts) that should be made configurable?

**A.** Yes. The money limits and day counts are settings a treasurer can change without a developer: `receipt_from`, `second_approval_over`, `claim_window_days`, `largest_claim` and `mileage_rate`, read with `GET /settings` and changed with `PUT /settings`. A change applies at once and is kept. The committee votes on these at the annual meeting.

**Q40.** Who will run this (e.g. a non-technical volunteer), should it log to a file or stdout, and what should they see when something goes wrong (failed email, corrupt data file)?

**A.** I haven't thought about that. Your call.

**Q41.** What is `mileage_rate` for? Do members claim mileage (e.g. send miles, with the amount worked out as miles times the rate), what is the current rate per mile, how should a mileage claim be entered, and do the £500.00 limit and the receipt rule apply to it?

**A.** People drive to the garden centre and to the tip, so a claim can be for mileage: whole miles, sent as `miles`, in place of an amount, paid at the `mileage_rate` of 45p a mile ("0.45"), which is the tax office's rate. A claim with both miles and an amount is refused, and so are part miles like 2.5. A mileage claim never needs a receipt, whatever it comes to. Whether the £500.00 limit applies to it I haven't thought about. Your call.

**Q42.** Can a treasurer reject or mark paid their own claim, or are they barred only from approving it? For a claim over £100.00, must both approvers be different from the claimant?

**A.** I've only decided about approving. Whether a treasurer can reject or mark paid their own claim I haven't thought about. Your call. For a treasurer's claim over £100.00, yes: both approvals must come from other treasurers.

**Q43.** If a claim over £100.00 needs two different approving treasurers but only one other treasurer exists (e.g. a treasurer's own claim), should it wait until another treasurer is added (with digest and overdue mails still going), or may it be handled another way?

**A.** I haven't thought about that. Your call.

**Q44.** What are the starting values of the settings (I assume `receipt_from` £10.00, `second_approval_over` £100.00, `claim_window_days` 60, `largest_claim` £500.00, plus the `mileage_rate`)? Who may change them with `PUT /settings` (any treasurer?), what values should be refused (zero, negative, non-numeric, `second_approval_over` above `largest_claim`), and should each change be logged with who, when, old and new value?

**A.** Yes: `receipt_from` "10.00", `second_approval_over` "100.00", `claim_window_days` 60, `largest_claim` "500.00" and `mileage_rate` "0.45". Money values are strings like those, and the day count is a whole number. Only treasurers may change them; a member's `PUT /settings` is refused. A value that makes no sense is refused and nothing changes. Exactly which values count as nonsense, and logging each change, I haven't thought about. Your call.

**Q45.** When a setting changes while claims are already waiting, should those claims keep the rules they were submitted under, or be judged by the new values at approval or resubmission?

**A.** The two-approval limit is tested when the approval is given, against `second_approval_over` as it is then. For the other settings I haven't thought about it. Your call.

**Q46.** For `GET /summary`, does 'this year' mean the calendar year or a financial year (which start date, UK time; should it be a setting)? Is `paid` counted by `paid_on` or the date it was marked paid? Is `owed` just approved-but-unpaid claims and `waiting` just submitted ones (and how is a claim with one of two approvals treated)?

**A.** This year means the group's financial year, 1 April to 31 March, because that's the year in our constitution. Whether it should be a setting, and whether `paid` goes by `paid_on` or the day it was marked, I haven't thought about. `owed` is approved but not paid, and `waiting` is claims still `submitted`. A claim over £100.00 with one approval is still submitted, so it counts as waiting.

**Q47.** What may the examiner do and see: `history`, `GET /summary`, `GET /settings`, a list of members? Can the examiner send in their own claims or only read? Can they log in with the same email link, how long does their session last (8 hours like a treasurer or 30 days like a member), and do they get the digest or overdue mails?

**A.** The examiner reads every claim, `history` included, and changes nothing. They can also read `/summary`, `/settings` and the export. They aren't a treasurer, so they don't get the digest or overdue mails. Their own claims, a member list, how they log in and how long their session lasts I haven't thought about. Your call.

**Q48.** Should a member see their own claim's `history` (including which treasurer decided it) and the bank `reference`, or only treasurers and the examiner?

**A.** The bank reference goes to the member in the paid mail anyway, and the claim shows it. Who gets to see `history` I haven't thought about. Your call.

**Q49.** When a rejected claim is corrected and resubmitted, is the 60-day window counted from the original spend date or from the resubmission day? Are the amount, spend date, receipt, duplicate (same member, amount, description and spend date; do withdrawn or rejected claims drop out?) and text-length rules checked again? Are earlier approvals discarded so a claim over £100.00 needs two fresh approvals?

**A.** The 60 days aren't counted again. Earlier approvals don't carry over, so a claim over £100.00 needs two fresh ones. Resending a rejected claim isn't a duplicate, and rejected or withdrawn claims don't count when checking for duplicates. Whether amount, receipt and length are checked again I haven't thought about. Your call.

**Q50.** For a claim over £100.00, should the status stay `submitted` until the second approval, with the first approval shown in `history`? Should the same treasurer approving twice count once? Should the member get the 'approved' mail only after the final approval?

**A.** Yes. It stays `submitted` after the first approval, which shows in `history` as `first approval`. The same treasurer approving again changes nothing. The member gets the approved mail only after the second treasurer approves, because it's the same rule as the bank mandate.

**Q51.** Should the 18:00 digest go to every treasurer, including one whose own claim is listed, and should it show amounts and member names? Does it list only submitted claims, or also over-£100.00 claims needing a second approval and approved claims awaiting payment? If the server was down at 18:00 or when an overdue point passed, should the missed mail go out on restart (once only) or be skipped?

**A.** Every treasurer gets the `digest`, one each. It lists each waiting claim with its number and description. A claim over £100.00 with one approval is still waiting, so it's listed. Approved claims awaiting payment are chased by the overdue mail instead. Amounts, names and what happens to mail missed while the server was down I haven't thought about. Your call.

**Q52.** Is the 10-day `overdue` clock counted from the final approval (second approval for large claims)? Should the overdue mail be sent only once per claim ever, or again if the claim is rejected, resubmitted and approved again?

**A.** The ten days run from the approval that made the claim `approved`, so the second one for a big claim. If it's rejected or paid first, no mail goes. Whether it goes again after a resubmission and a fresh approval I haven't thought about. Your call.

**Q53.** What exactly should each email say: the paid email besides the bank reference (amount, `paid_on`, description), and the approved and rejected emails (amount, description)? If a mail fails permanently (e.g. `MAIL_COMMAND` always exits non-zero), should retries go on forever once a minute or stop after some attempts and be flagged?

**A.** The approved, rejected and paid mails have the claim's number and the amount written like `£37.25` in the subject. The rejected mail carries the reason word for word, and the paid mail carries the bank reference. A failed mail keeps being tried, at least once a minute, until it goes. Giving up or flagging it I haven't thought about.

**Q54.** When marking a claim paid, may the treasurer who approved it also pay it? Should `paid_on` be refused if it is in the future or before the spend date or approval? Can the same bank reference be used on more than one claim (e.g. one transfer covering several)?

**A.** I haven't thought about any of those. Your call.

**Q55.** Should treasurers (and the examiner) be able to list all members (e.g. `GET /members`, showing who is a treasurer or examiner)? May roles be changed after creation (e.g. `PUT /members/{id}`, never removing or demoting the last treasurer)? If a member is deleted while their claim is open, should treasurers still be able to decide it, and should the member's own actions (withdraw, resubmit) be refused?

**A.** Listing members and changing roles I haven't thought about. Your call. A removed member's claims stay: treasurers can still decide and pay them, and the mails go to the old address, because the group still owes them the money. The member can't log in any more, so they can't withdraw or resubmit.
