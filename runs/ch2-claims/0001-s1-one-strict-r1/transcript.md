# Questions put to the client, and the client's answers

**Q1.** Are there limits or rules on claim amounts, such as a maximum per claim, or a threshold above which a second person must approve?

**A.** Yes, two. The largest single claim is £500.00; anything bigger goes to a committee vote and is paid by invoice. Call that setting `largest_claim`. Over £100.00 it needs two different treasurers to approve, the same as our bank mandate, and £100.00 exactly needs only one. Call that setting `second_approval_over`.

**Q2.** Can a treasurer approve, reject or mark as paid their own claim, or must another treasurer do it?

**A.** A treasurer cannot approve their own claim; another treasurer has to. I buy more than anyone, and it must not look as if I pay myself. I haven't thought about rejecting or marking paid their own. Your call.

**Q3.** Should ordinary members see only their own claims, or everyone's? (Treasurers would see all.)

**A.** Only their own. What people spend, and what they get turned down for, is their own business. Treasurers see all of them.

**Q4.** Is there a time limit for claiming after the money was spent (for example 90 days), and if so, what happens to late claims?

**A.** Sixty days from the day the money was spent, and later than that is refused. A spend date in the future is refused too. Claims from last summer turn up after the year's accounts are closed. Call the setting `claim_window_days`.

**Q5.** Do members need to attach a receipt or proof of purchase, and if so, what form should it take (a link, an uploaded file, or handed over on paper)?

**A.** From £10.00 up they must say where the receipt is, and under that we don't ask. Nobody keeps the receipt for a ball of twine. It's words, not a file or a link: "paper, in the green tin" or "photo sent to the treasurer". Call the field `receipt`, and the limit setting `receipt_from`.

**Q6.** Does anything need to happen automatically over time, such as reminders to treasurers about waiting claims, or claims expiring? If so, what and when?

**A.** Each treasurer gets one mail a day at 18:00 UK time listing the claims waiting, and none on a day with nothing waiting. Call its kind `digest`. Expiring claims I haven't thought about. Your call.

**Q7.** Who should be emailed when a new claim is submitted: every treasurer straight away, a periodic digest, or nobody?

**A.** Nobody straight away. Each treasurer gets one `digest` mail at 18:00 UK time listing what's waiting. After the plant sale twenty claims come in an hour, and the evening is when I sit down to it anyway.

**Q8.** When a member is removed, what should happen to their unfinished claims (submitted, or approved but not yet paid)?

**A.** Their claims stay. They can still be approved and paid, and the mails still go to that person's address. They left the group, but the group still owes them the money.

**Q9.** Should a removed member's past claims and name be kept for the accounts, and can that person be re-added later with the same email?

**A.** Yes, their claims stay, and their name still shows in the export. Re-adding them with the same email I haven't thought about. Your call.

**Q10.** Can a member edit or withdraw a claim after sending it in, and up to what point?

**A.** They can withdraw their own claim while it's still `submitted`, and after that nothing more can happen to it. People find the receipt was for the wrong thing, and withdrawing saves me a rejection. Use `POST /claims/{id}/withdraw`. Editing a claim in place I haven't thought about.

**Q11.** After a claim is rejected, can it be changed and resubmitted, or does the member send a new one?

**A.** The member corrects it and sends it again, and it keeps its number. Most rejections are a wrong amount or a missing receipt, and one number per purchase keeps the books readable. Use `POST /claims/{id}/resubmit`.

**Q12.** Can a treasurer undo an approval, rejection or 'paid' mark made by mistake, and up to what point?

**A.** An approved claim can still be rejected, with a reason, right up until it's paid. A paid claim is final, because once the money has left the service can't get it back. Undoing a rejection I haven't thought about. Your call.

**Q13.** Must a claim be approved before it can be marked as paid, with no exceptions?

**A.** I haven't thought about that. Your call.

**Q14.** How do you pay people (bank transfer, cash), and do you need the service to store bank details or a payment reference?

**A.** Bank transfer. Marking a claim paid must give the bank reference, and may give the date paid, which is today if not given. Without the reference nobody can match a claim to the statement. Call them `reference` and `paid_on`. Storing bank details I haven't thought about.

**Q15.** Do you need a yearly total, export or budget categories for your accounts or AGM?

**A.** All three. `GET /summary` gives waiting, owed and paid this year, to the penny. `GET /export/claims.csv` has exactly my spreadsheet's columns: `number,member,category,spent_on,amount,status,paid_on,reference`. Categories come from a `categories.txt` file beside `server.py` that a treasurer can edit, and a claim with none is `other`.

**Q16.** Do you need a history of who approved, rejected or paid each claim and when, and should members be able to see it?

**A.** Yes. Each claim carries its `history`, with when, who and what for every step, because the examiner asks this every year. Whether members see it I haven't thought about.

**Q17.** Should the service warn about or block likely duplicate claims (same member, amount and date)?

**A.** Block it. Same member, amount, spend date and description, while the first isn't rejected or withdrawn, is refused with 409 and `duplicate_of` naming the first claim. Paying twice is the mistake that's hard to undo.

**Q18.** How long should a login link stay valid, and should it work only once?

**A.** Thirty minutes, and once only. This is about money, and half an hour is enough to find the email.

**Q19.** How long should someone stay logged in before they need a new link?

**A.** A treasurer's session lasts 8 hours, because they may use the shared laptop in the hall. A member's lasts 30 days on their own phone. `POST /logout` ends one at once.

**Q20.** Can treasurers promote or demote other members, or remove other treasurers, given that there must always be at least one?

**A.** A treasurer can remove another treasurer, but the last treasurer can't be removed. With nobody left, nobody can approve or add one. Promoting and demoting I haven't thought about. Your call.

**Q21.** Is there any other role, such as a chair or auditor, who needs to view claims or approve the treasurer's own?

**A.** Yes, the independent examiner. They can read every claim and change nothing; mark them with `"examiner": true` when adding the member. A treasurer's own claim is approved by another treasurer, not a chair.

**Q22.** How should the limits (`largest_claim`, `second_approval_over`, `claim_window_days`, `receipt_from`) be changed: by editing a file (if so, what name, folder and format), or through an endpoint (if so, which, and who may use it)?

**A.** Through an endpoint, not a file. `GET /settings` gives them all as one object and `PUT /settings` changes any of them. Only a treasurer may change them, and a change applies at once and is kept. The five are `receipt_from`, `second_approval_over`, `claim_window_days`, `largest_claim` and `mileage_rate`, because the committee votes on these at the annual meeting.

**Q23.** How does a claim get its category: does the member pick it when sending the claim in, or does a treasurer set it later, and what should the field or endpoint be called?

**A.** The member gives it when sending the claim in, in a field called `category`, picked from the list in `categories.txt`. A claim with none is `other`, and one not on the list is refused. A treasurer changing it later I haven't thought about.

**Q24.** What exact field names should `GET /summary` return for waiting, owed and paid this year, and may only treasurers and the examiner see it and the CSV export?

**A.** `waiting`, `owed` and `paid`, each a string like `"25.00"`. Yes, only treasurers and the examiner see the summary and the export.

**Q25.** When does your accounting year start, and does "paid this year" count claims by the date they were paid or the date the money was spent?

**A.** Our year runs 1 April to 31 March, as in the group's constitution. It counts claims by the date they were paid.

**Q26.** Which claims should the CSV export contain: every claim ever, including rejected and withdrawn ones, or only those from a particular year?

**A.** Every claim, one row each, oldest first. That includes rejected and withdrawn ones.

**Q27.** What should each `history` entry's fields be called, and how should "who" be shown (member id, name or email)?

**A.** Call them `at`, `by` and `what`. `at` is an ISO 8601 time and `by` is the member id. The examiner asks who did what and when every year.

**Q28.** When a rejected claim is resubmitted, is the 60-day limit judged against the original send date or the day it is resubmitted?

**A.** Neither. The 60 days are not counted again when it's resubmitted.

**Q29.** Should the 18:00 digest list only claims still needing approval, or also approved claims that are waiting to be paid?

**A.** It lists claims still waiting for approval. That includes a claim over £100.00 that has only one approval so far. Approved claims waiting to be paid I haven't thought about. Your call.
