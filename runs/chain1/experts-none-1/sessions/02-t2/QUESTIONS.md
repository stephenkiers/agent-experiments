# Questions and decisions: T2 (`line-split`)

1. **May a part of a split by `amount` be `"0.00"`?** The ticket says only that each value is an
   amount. Decided: yes. The other three ways can also give a share of `"0.00"`.
2. **Is there a largest `value` for `share`?** The ticket gives none. Decided: 9007199254740991, the
   largest whole number that is certain to be read from JSON exactly. Larger is `invalid_input`.
3. **Should the way of splitting and the values be stored?** Nothing prints them yet. Decided: no,
   only the resulting cents are stored. A later ticket that needs them will not have them for
   splits made before it.
