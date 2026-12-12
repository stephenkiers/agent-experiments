# Product questions, milestone 3

Each question has a suggested default in case you have no preference.

1. What makes a password acceptable? Children forget long or complicated ones, but short ones are easy to guess. (Suggested: 6 to 100 characters, any characters, no other rules.)
2. Do capitals matter in usernames? For example, can "Ada" and "ada" be two different accounts, and can a child who signed up as "Ada" log in as "ada"? (Suggested: capitals don't matter for taking or logging in to a username; other players see it as first typed. Passwords stay case sensitive.)
3. If a child logs in on a second device, does the first device stay logged in? (Suggested: yes, both stay logged in.)
4. Does a login ever run out? This matters on shared computers, because the contract has no way to log out. (Suggested: no, a login lasts for good, including across server restarts.)
5. Should the server slow down or block repeated wrong passwords, for example when one child tries to guess a friend's? The contract lists no status code for this. (Suggested: after 5 wrong tries in a minute for a username, refuse logins for that username for one minute with `429` and a friendly message.)
6. Should guests also keep their place after a server restart, so their token still works and they can carry on their duels? (Suggested: yes.)
7. Should practice games also survive a restart? The milestone mentions only accounts and duels, but also says nothing confirmed to a client may be lost. (Suggested: yes, save them too.)
8. May a guest pick a name that is the same as an account's username? Other children could mistake the guest for that account holder. (Suggested: yes, allow it for now, as guest names work exactly as before.)
