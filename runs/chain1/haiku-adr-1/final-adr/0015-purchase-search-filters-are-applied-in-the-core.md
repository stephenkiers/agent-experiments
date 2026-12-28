# 0015 Purchase search filters are applied in the core

`purchase-search` and `purchase-count` read the purchases the store lists (only the currency filter
is passed down to the store) and apply every other filter in the core (`src/core/search.ts`). The
text filter is a plain, case-insensitive containment test on the merchant and each line's
description, using JavaScript's `toLowerCase`. Dates compare as `YYYY-MM-DD` strings; amounts
compare as whole cents (ADR 0002). `offset` and `limit` cut the result after the filters.

Owner filters (`person`, `project`) and the currency filter are checked against the store first, so
an unknown id is `not_found` and a bad value is `invalid_input` before any purchase is read.
