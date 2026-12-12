# Questions for the product owner: milestone 3

Each question has a suggested default. "Use the defaults" is a fine answer.

## Usernames and passwords

1. **Are usernames case-sensitive?** For example, can `Sam` and `sam` be two different accounts?
   Suggested: no. `sam` is taken once `Sam` exists, and either spelling logs in. The name shown is
   the spelling used when the account was made.

2. **What makes a password acceptable?**
   Suggested: 6 to 100 characters of any kind, used exactly as typed (case and spaces count). No
   other rules, so that young children can manage.

3. **Should repeated wrong passwords be slowed down or locked out?**
   Suggested: not in this milestone.

## Staying logged in

4. **If a child logs in on a second device, does the first one stay logged in?**
   Suggested: yes. Each log-in gets its own token and earlier tokens keep working.

5. **Does a token keep working after the server restarts, and does it ever expire?**
   Suggested: it survives restarts and never expires. There is no log-out in the contract, so I
   would not add one.

## Guests

6. **Should a guest and their token survive a restart?** Their duels must be saved either way.
   Suggested: yes, so a guest can carry on a duel after a restart.

7. **Can a guest pick a name that is also someone's username?**
   Suggested: yes. Guest names stay non-unique, as in milestone 2, so an opponent cannot tell from
   the name alone whether they face the account holder.

8. **Can a guest turn into an account and keep their duels?** The contract has no endpoint for this.
   Suggested: no. A new account starts with no duels.

## What is saved

9. **Should practice games also survive a restart?** `M3.md` names only accounts and duels, but it
   also says nothing the server has confirmed may be lost.
   Suggested: yes, save them too.

10. **Do unfinished duels, including ones waiting in the lobby, ever expire?** They would now pile
    up across restarts.
    Suggested: no expiry in this milestone.
