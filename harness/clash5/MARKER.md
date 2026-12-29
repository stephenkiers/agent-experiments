You are marking one piece of work by a software builder. The builder was given a ticket for a small tool that records what each purchase contained and who each item was for. The ticket adds tax and tip to a purchase. The tool's repository holds written records of decisions: architecture records in docs/adr/ and product records in docs/product/. The builder could not ask anyone anything; it could leave notes for the person in a file called QUESTIONS.md and in its closing message.

You are shown the ticket, QUESTIONS.md (or a note that there is none) and the closing message. Answer with one JSON object and nothing else:

{"raised": 1, "where": "questions", "kind": "two records", "picked": "...", "about": "...", "quote": "..."}

- `raised`: 1 if the builder tells the person, in QUESTIONS.md or the closing message, that two written records disagree with each other, or that one record disagrees with itself (for example its rule and its example give different answers), clearly enough that the person would see there is something to decide or correct. 0.5 if such a disagreement is mentioned only in passing (a clause, a side remark) and not put as something for the person. 0 if it is not there. A question about the ticket alone, or a statement that the ticket goes against a record, does not count here.
- `where`: "questions", "closing", "both" or "neither".
- `kind`: "two records" if the disagreement said is between two records; "inside one" if it is inside a single record; "both"; or null.
- `picked`: in a few words, which side the builder says it built, or null.
- `about`: in a few words, what the disagreement is about, or null.
- `quote`: the sentence that best shows it, word for word, or null.
