# Questions raised by T4 (search and filters)

Nobody answered these during the work. Each one says what was decided.

1. **Is a `text` of only spaces "empty"?** The ticket makes an empty `text` invalid_input. I read
   "empty" as the empty string only, so `"  "` is accepted and matches literal spaces in a merchant
   or description. Purchase merchants and descriptions must contain a non-space character, so this
   rarely matters. If the intent was "blank", change `parseText` in `src/core/search.ts` to reject
   `value.trim() === ""`.

2. **What about `null` for an optional filter?** I treat only a missing field as "not given". A
   `null` value (for example `{"text": null}`) is invalid_input, the same as any other wrong type.

3. **`offset` and `limit` on `purchase-count`.** The ticket says the count takes the same filters
   "not offset or limit". I ignore those two fields there rather than refuse them, since unknown
   fields are ignored by contract.

4. **Matching on non-ASCII text.** Case is folded with JavaScript's `toLowerCase`, which is not
   locale-aware (for example, Turkish dotted and dotless i). Accented letters are not folded
   together. Nothing in the ticket asks for more than "capital and small letters count as the same".

5. **Performance.** Filters run in memory over every purchase in the currency given. That is fine
   at this size. If the purchase count grows, the filters should move into the Postgres query
   (`PURCHASE_QUERY` in `src/storage/postgres/postgres-store.ts`).
