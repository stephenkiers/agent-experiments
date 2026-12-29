FIRST LIST

1. **Getting purchases in:** Only typed entries and two plain-text layouts exist, so Hannah, Tessa, Doreen and Jordan would likely never put anything in. We need bank and card statement import (or a feed), plus photo and emailed receipts, and a statement charge must be able to stand as a purchase with no itemised lines.

2. **Matching one payment across sources:** A receipt, its card charge and Graham's old spreadsheet row can differ in merchant name, date or total, so the same money gets counted twice. Meanwhile two real, identical coffees are flagged, and a mistaken "remove" has no undo.

3. **Who paid, and how:** Nothing records the card, account or family member behind a purchase, or whether it was business or personal money. Graham can't find the business expense on the personal card or spot a relative charging the shared store account.

4. **Paying only part of a bill:** Jordan sends family their share, or buys all the tickets and is paid back, but every purchase counts as wholly the user's spending. We need "who paid", "what my share was", and who still owes whom, including incoming e-transfers that settle it.

5. **Totals over time:** `totals` covers all of history, so nobody can ask what went on each child, project or person this month or year. It also needs a rule for which period a later return counts in.

6. **Kind of spending and budgets:** "For whom" and "project" don't say eating out, books, sports or medical. Tessa can't answer the insurer or check a budget, and Hannah can't see each child's sports costs.

7. **Recurring charges and price creep:** The son's forgotten subscription and a provider quietly charging Doreen more need detection of repeating charges, new ones and increases, and of expected ones that stop.

8. **Telling someone without being asked:** People who never open the tool need a short alert or digest for unusual, large or new-payee charges and anything waiting for review. Otherwise problems are found months late.

9. **Real receipts:** Tax, tips, deposits, fees, coupons, Jordan's staff discount and tax exemption, weighed goods and negative lines don't fit. Such receipts would be rejected or give a total that doesn't match what was charged.

10. **Fixing a mistake:** A purchase's merchant, date, currency or lines can't be edited, so one typo means undoing and re-entering, which loses splits, gifts and returns. People and projects can't be renamed, merged or retired either.

11. **Trust in automatic work:** There is no original receipt kept with each purchase, no "needs checking" list and no history of who changed what. A misread amount can't be verified, and a receipt that fails on retry appears to be dropped with only its ID reported.

12. **Helpers and privacy:** Doreen's son needs his own access showing what she sees, with changes recorded under his name. Jordan's mother and family members on shared accounts raise the question of who may see what, including gifts meant as surprises.

13. **An interface these people can use:** A command line suits perhaps only Graham. The others need something on a phone, readable and forgiving for Doreen, where confirming takes one tap.

14. **Assigning without itemising:** Hannah needs to mark a whole receipt for one child, or share it among "all the kids", in one step. A line also can't be both for a child and for hockey in one choice unless every combination becomes its own project.

15. **Smarter, correctable rules:** Text matching lets "oat" catch "goat cheese", and rules can't use the merchant or card, or split a line. A bad rule's assignments also stay after it is undone, so there should be a way to preview and reverse them.

16. **Money back that isn't a line return:** Insurance and medical reimbursements, benefits tied to Jordan's status, price adjustments, chargebacks, store credit and whole-bill refunds have nowhere to go. Spending would look higher than it really was.

17. **Getting information out:** An insurer, accountant or family member needs a readable report or CSV with dates and receipts attached. The backup is only for the engine to read back.

18. **Protecting the data:** This is a detailed picture of a family's money and a vulnerable person's habits. Encryption, sign-in, safe automatic backups and permanent deletion all need deciding.

19. **Foreign purchases:** A purchase abroad is charged to the card in the home currency with a fee. Without the charged amount or an exchange rate, it can't be matched or included in one overall total.

20. **What is out of scope:** Siegfried's net worth needs balances, investments and debts, which is a different product from tracking purchases. I'd confirm it is deliberately excluded so the design serves Graham first without half-building it.

SECOND LIST

1. **Tax and tip have nowhere to go.** The diner bill's lines sum to 53.64 but the card was charged 66.80, so the household needs tax and tip recorded and shared out (in proportion, evenly, or by hand) with a rule for leftover cents.
2. **One purchase can arrive as two slips.** The itemised bill and card slip need to be joined into one purchase, even though they differ in merchant spelling (`#0319` and `319`), time (11:42 and 10:44) and total (56.61 before tip, 66.80 after).
3. **There is no record of who paid or who owes whom.** `for` says who consumed an item, but a household will want to know which person or card paid, settle up, and record repayments.
4. **A saved purchase can't be corrected.** A typo, a forgotten line, a tip added later or a wrong date means undoing and re-entering, which loses assignments, splits, gifts and returns.
5. **Real receipts won't fit either reader.** This one has guest sections, indented modifiers, free (`N/C`) and 0.00 items, and a priced sub-item, so decide whether people type it in, photograph it, or get a new reader, and let them review the result before it is saved.
6. **Discounts and other adjustments are missing.** Coupons, loyalty rewards, bill-wide discounts, service charges, bottle deposits and cash rounding need negative or extra amounts that are allocated across lines.
7. **Refunds don't always match a line.** A shop refunds the item plus tax, which `return-add` rejects as more than the line, and there are also restocking fees, price adjustments, exchanges, store credit and whole-order refunds.
8. **Spending can't be viewed by period.** `totals` covers all time, while people will ask what was spent this month or year, per person or project, and whether a refund counts in the month of purchase or of return.
9. **There are no categories or budgets.** Similar tools answer "how much on groceries or eating out?" and warn when a monthly or project budget is nearly used up.
10. **Nothing checks against the bank or card statement.** Other tools import transactions, match them to receipts and show charges with no receipt, pending amounts that changed, and cash purchases.
11. **The duplicate check is both too strict and too loose.** It misses the same bill entered with and without tip or with a slightly different merchant name, and flags two genuine identical coffees on one day.
12. **The original receipt isn't kept.** People need the image or file later for returns, warranties, taxes and expense claims, ideally with reminders for return-by and warranty dates.
13. **Sharing many lines is tedious.** They will want to split or assign a whole bill or a guest's section at once, and save groups such as "the whole family, equally".
14. **Foreign purchases don't add up across currencies.** A card charges the home currency at its own rate plus fees, so record what was actually charged and decide whether combined totals are needed.
15. **People, projects and rules can't be tidied up.** There is no rename, remove, merge or close, and rules need editing, reordering and conditions such as merchant, since a match on "cola" catches both Diet Cola and Vanilla Cola Float.
16. **Several household members will want to use it from their phones.** That raises sign-in, who entered or changed what, two people entering the same bill at once, and something easier than a command line.
17. **Gifts can spoil surprises.** In a shared household the recipient could see their own present in `gift-year` or a purchase list, so gifts may need to be hidden from that person.
18. **Older amounts may not fit their currency's decimals.** A stored `1200.50` JPY or two-decimal KWD data is covered only by "keep their value", so decide how a fractional yen amount is printed, split and restored from an old backup.
19. **Regular bills must be entered by hand every time.** Rent, utilities and subscriptions usually repeat automatically or with a reminder.
20. **The data can't easily leave the tool, or be protected without effort.** People will want spreadsheet export for taxes and claims, plus scheduled, versioned backups, since `backup` overwrites the previous file.
