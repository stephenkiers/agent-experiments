FIRST LIST

1. **Nothing comes in by itself.** Every purchase has to be typed or supplied as a text file in one of two layouts, so Hannah, Tessa, Doreen and Jordan would record little or nothing. Is import of bank and card statements, e-receipts or receipt photos planned? Without it, the tool serves only Graham.

2. **There is no record of how something was paid.** Without the card or account, and who made the charge, Graham cannot spot family members charging a shared store account or a business purchase on a personal card. A project says what a line was for, not whose money paid for it or whether the business owes it back.

3. **Recurring charges and price rises go unnoticed.** The son's forgotten subscription, Doreen's provider quietly charging more and Siegfried's waste all need repeating payments to be detected, listed and flagged when new or changed.

4. **Nothing prompts anyone to look.** People need a "new or unusual since last time" view (unknown merchant, large amount, unexpected spender) that they can mark as recognised or query. This matters most for Doreen, where a sales-pressure purchase may need action while it can still be cancelled.

5. **A statement charge and its receipt would count twice.** The duplicate check needs the same merchant, date and total, which misses "CORNER MKT #114" posted two days later, yet flags two real identical coffees. A mistaken `keep:false` also has no listed way back.

6. **A purchase cannot be corrected.** A wrong date, amount or description means undoing and re-entering, which loses splits, gifts and returns; people and projects cannot be renamed, merged or removed either.

7. **Real receipts have tax, tips, discounts, deposits and fees.** Lines cannot be negative, so Jordan's staff discount or a coupon has nowhere to go, and a status-based tax exemption is invisible. The sum may not match what was actually charged.

8. **The whole bill is not the same as what the user spent.** There is no payer, amount owed or repayment, so Jordan's group tickets inflate his spending. His e-transfer to family has no receipt that shows only his share.

9. **Totals cannot be limited to a period.** `totals` adds up all time, so "what did each child cost this year" or "what did I spend in March" cannot be answered directly, and there are no budgets to compare against.

10. **There are no categories.** A line is only for a person or project, so eating out, books, sports or medical costs cannot be totalled, especially alongside which child they were for.

11. **Assigning is still too much work.** Hannah and Tessa need to label a whole purchase or a merchant in one step, and leaving things unitemised should still give useful answers. Rules match only description text, so a short word like "tea" also catches "steak", with no preview before `rule-apply`.

12. **Records cannot be shown as evidence.** Tessa's insurer and Graham's accountant need a dated report or spreadsheet export with the original receipts attached; the original text and images are not kept as part of a purchase.

13. **There is no sharing or access control.** Doreen's son, Graham's spouse and Jordan's joint-account mother need their own access, with limits and a record of who changed what. Otherwise gift surprises and private purchases are exposed.

14. **People cannot check what was done for them.** `reason` covers assignment only, so imports, duplicate removals, edits and failed or waiting receipts also need a visible history and a clear "needs your attention" list.

15. **Refunds do not always belong to one line.** Whole-order refunds, price adjustments, refunds including tax, store credit and returns made months later need handling, as does a refund that arrives on a statement with no obvious purchase.

16. **Foreign purchases never add together.** A trip or an online order leaves separate totals per currency, with no record of the home-currency amount the card actually charged or its exchange fee.

17. **Fixed budgets need money coming in and bills coming up.** Doreen and Tessa need to know whether what is left will last, which needs income, balances, cash spending and expected payments.

18. **Siegfried's net worth is entirely outside the design.** Accounts, investments, property and debts are not purchases, so ask whether this is deliberately out of scope.

19. **The data is very sensitive and easy to lose or leak.** A backup holds a household's whole financial life and nothing says it is encrypted, automatic or safe from being overwritten. Restore also works only on an empty database.

20. **There is no usable way in for non-technical people.** A command line with internal ids rules out most of the six, so ask what phone or web experience will sit on top, including large, plain views for Doreen.

SECOND LIST

1. **Tax and tip have nowhere to go.** The diner bill has 53.64 in items, 2.97 tax and a 10.19 tip, so what left the account was 66.80; we need charges that are shared across people in proportion to their items, with a stated rule for rounding and for returns.
2. **Two slips are one purchase.** The card slip shows a different merchant spelling, time and total (66.80 against 56.61), so entering both would count the meal twice without any duplicate warning; there should be a way to attach a payment slip or a later tip to an existing purchase.
3. **Nothing records who paid or who owes whom.** A household will want the payer, the payment method, balances between people and a "settled up" entry, as shared-expense apps offer.
4. **A saved purchase cannot be corrected.** A wrong date, amount, merchant or missing line means undoing and re-entering, which loses splits, returns and gift marks.
5. **The real receipt cannot be read by either reader.** People will expect to photograph or scan paper slips and then check and fix the result before it is saved, with the original image kept as proof.
6. **Discounts, coupons, deposits and fees cannot be entered**, since amounts have no sign. Decide whether a discount reduces one line or is spread over the whole purchase.
7. **Totals cover all time only.** The first household questions will be "what did we spend this month" and "what did Ana cost this year", so totals need date ranges.
8. **There are no spending categories or budgets.** "Groceries" or "eating out" is neither a person nor a project, and most budgeting tools are built around it.
9. **Shared items are tedious.** People need to assign or split a whole purchase at once, name a group such as "everyone", and save a usual split that rules can apply.
10. **Receipt structure needs a policy.** Decide whether modifiers such as the 3.98 pancakes are their own lines or part of the omelette, whether 0.00 and "N/C" items are kept, and whether "Guest 01" can be mapped to a person.
11. **Matching against bank and card statements is missing.** Importing them would catch forgotten purchases, confirm final charges including tips, and show refunds that actually arrived.
12. **Duplicate checking is both too strict and too loose.** Two identical coffees on one day are flagged, while the same receipt with a slightly different merchant name, such as "#0319" and "319", is missed.
13. **Refunds do not always mirror the purchase.** They can include tax, arrive as store credit or cash for a different person, be an exchange, or cancel a tip-inclusive charge, none of which a line amount can express.
14. **Spending abroad is never combined.** Totals are per currency, so a household will want a home currency and the amount the card was actually charged, including conversion fees.
15. **Several people will use it, and gifts are meant to be secret.** Ask whether there are separate users, whether the recipient can be prevented from seeing their gift, and who changed what.
16. **People, projects and rules change over time.** There is no renaming, merging or archiving, and rules cannot be edited, reordered or limited to a merchant, so a short match such as "oat" can assign the wrong things.
17. **Recurring costs must be typed each time.** Rent, utilities and subscriptions should repeat automatically or at least be copied from last month.
18. **The data cannot be taken out in a usable form.** People will want a CSV or spreadsheet export for taxes, reimbursements and moving to another tool.
19. **Backups depend on someone remembering.** Ask for scheduled backups kept off the machine, protection for the file since it holds private data, and a promise that old backups still restore after updates.
20. **Return windows and warranties are not tracked.** Keeping a "return by" or "warranty until" date with a reminder is a common reason households save receipts at all.
