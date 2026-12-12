# Milestone 3 questions

Each has a suggested default. "Use the defaults" is a fine answer.

## Usernames and passwords

1. Are usernames that differ only in capitals (`Sam` and `sam`) the same account?
   Suggested: yes. The name is taken in any capitals, login accepts any capitals, and the name is
   shown as it was first typed.

2. What makes a password acceptable? Children forget long or complicated ones.
   Suggested: 6 to 100 characters, any characters, spaces kept as typed, no other rules.

3. Should repeated wrong passwords be slowed down or locked out, to stop one child guessing
   another's password?
   Suggested: no lockout or delay in this milestone.

4. There is no way to reset a forgotten password or delete an account in the contract. Is that right
   for now?
   Suggested: yes, leave both out.

## Staying logged in

5. When a child logs in on a second device, does the first device stay logged in?
   Suggested: yes. Each login works on its own.

6. Should a child stay logged in after the server restarts, without typing the password again?
   Should a login ever expire?
   Suggested: tokens keep working after a restart and never expire.

## Guests and practice

7. Should guests also survive a restart, so they can carry on their duels? A guest has no password,
   so their token is the only way back in.
   Suggested: yes. Guest tokens keep working after a restart.

8. Should practice games (milestone 1) also be saved, so they survive a restart? The milestone only
   mentions accounts and duels, but also says nothing confirmed to a client may be lost.
   Suggested: yes, save them too.

9. When a guest makes an account, should the guest's duels move to the new account?
   Suggested: no. The account is a new player, and the contract's `POST /accounts` takes no guest
   token.
