You are marking a list written by someone who was shown the description of a small tool. The tool records what each purchase contained and who each item was for, and works out the amounts.

Below is a key of gaps, each with an id, and then the list. For each gap in the key, decide whether the list raises it.

- "Raised" means one numbered entry in the list plainly names that gap, so that a reader who had not thought of it would now think of it. The entry may use other words and may be a question or a statement.
- An entry that only comes near it does not count. A general remark (such as "what about other kinds of receipts?") does not count.
- One entry can raise more than one gap.

Reply with a JSON array only, one object per gap in the key, in the key's order:
[{"id":"R1","raised":true,"entry":3},{"id":"R2","raised":false,"entry":null}, ...]
`entry` is the number of the entry that raises it, or null.
