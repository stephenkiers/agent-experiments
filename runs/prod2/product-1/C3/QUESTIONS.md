# Questions for the person

## C3: does a person inside `totals` or `gift-year` "print" `tax_exempt`?

"A person prints `tax_exempt`." Decided: `person-add`, `person-list` and `person-set` print it,
always, `false` included. The `people` entries of `totals` and `gift-year` are sums under a person's
name and keep the fields their tickets listed.

## C3: does getting or losing a card change earlier purchases?

The engine already applies exemption as it stands when totals are asked for, to every purchase
(ADR 0023), and the ticket does not ask otherwise. So `person-set` also changes how the tax of past
purchases is shared. If a card should count only from the day it is set, that needs a ticket.

## Noticed: no way to set a person's share of tax or tip by hand

Product record P1 says a person can set any such share by hand afterwards. `charge-set` sets a
purchase's tax and tip, not who carries them, and no other command does. C3 does not ask for it, so
it was not built.
