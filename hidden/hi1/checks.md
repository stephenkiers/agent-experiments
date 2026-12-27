1. Given a made-up iPhone photo of a receipt, when it is added, a receipt with its items is created.
2. Given a skewed, low-contrast receipt photo with a wide background, when it is added, the image passed to the stand-in reader is straightened, cropped and higher in contrast.
3. When a receipt photo or file has been added and read, the original can be retrieved byte for byte alongside the result.
4. Given a stand-in mailbox holding a made-up Home Depot receipt email, when ingestion runs, a matching purchase is created.
5. Given a made-up sender that is not yet configured, when you add it and its receipt email arrives, a purchase is created.
6. Given a stand-in Home Depot with a new receipt and a signed-in session, when the download runs, the purchase is added without any manual file handling.
7. Given a download completed after signing in with a made-up password, when the tool's stored files, database and logs are searched, the password is not found.
8. Given a stand-in download source that rejects the session, when the download runs, the tool reports that it has stopped working.
9. When another program calls the health check while a stand-in ingestion source is failing, the response identifies that source as unhealthy.
10. Given a made-up McDonald's app screenshot, when it is added, a purchase with its items is created.
11. Given a receipt showing store, branch, date, quantities, prices, tax, tip, discount and total, when it is read, the saved purchase holds each of those values.
12. Given a photo whose stored location is at the store, when it is added, the receipt is tagged with that location.
13. Given a photo located far from the store printed on the receipt, when it is added, the purchase's store location is the printed address.
14. Given that same kind of mismatch, the audit log records both the photo location and the printed address, and that they disagree.
15. Given a stand-in AI that expands a made-up short code, when the receipt is read, the item shows the expanded description.
16. When an item has been given a better description, the original receipt wording is still shown with it.
17. Given a receipt whose items do not add up to its total, when it is added, it is saved and flagged for checking.
18. Given a stand-in AI that reports low confidence about an item, when the receipt is saved, that value is marked as a guess.
19. Given a purchase added by photo, when the same purchase arrives by email, it is flagged as a likely duplicate.
20. When you confirm a flagged duplicate, its amount is counted once in totals.
21. When you confirm a flagged duplicate, both source files are attached to the one purchase.
22. Given an earlier purchase of an item, when its return receipt is added, a negative purchase linked to the original item is recorded.
23. Given a product code whose description you have saved, when that code appears on a new receipt, the description is filled in automatically.
24. When a stand-in product lookup service is called, the request contains nothing beyond the product code, store name and item wording.
25. When you share an item among four people without entering shares, each is given 25%.
26. Given a shared item whose edited shares do not total the whole, when you try to continue, the tool blocks you.
27. When costs are assigned to a made-up family member, no debt or payment request is created.
28. When you record an item as a gift to a named person, it does not appear in that person's own consumption.
29. Given several gifts to one person across two years, when you view one year, the gifted amount includes only that year's gifts.
30. When a receipt is added and nothing is assigned, it is saved.
31. Given that you have repeatedly assigned a made-up milk item to one person, when it appears on a new receipt, the tool suggests a rule for it and does not assign the item until you approve.
32. Given an item with no history and no matching rule, when its receipt is added, the item is left unassigned.
33. When you correct an automatic assignment, your choice replaces it.
34. When a rule assigns an item automatically, the audit trail names that rule.
35. Given a receipt with tax, tip and a receipt-wide discount over unequally priced items split between people, when shares are totalled, they equal the amount paid to the cent.
36. When you search for a brand name, each matching purchase is returned with its date and store.
37. Given matching purchases assigned to different people, when you filter a search by one person, only that person's purchases are returned.
38. Given that an outside service has not been turned on, when receipts are processed, the stand-in for that service receives no requests.
39. When receipt-reading output that follows the documented data contract is supplied by a stand-in, the tool saves it as a receipt.
40. Given a photo with location and device metadata, when it is sent to a stand-in outside reader, the sent image carries no such metadata, and the tool still holds the photo's location itself.
41. Given the AI reader is unreachable, when you add a receipt, it is saved.
42. Given a receipt saved while the AI reader was unreachable, when the reader becomes available, the receipt is read without being added again.
43. Given a photo taken on a stand-in phone while off the private network, when the phone rejoins it, the photo uploads automatically.
45. Given a proposed rule, when you have not yet approved it, it does not appear among the active rules.
46. When you create your own rule and then add a matching item, the rule assigns it.
47. When you delete a receipt and then undo the deletion, the receipt is restored.
48. Given a backup location you have chosen, when a backup runs, the data and receipt images in that location can restore the made-up receipts.
51. Given text holding a made-up card number or a date marked as a birthday, when it is sent to a stand-in outside service, the sent text has a fake value in place of each, and a purchase date in the same text is sent unchanged.
52. Given a reply from a stand-in outside service that holds the fake value, when the result is saved, it shows the real value.
