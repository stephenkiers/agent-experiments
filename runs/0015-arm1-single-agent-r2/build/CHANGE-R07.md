# Change 7: Log out

Shared family tablets: a child must be able to log out.

## Contract
`POST /logout` (needs a token, no body needed)

`200`: `{"ok": true}`. From then on the token used for this call is no longer valid: any endpoint
that needs a token answers `401` for it.

- Only that one token ends. Other tokens of the same account (other devices) keep working.
- The account can log in again and gets a new token.
- Guests can log out too; a guest's token ends the same way.
- `401` without a valid token.
