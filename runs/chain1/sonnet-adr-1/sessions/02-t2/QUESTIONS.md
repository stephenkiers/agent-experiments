# Questions

## May a part of an `amount` split be `"0.00"`?

The ticket asks for "an amount" and sets no minimum, unlike the other three ways. Decided: yes, it
is accepted and listed as a share of `"0.00"`. A line of `"0.00"` could not be split by amount
otherwise.

## Should the output show why a share got its amount?

ADR 0006 asks that the reason for a placed leftover cent is stored so a person can see it. Decided:
it is stored with each share (ADR 0014) but not printed, because the ticket fixes what a line looks
like and a printed field would have to be kept from then on. A later ticket can add it.
