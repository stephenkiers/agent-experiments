# Change 23: copy the rooms and the meals as well

The hut and the menu are often the same as last time.

- `POST /trips/{id}/copy` accepts `with`: a list holding `"rooms"`, `"meals"` or both. Any other
  value is refused with 400 and a plain `message`. Without `with`, a copy has no rooms and no
  meals, as before.
- With `"rooms"`: the new trip has the same rooms (name, beds, the accessible mark, price) with
  nobody in them, no organiser placements, nobody kept together, and not held.
- With `"meals"`: the new trip has the same meals (name, kind, ingredients, diet variants) with
  new ids, and no date, cook or shopper; nobody has said they skip one, and the shopping is not
  done.
- The trip copied is unchanged, whatever is copied.
