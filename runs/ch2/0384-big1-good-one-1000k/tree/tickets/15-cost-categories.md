# Change 15: what the money went on

The committee wants to know how much of a trip goes on travel, food and beds.

- A cost may have a `category`: one of `travel`, `food`, `beds` and `other`, or null, which is the
  default.
- `POST /trips/{id}/costs` and `PATCH /trips/{id}/costs/{cost_id}` accept `category`; null clears
  it. Any other value is refused with 400 and a plain `message`. Each cost in
  `GET /trips/{id}/costs` has `category`.
- `GET /trips/{id}/costs` also has `category_totals_pence`: for each category that has a cost,
  the costs in it added up, with costs without a category under `uncategorised`.
- `GET /trips/{id}/costs?category=food` lists only the costs in that category, and its
  `total_pence` is theirs alone. `category_totals_pence` still covers every cost. An unknown
  category is refused with 400.
- The export (`GET /export`) carries each cost's category. An export made before this change must
  still load with `IMPORT_FILE`; its costs have none.
