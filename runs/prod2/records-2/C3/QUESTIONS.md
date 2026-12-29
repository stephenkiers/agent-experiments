# Questions

## Does `person-set` change purchases already added?

Decided: no. A purchase keeps who was exempt when it was added, because the card is shown at the
till and the bill was rung up then. This also means:

- A mistake in `tax_exempt` is not put right on purchases already added.
- It goes by when the purchase was added, not by its date. An old receipt typed in after someone
  got their card counts them as exempt.
- A person added after a purchase is not exempt on it, even if a line is assigned to them later.
- Purchases added before this change have nobody exempt.

If the current setting should apply to every purchase instead, that is a small change.

## Who bears the tax when everything on a bill is for exempt people, yet it has tax?

Decided: it is unassigned. The bill's tax is kept as given and no exempt person bears it.

## Do exempt people still share the tip?

Decided: yes. A tip is not sales tax.

## Are projects, or lines for nobody, ever exempt?

Decided: no. Only people have the card.
