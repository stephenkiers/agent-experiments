# Questions put to the client, and the client's answers

**Q1.** Can a treasurer approve, reject or mark as paid their own claim, or must another treasurer do it? If there is only one treasurer, what should happen to their claims?

**A.** A treasurer cannot approve their own claim. Another treasurer has to, because they buy more than anyone and it must not look as if they pay themselves. What happens with only one treasurer I haven't thought about. Your call.

**Q2.** Does any claim need two people to approve it, for example above a certain amount? If so, what is the limit and who can be the second approver?

**A.** Yes. A claim over £100.00 needs two different treasurers to approve it, the same as the two signatures on the bank mandate. £100.00 exactly needs only one. Call the setting `second_approval_over`. Both approvals use the same approve call, and the second has to come from a different treasurer than the first.

**Q3.** Should members see only their own claims (with treasurers seeing all), or can every member see everyone's claims?

**A.** Members see only their own claims, and treasurers see all of them. What people spend, and what they get turned down for, is their own business.

**Q4.** Do members need to attach a receipt or proof of purchase, and can a claim be approved without one?

**A.** A claim of £10.00 or more must say where its receipt is. That is a short bit of text like "paper, in the green tin", not a file, and the field is called `receipt`. Under £10.00 no receipt is asked for, because nobody keeps the receipt for a ball of twine. Call the limit `receipt_from`.

**Q5.** How do you actually pay people (bank transfer, cash, cheque), and do you need the service to store any payment details such as bank account numbers?

**A.** We pay by bank transfer. Whether the service should store bank details I haven't thought about. Your call.

**Q6.** Is there a time limit for claiming, such as within 90 days of the spend date, and what should happen to a late claim?

**A.** Sixty days from the day the money was spent, and a late claim is refused. Claims from last summer turn up after the year's accounts are closed. Call the setting `claim_window_days`.

**Q7.** Are there any limits on the amount of a claim, such as a maximum per claim or per member per year?

**A.** The largest single claim is £500.00, and anything bigger is refused. Anything bigger goes to a committee vote and is paid by invoice. Call the setting `largest_claim`. A limit per member per year I haven't thought about. Your call.

**Q8.** Can a member edit or withdraw a claim after sending it in, and if so up to what point?

**A.** A member can withdraw their own claim while it is still `submitted`. After that it shows as `withdrawn` and nothing more can happen to it. It saves the treasurer a rejection. Use `POST /claims/{id}/withdraw`. Editing a claim after sending it I haven't thought about. Your call.

**Q9.** After a rejection, should the member send a new claim, or be able to correct and resubmit the same one?

**A.** They correct it and send the same one again, and it keeps its number. One number per purchase keeps the books readable. Use `POST /claims/{id}/resubmit`.

**Q10.** Can a treasurer undo an approval, rejection or 'paid' mark made by mistake, and if so which of these?

**A.** An approved claim can still be rejected, with a reason, until it is paid. A paid claim is final. Once the money has left, the service cannot get it back, so it shouldn't pretend to. Undoing a rejection I haven't thought about. Your call.

**Q11.** Should anything happen automatically if a claim sits waiting, such as reminding the treasurer or member, and after how many days?

**A.** Each treasurer gets one mail a day at 18:00 UK time, of kind `digest`, listing the claims that are waiting. That's when the treasurer sits down to it anyway.

**Q12.** Who should be emailed when a new claim comes in: every treasurer, one named person, or nobody? Should it be immediate or a periodic summary?

**A.** Nobody is mailed when a claim comes in. Each treasurer gets one `digest` mail a day at 18:00 UK time listing what is waiting, and none on a day with nothing waiting. After the plant sale twenty claims can come in within an hour.

**Q13.** When a member is removed, what should happen to their unpaid claims (still payable, cancelled, or block removal until they're settled)?

**A.** Their claims stay. They can still be approved and paid, and the mails still go to their old address. They left the group, but the group still owes them the money.

**Q14.** Should a removed member's past claims be kept for the accounts, and can they be added back later with the same email?

**A.** Yes, their claims are kept, and their name still shows in the export. Adding them back later with the same email I haven't thought about. Your call.

**Q15.** Can a treasurer change whether an existing member is a treasurer, and how does the role get handed over if the first treasurer leaves?

**A.** The last treasurer cannot be removed. With no treasurer, nobody could approve claims or add a new treasurer. So the new treasurer has to be added before the old one goes. Changing an existing member's role I haven't thought about. Your call.

**Q16.** Do you need a history of who approved, rejected or paid each claim and when, and who should be able to see it?

**A.** Yes. Each claim carries its `history`: every step with when it happened, who did it and what it was. The examiner asks this every year. It's part of the claim, so anyone who can see the claim can see its history.

**Q17.** Do you need to export or total claims for your accounts or annual meeting, and if so what information and in what format?

**A.** Yes, a CSV with exactly the spreadsheet's columns: `number,member,category,spent_on,amount,status,paid_on,reference`. Make it `GET /export/claims.csv`, for treasurers and the examiner only, because the year-end accounts are done in that spreadsheet. For the totals, add `GET /summary` with waiting, owed and paid this year, exact to the penny. That's the first thing asked at every committee meeting.

**Q18.** Do claims need a category or budget (e.g. seeds, tools, events), or is a description enough?

**A.** Yes, a `category` from a list. The list is a plain text file, `categories.txt` beside `server.py`, one category per line, so a treasurer can edit it. A claim with no category is `other`, and one not on the list is refused. The accounts are reported by category, and the committee adds one most years.

**Q19.** Should the service warn the treasurer about likely duplicate claims (same member, amount and date), or refuse them?

**A.** Refuse them, and name the first claim in the refusal: a 409 with `duplicate_of` holding the first claim's id. It counts as a duplicate when the member, amount, spend date and description all match, while the first claim isn't rejected or withdrawn. Paying twice is the mistake that's hard to undo.

**Q20.** How long should a login link stay usable, and how long should someone stay logged in before needing a new link?

**A.** A login link works for 30 minutes and only once, since this is about money. A treasurer's session lasts 8 hours, because they may use the shared laptop in the hall. A member's lasts 30 days, so they don't have to log in each time on their own phone. `POST /logout` ends a session at once.

**Q21.** Do you have rules about how long claim records must be kept or when personal data must be deleted?

**A.** I haven't thought about that. Your call.

**Q22.** Who is the examiner, how should they be given access (for example a flag when a treasurer adds them with `POST /members`), and apart from the CSV, what can they see or do?

**A.** The examiner is someone outside the committee who checks the accounts once a year. A treasurer adds them with `POST /members` carrying `"examiner": true`. They can read every claim, `/summary`, `/settings` and the export, and they can change nothing. Today that means printing everything.

**Q23.** You named `second_approval_over`, `receipt_from`, `claim_window_days` and `largest_claim`: who changes these, and how (a file you edit, or an API call by a treasurer)?

**A.** A treasurer changes them through the service, with no developer involved: `GET /settings` gives them all and `PUT /settings` takes any of them. A change applies at once and is kept. The committee votes on these at the annual meeting.

**Q24.** In the CSV, what goes in `reference`, and if it's the bank transfer reference, does the treasurer type it in when marking a claim as paid and is it required?

**A.** It's the bank transfer reference, and yes, the treasurer must give it when marking a claim paid with `POST /claims/{id}/paid`. Without it nobody can match a claim to the bank statement. They may also give `paid_on`; without one it's today.

**Q25.** When does your accounting year start, and does "paid this year" in the summary go by the date the claim was marked paid?

**A.** Our year runs 1 April to 31 March, as in the group's constitution. `paid` in the summary counts claims paid in the current one.

**Q26.** Who may see `GET /summary`: treasurers only, the examiner too, or every member?

**A.** Treasurers and the examiner only. A member is refused.

**Q27.** When a rejected claim is resubmitted, is the 60-day limit checked against the original send date (so a correction is still allowed later) or against the day it is resubmitted?

**A.** The 60 days are not counted again when a rejected claim is resubmitted, so a correction is still allowed later.

**Q28.** A treasurer can't approve their own claim, but may they mark it as paid once others have approved it?

**A.** I haven't thought about that. Your call.

**Q29.** Should the 18:00 digest list only claims still needing approval, or also approved claims waiting to be paid?

**A.** It lists the claims waiting for approval, and that includes a claim over £100.00 that has had only its first approval.

**Q30.** If a treasurer who gave the first of two approvals is removed before the second, does their approval still count?

**A.** I haven't thought about that. Your call.

**Q31.** What should the `member` column in the CSV hold (name, email or ID number), and does the CSV cover every claim ever or only the current accounting year?

**A.** The member's name. Every claim can be taken out, not just this year's.

**Q32.** Does `number` need to carry on from the numbering in your existing spreadsheet, and if so what is the first number the service should use?

**A.** No. The number is the year and a count, like `2027-001`, and the count starts again each calendar year. It matches the numbers on the paper forms. It's the claim's `id`, as a string.
