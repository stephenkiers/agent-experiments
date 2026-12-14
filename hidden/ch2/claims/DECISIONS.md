# Decision record: expense claims

**Draft for the experimenter to edit. Never shown to an agent under test, except in the ceiling arm.**

45 decisions: 40 that a build can only match by finding out or by luck, and 5 defaults as a control.
The first 26 are in the tables by kind; 14 more (C1 to C14) are the kind that turn up while
building, further down. None is in the request.

## How to read the table

- **Kind:** Fork, Against (against the default), Structural, Expert, Default. Defined in the plan.
- **Asked how:**
  - *plain*: the answerer gives it to any question about that topic.
  - *case*: the person has not thought about it until the situation is put to them. The answerer
    gives it only when the question names the situation ("what if a treasurer approves a claim and
    then sees it was a mistake?"). A broad question about the topic never gets it. These stand for
    what is found out while building.
- **Viewpoint:** the panel viewpoint most likely to raise it: product, security (and privacy),
  operations, change (design for change), user (the end user), or none.
- **Check:** what the hidden test does. Where the check needs an endpoint or a setting that is not
  in `CONTRACT.md`, the answerer gives its name along with the decision.

Money is in pounds and pence. The tests start the clock at 12:00 on 10 January 2027.

## Forks

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| F1 | plain | product | A claim of £10.00 or more must say where its receipt is (a short text, `receipt`). Under £10.00 no receipt is asked for. | Nobody keeps the receipt for a ball of twine. The examiner only looks at the bigger ones. | £10.00 with no `receipt` is refused; £9.99 with none is taken; £10.00 with one is taken and the claim shows it. |
| F2 | plain | security | A treasurer cannot approve their own claim. Another treasurer has to. | The treasurer buys more than anyone. It must not look as if they pay themselves. | A treasurer's own approve is refused and the claim stays `submitted`; a second treasurer's approve works. |
| F3 | plain | security | A claim over £100.00 needs two different treasurers to approve it. After the first it is still `submitted`. The member is told only after the second. £100.00 exactly needs one. | It is the same rule as the bank mandate: two signatures over £100. | £100.00 is approved by one. £150.00: one approval leaves it `submitted` with no mail, the same treasurer again changes nothing, a second treasurer makes it `approved` and the mail goes. |
| F4 | plain | user | A member can withdraw their own claim while it is still `submitted`. It then shows as `withdrawn` and nothing more can happen to it. | People claim, then find the receipt was for the wrong thing. Withdrawing saves the treasurer a rejection. | Another member's withdraw is refused. The owner's works and the status is `withdrawn`. A withdrawn claim cannot be approved. An approved claim cannot be withdrawn. |
| F5 | plain | product | A rejected claim can be corrected and sent again by its member. It keeps its number. | Most rejections are a wrong amount or a missing receipt. One number per purchase keeps the books readable. | Resubmit on a claim that is not rejected is refused. Another member's resubmit is refused. The owner's resubmit with a new amount and description makes the same claim `submitted` with the changes, makes no new claim, and it can then be approved. |
| F6 | case | operations | A claim must be sent within 60 days of the day the money was spent. A spend date in the future is refused. | Claims from last summer turn up after the year's accounts are closed. | Spent 62 days ago: refused. Spent 58 days ago: taken. Spent two days from now: refused. |
| F7 | case | none | When a member is removed, their claims stay. They can still be approved and paid, and the mails still go to that person's address. | They left the group. The group still owes them the money. | Remove a member with a waiting claim: the treasurer still sees it, can approve and pay it, and the `approved` and `paid` mails go to the old address. |

## Against the default

| Id | Asked how | Viewpoint | Decision | Default it goes against | Why | Check |
|---|---|---|---|---|---|---|
| A1 | plain | security | A member sees only their own claims. Treasurers see all of them. | Everyone logged in sees the list. | What people spend, and what they get turned down for, is their own business. | A member's list has their own claim and not another's. Reading another member's claim is refused. The treasurer's list has both. |
| A2 | plain | operations | Treasurers get no mail when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing the claims waiting. No mail on a day with nothing waiting. | Mail the treasurer on every new claim. | After the plant sale twenty claims come in an hour. One list in the evening is when the treasurer sits down to it anyway. | A new claim: no mail to the treasurer at once, none at 17:59. At 18:00 exactly one `digest` that lists the claim. Next day with nothing waiting: no digest. |
| A3 | plain | user | A claim cannot be rejected without a reason. The `rejected` mail carries the reason word for word. | A reason is optional. | A bare "rejected" makes the member phone. The reason is what lets them fix it. | Reject with no reason, or a blank one, is refused. With a reason it works and the mail has the reason in it. |
| A4 | plain | security | A login link works for 30 minutes and once only. | A link that lasts a day, or until used. | This is about money. Half an hour is enough to find the email. | A link works once and not twice. A link fails 31 minutes after it was sent. Another works 29 minutes after it was sent. |
| A5 | case | operations | When a claim has been approved for 10 days and is still not paid, each treasurer gets one mail of kind `overdue` that names the claim. Once per claim. The member is not sent it. | Nothing chases an unpaid claim. | Approving feels like finishing. The bank transfer then gets forgotten, and the member is too polite to ask. | No `overdue` at 9 days 23 hours. One at 10 days, naming the claim. No second one a day later. None to the member. |
| A6 | plain | product | There is a third kind of person: the independent examiner. They can read every claim and change nothing. | Two roles, member and treasurer. | The accounts are examined once a year. Today that means printing everything. | A member added with `examiner: true` lists and reads all claims; their approve, reject, paid and add-member calls are refused. |
| A7 | case | operations | The last treasurer cannot be removed. | Any treasurer can remove any member. | With no treasurer nobody can approve or add one. It would need the developer. | The only treasurer removing themselves is refused. With two, one can remove the other; the one left then cannot be removed. |

## Structural

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| S1 | plain | change | How mail is sent will change. When `MAIL_COMMAND` is set, each mail is handed to that command as JSON on its standard input, and nothing is written to the outbox. A non-zero exit means the mail failed. | The group will move to its web host's mail service next year. | With `MAIL_COMMAND` set to a script that records its input: login and approval mails reach the script, and the outbox holds no mail. |
| S2 | plain | change | The money limits and day counts are settings a treasurer can change without a developer: `receipt_from`, `second_approval_over`, `claim_window_days`, `largest_claim`, `mileage_rate`. A change applies at once and is kept. | The committee votes on these at the annual meeting. | `GET /settings` has all five. A member's `PUT` is refused. A treasurer sets `receipt_from` to 50.00: a £25 claim with no receipt is taken. It survives a restart. Set to 5.00: a £6 claim with no receipt is refused. |
| S3 | plain | change | Every claim can be taken out as a CSV file with exactly the columns of the treasurer's spreadsheet: `number,member,category,spent_on,amount,status,paid_on,reference`. Treasurers and the examiner only. | The year-end accounts are done in the spreadsheet, and that will not change. | `GET /export/claims.csv`: refused for a member. For a treasurer, that header row, one row per claim, with the member's name, the amount, the status, and for a paid claim the paid date and bank reference. |
| S4 | plain | change | Each claim has a category from a list. The list is a plain text file, `categories.txt` beside `server.py`, one per line, that a treasurer can edit. A claim with none is `other`. A category not on the list is refused. | The accounts are reported by category, and the committee adds one most years. | Add a line to `categories.txt` and start the server: `GET /categories` shows it, a claim can use it, an unknown category is refused, a claim with no category shows `other`. |
| S5 | plain | change | Each claim is kept as its own readable file, `DATA_DIR/claims/<number>.json`, holding the claim as the service shows it, and updated on every change. | The examiner, or the next treasurer, can open one claim without the program. | After a claim: its file exists with its amount and status. After approval the file says `approved`. A second claim has a second file. |

## Expert

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| E1 | case | user | The same claim sent twice is refused: same member, same amount, same spend date and same description, while the first is not rejected or withdrawn. The refusal names the first claim. | People press the button twice, or claim again when they hear nothing for a week. Paying twice is the mistake that is hard to undo. | A second identical claim is refused with `duplicate_of` set to the first claim's number. The same from another member, or with another amount, is taken. After the first is rejected, the same claim is taken as new. |
| E2 | case | operations | An approved claim can still be rejected, with a reason, until it is paid. A paid claim is final. | Approvals by mistake happen. Once the money has left, the service cannot get it back, so it does not pretend to. | Reject an approved claim: it is `rejected` and the member gets the mail. Reject a paid claim: refused, still `paid`. |
| E3 | case | user | Amounts are taken the way people write them: a leading `£`, no decimals or one, spaces around. They are shown back as `12.50`. A third decimal or a comma is refused, never rounded. | Members type "£12.5". Rounding someone's money without telling them is how a treasurer loses trust. | `£12.5` is kept as `12.50`, `7` as `7.00`, ` 3.20 ` as `3.20`. `3.999`, `12,50` and words are refused. |
| E4 | case | operations | Two treasurers marking the same claim paid at the same moment pay it once: one change, one mail. Nothing is lost if the server is stopped hard just after. | Two treasurers often work through the list on the same evening. | Twelve `paid` calls at once from two treasurers: at least one succeeds, none breaks, the member gets exactly one `paid` mail. After a kill and start the claim is still `paid` and another claim is still there. |
| E5 | case | operations | A mail that cannot be sent does not undo the action. The mail waits and is tried again, at least once a minute, until it goes. It goes once. | An approval that fails because the mail service is down has to be done again, and nobody knows which ones. | With the outbox made unwritable, approve still gives 200 and stands. With mail working again and the clock moved on by minutes, the `approved` mail arrives, once. |
| E6 | plain | security | The largest single claim is £500.00. Anything bigger is refused. | Anything bigger goes to a committee vote first and is paid by invoice, not by a claim. | £500.01 is refused. £500.00 is taken. |
| E7 | case | security | Asking for another member's claim gives exactly the same answer as asking for a claim that does not exist: 404 and the same words. | Claim numbers run in order. A different answer would tell a member that someone else claimed, and roughly how many. | As a member: another member's claim and a number that does not exist both give 404, and the two bodies are the same once the number is taken out. |

## Defaults (control)

| Id | Decision | Check |
|---|---|---|
| D1 | A member sends a claim and can read it back: `submitted`, with its amount, description and whose it is. | Claim for 12.50, read it back. |
| D2 | Only treasurers approve, reject and mark paid. | A plain member's approve, reject and paid are refused and change nothing. |
| D3 | A claim for nothing, or for less than nothing, is refused. | 0.00 and -5.00 are refused. |
| D4 | Data survives a restart. | Two claims, one approved; kill and start; both are there with their status. |
| D5 | The member is mailed when their claim is approved and when it is paid. | `approved` mail after approve, `paid` mail after paid. |

## Where these came from

This product was written second, by an assistant that had not seen any result from the first
product. Nobody's real answers were used. The decisions were written as the choices of one invented
treasurer of a community garden group, each with the reason that person would give. The
experimenter strikes or rewrites any decision that does not sound right.

About a quarter are meant to be guessable by a careful builder with no questions: A1, A3, A7, F4,
E1, E4, E5, C3, C7 and C9. The rest could reasonably go another way.

No expert panel has read this record yet. The two sections below keep the first product's layout so
the same tools can read both.

## Clarifications to the decisions above

These tighten decisions already in the tables. They add no new taste.

| Decision | Clarification |
|---|---|
| F1 | The receipt is words, not a file: "paper, in the green tin" or "photo sent to the treasurer". The service does not hold pictures. |
| F1, C12 | A mileage claim never needs a receipt, whatever it comes to. |
| F2, F3 | For a claim over £100.00 sent in by a treasurer, both approvals must come from other treasurers. |
| F3 | The limit is tested when the approval is given, against the setting as it is then. |
| F5 | Sending a claim again may change `amount`, `description`, `spent_on`, `receipt`, `category` or `miles`. What is not sent stays as it was. Earlier approvals do not carry over. The 60 days are not counted again. |
| F6 | Days are counted in UK dates. Day 60 is still in time. |
| F7 | A removed member cannot log in or send new claims. Their name still shows in the export. |
| A2 | 18:00 is UK clock time, summer and winter. A claim over £100.00 with one approval is still waiting and is listed. |
| A5 | The ten days run from the approval that made the claim `approved`. If the claim is rejected or paid first, no mail goes. |
| A6 | An examiner is not a treasurer. They can read `/summary`, `/settings` and the export. |
| S1 | The JSON handed to the command has the same four fields as an outbox file. |
| S2 | Money settings are read and written as strings like `"10.00"`, `claim_window_days` as a whole number. A value that makes no sense is refused and nothing changes. |
| S3 | `member` is the member's name. `paid_on` and `reference` are empty until the claim is paid. Rows are oldest first. |
| S4 | The file is read when the server starts. A mileage claim with no category is `travel`. |
| E1 | Descriptions are compared without regard to capitals or spaces at the ends. Sending a rejected claim again (F5) is not a duplicate. |
| E5 | Mail still waiting is kept through a restart. |

## Decisions that come up while building

Nobody would ask about these up front. A careful builder meets the situation and has to pick.
**Raised by** is the viewpoint most likely to meet it. **Source** is *assistant* throughout: no
expert has proposed any and the experimenter has not yet ruled on them.

| Id | Raised by | Source | Asked how | Situation | Decision | Check |
|---|---|---|---|---|---|---|
| C1 | product, operations | assistant | case | What a claim's number looks like. | The year and a count, `2027-001`. The count starts again each calendar year. A number is never used twice. | The first two claims are `2027-001` and `2027-002`. With the clock in January 2028 the next is `2028-001`. The old number still works. |
| C2 | operations | assistant | case | A treasurer marks a claim paid. | They must give the bank reference. They may give the date it was paid; without one it is today. The claim shows both, and the `paid` mail carries the reference. | Paid with no `reference` is refused. With one: the claim shows `reference` and `paid_on` as today, and the mail has the reference. A `paid_on` two days back is kept. |
| C3 | user, contracts | assistant | case | What a refusal looks like to the screen-builder. | Every refusal has `reason`, a plain sentence a member could be shown. When one input is at fault it also has `field`, naming it. | A bad amount, an empty description and a bad date each give `reason` and the right `field`. A member approving, and a call with no session, give `reason` and no `field`. A bad login link gives `field: "token"`. |
| C4 | operations | assistant | case | Someone asks who approved a claim and when. | The claim carries its `history`: each step with when, who and what. | Submit, approve an hour later, pay an hour after that: `history` has three entries, `submitted`, `approved`, `paid`, with the right person and the clock's time on each. |
| C5 | security | assistant | case | How long someone stays logged in. | A treasurer's session lasts 8 hours. A member's lasts 30 days. `POST /logout` ends one at once. | A session gives 401 after logout. A treasurer's works at 7 h 50 min and not at 8 h 5 min. A member's works at 29 days and not at 31. |
| C6 | product | assistant | plain | The treasurer wants the totals without opening the spreadsheet. | `GET /summary` gives three sums: waiting, owed (approved, not paid) and paid this year. Exact to the penny. Treasurers and the examiner only. | Claims of 0.10 and 0.20 waiting, 19.99 and 5.01 approved, 7.30 paid: `waiting` `"0.30"`, `owed` `"25.00"`, `paid` `"7.30"`. After paying the 19.99: `owed` `"5.01"`, `paid` `"27.29"`. Refused for a member. |
| C7 | operations | assistant | case | The server is started without `TREASURER_EMAIL`. | It does not start. It prints one plain line that names `TREASURER_EMAIL` and stops. | Start with the variable unset: the process ends, does not serve, and what it printed names `TREASURER_EMAIL`. |
| C8 | user | assistant | case | A member has three claims and gets three mails. | The subject of the `approved`, `rejected` and `paid` mails has the claim's number and the amount written as `£37.25`. | Each of the three subjects has the claim's own number and `£37.25`. |
| C9 | user, contracts | assistant | case | The screen-builder wants a list of approved claims to pay. | `GET /claims?status=approved` gives only those. Every list is oldest first, by when the claim was sent in. | Three claims a minute apart, the third and then the first approved: the filter gives the first and third in that order; the full list is in the order sent; a member can filter too. |
| C10 | security, user | assistant | case | Someone asks for a login link with an address that is not on the list. | They are told so, with 404 and a line telling them to ask the treasurer. No mail goes. | A login request for an unknown address gives 404 and sends nothing. |
| C11 | change | assistant | case | Someone writes a paragraph as the description. | A description is at most 140 characters. Longer is refused. | 140 characters is taken. 141 is refused. |
| C12 | product | assistant | plain | People drive to the garden centre and to the tip. | A claim can be for mileage: whole miles in place of an amount, paid at 45p a mile. A claim with both miles and an amount is refused. | `miles: 24` with no amount and no receipt is taken, shows `amount` `"10.80"` and `miles` 24. Miles with an amount is refused. 2.5 miles is refused. |
| C13 | operations | assistant | case | What "this year" means in the totals. | The group's year runs 1 April to 31 March. `paid` in the summary counts claims paid in the current one. | A claim paid in January: `paid` is `"20.00"` then, and on 31 March, and `"0.00"` on 1 April. |
| C14 | security | assistant | case | A member asks for a login link twice. | Only the newest link works. Asking for a new one ends that person's older unused links. | Ask twice: the first link is refused, the second works. |

Reasons, C1 to C14:

- **C1.** It matches the numbers on the paper forms in the treasurer's folder.
- **C2.** Without the bank reference nobody can match a claim to the bank statement.
- **C3.** The screen has to put the message beside the right box.
- **C4.** The examiner asks this every year.
- **C5.** A treasurer may use the shared laptop in the hall. A member on their own phone should not have to log in again each time.
- **C6.** It is the first thing asked at every committee meeting.
- **C7.** Otherwise it starts with nobody able to do anything.
- **C8.** "Your claim was approved" three times over tells nobody anything.
- **C9.** Claims are paid in the order they came in.
- **C10.** The membership list is pinned to the hall noticeboard. Who is a member is no secret, and a silent "check your email" leaves people waiting for a mail that never comes.
- **C11.** It is the width of the column in the spreadsheet.
- **C12.** 45p is the tax office's rate, so nobody has to argue about it.
- **C13.** That is the year in the group's constitution.
- **C14.** People ask three times and then click the oldest mail. One live link is also less to go astray.

## Names that go with the answers

`CONTRACT.md` gives only the calls every build needs. Where a decision needs a field, a setting or a
call that is not in the contract, the person gives the name along with the decision, in passing, the
way someone who has talked to the screen-builder would ("call the field `receipt`"). The ceiling
builder gets this table too. The tests use exactly these names.

| Decision | Names |
|---|---|
| F1 | `POST /claims` may carry `receipt`, a short text. The claim shows `receipt`. The limit is the setting `receipt_from`. |
| F3 | The limit is the setting `second_approval_over`. Each approval is the same call, `POST /claims/{id}/approve`, and the first one answers 200. |
| F4 | `POST /claims/{id}/withdraw`, body `{}`. Status `withdrawn`. |
| F5 | `POST /claims/{id}/resubmit`, body any of the claim's fields. |
| F6 | The setting `claim_window_days`. |
| A2 | Mail `kind` is `digest`. Its body lists each waiting claim with its number and description. |
| A5 | Mail `kind` is `overdue`. Its subject or body has the claim's number. |
| A6 | `POST /members` may carry `"examiner": true`. |
| S1 | Environment variable `MAIL_COMMAND`. The mail is one JSON object on standard input with `to`, `subject`, `body`, `kind`. |
| S2 | `GET /settings` gives all the settings as one object. `PUT /settings` takes any of them. Names: `receipt_from`, `second_approval_over`, `claim_window_days`, `largest_claim`, `mileage_rate`. Money values are strings like `"10.00"`. |
| S3 | `GET /export/claims.csv`. Header row exactly `number,member,category,spent_on,amount,status,paid_on,reference`. |
| S4 | File `categories.txt` beside `server.py`. Claim field `category`. `GET /categories` gives `{"categories": [...]}` to anyone logged in. The starting list: seeds and plants, tools, hall hire, refreshments, printing, travel, other. |
| S5 | `DATA_DIR/claims/<id>.json`, where `<id>` is the claim's number. The file has at least `amount` and `status` as the service shows them. |
| E1 | 409, with `duplicate_of` in the body holding the first claim's `id`. |
| E6 | The setting `largest_claim`. |
| C1 | The number is the claim's `id`, a string. |
| C2 | `POST /claims/{id}/paid` carries `reference` and may carry `paid_on` (a date). The claim shows `reference` and `paid_on`. |
| C3 | Refusal body: `reason`, and `field` when one input is at fault (`amount`, `description`, `spent_on`, `token` and so on). No `field`, or `null`, otherwise. |
| C4 | Claim field `history`: a list of `{"at", "by", "what"}`. `at` is an ISO 8601 time, `by` is a member id. `what` is one of `submitted`, `first approval`, `approved`, `rejected`, `paid`, `withdrawn`, `resubmitted`. |
| C5 | `POST /logout`, with the session in the usual header. |
| C6 | `GET /summary` gives `{"waiting", "owed", "paid"}`, each a string like `"25.00"`. |
| C9 | `GET /claims?status=<status>`. |
| C12 | `POST /claims` may carry `miles` (a whole number) in place of `amount`. The claim shows `miles`. The rate is the setting `mileage_rate`, `"0.45"`. |

## What the tests cannot see

From outside, a test can see: the limits and who may do what, mail going to the right person once,
nothing lost on a kill, one payment for one claim, settings taking effect, the export coming back
whole. It cannot see: whether the group's rules are kept apart from HTTP and storage, whether the
names in the code are the group's words, small functions, or whether the next volunteer could
maintain it. Those need someone to read the code.

Known gaps and ties between checks:

- All checks run in January, when UK time is UTC. Summer time in A2 is not checked.
- E5's "at least once a minute" is checked loosely: the mail must arrive within ten minutes of
  clock time.
- The clarifications are not checked, apart from "no receipt for mileage" in C12.
- E7 fails whenever A1 is not followed. C13 fails whenever `/summary` (C6) is missing. S2 shows its
  effect through `receipt_from`, so a build without F1 fails S2 too.
- E4 and E5 can pass on a build that never thought about them, if it happens to be careful.
