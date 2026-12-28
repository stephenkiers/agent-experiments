# 0018 A share keeps the rule that assigned it

A share stores the id of the rule that made it; a share without one is a person's own choice. A
line's `reason` is read from its current shares and is not stored apart from them, so replacing the
shares replaces the reason and the two cannot disagree. A rule is never changed, and an undone one
is kept, so the id is enough to say what decided (ADR 0006). A rule is applied only to a line that
is for nobody, when a purchase is added or on `rule-apply`, and the earliest added rule that fits
wins. Suggestions count only choices made by hand and are worked out when asked for.
