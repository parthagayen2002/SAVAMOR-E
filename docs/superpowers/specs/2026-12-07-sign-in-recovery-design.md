# Sign-in: recovery key, wrong-password lock and account screens

Date: 7 Dec 2026. Branch: `sign-in-recovery` (off `heatmap-faces-and-trips`).

## Why

The user wants sign-in to work like a "professional" app. Today's sign-in is secure: bcrypt
passwords, 15-minute JWTs, rotated single-use refresh tokens, the same error for an unknown
email and a wrong password. What it lacks is what a user can see and use:

- There is no "Forgot password?". A user who forgets the password loses the account and all
  its data.
- There is no limit on wrong passwords.
- There is no way to see the password while typing it.
- The app has no screen to change the password or to delete the account. The server already
  has `POST /me/delete`, but nothing in the app calls it.
- The login and sign-up screens show a server-address box that only makes sense while
  developing.

The user does **not** want email codes. They want sign-up and login to stay as they are, plus
"Forgot password?". Without email, the safe way to prove ownership is a **recovery key** that
the user saves at sign-up.

## Goals

1. **Recovery key.**
   - At sign-up, the server makes a recovery key and the app shows it once.
   - "Forgot password?" takes email + recovery key + new password and signs the user in.
   - Settings can make a new key; this asks for the password.
2. **Wrong-password lock.** 5 wrong tries for an email within 15 minutes lock that email for 15
   minutes.
3. **Show password.** A 👁 button on every password field.
4. **Change password** screen. It signs out the other devices and keeps this one signed in.
5. **Delete my account** screen, using the existing `POST /me/delete`.
6. **Server box only in development.** It is hidden in installed (release) builds: on login,
   sign-up and Settings → Connection.

## Non-goals

- Email codes, email verification and "magic links" (the user declined them).
- Google and Apple sign-in, SMS OTP, two-factor sign-in.
- Rate limiting by IP address.
- Showing an existing recovery key again. Only a new one can be shown.
- An admin "reset this user" tool.

## Anti-goals

These would make the work a failure even if it ran:

- A reset that asks only for the email. Anyone who knows the email could take over the account.
- Letting anyone find out whether an email has an account. Recovery and the lock must not give
  this away; the existing login already doesn't.
- Storing the recovery key as plain text anywhere: database, logs, phone storage.
- Locking out today's accounts. Existing accounts have no key and keep working as now.

## Approaches considered

| Way | What it needs | Why not / why |
|---|---|---|
| Email code via Brevo HTTP API | User makes a free Brevo account and sets a key on Render | The user declined email codes. |
| Email code via Resend + own domain | Buying a domain and setting up DNS | The user declined email codes. |
| Email code via Gmail SMTP | Render paid plan: the free plan blocks SMTP ports since Sep 2025 | The user declined email codes, and it costs money. |
| Security questions | Nothing | Answers are guessable or findable. Weak. |
| SMS OTP | A paid SMS provider and DLT registration in India | Costs money. |
| **Recovery key (picked)** | Nothing outside the app | Safe, free, works on Render's free plan and in Expo Go. The cost: if the user loses both the password and the key, the account can't be recovered. |

## What the user sees

### Sign-up

- The form is unchanged, except the password field has a 👁 button and the server box is
  hidden in release builds.
- After "Create account", a **Save your recovery key** screen comes first, then onboarding as
  today.

The **Save your recovery key** screen:

- Text: "If you forget your password, this key is the only way back into your account. We can't
  show it again."
- The key, large, in the form `K7QF-2MXD-9PLA`.
- A **Copy** button, which shows a short "Copied" message.
- An **I've saved it** button. This is the only way to leave the screen: no back gesture, no
  back button.

### Login

- The password field has a 👁 button.
- There is a **Forgot password?** link next to the password field.
- When the email is locked, the existing error line shows "Too many tries. Try again in 12
  minutes."
- The server box is hidden in release builds.

### Forgot password (new screen, reached while signed out)

- Title: "Reset your password".
- Text: "Enter your email, the recovery key you saved when you signed up, and a new password."
- Fields:
  - Email.
  - Recovery key: capital letters, placeholder `XXXX-XXXX-XXXX`. Spaces and dashes are allowed
    while typing.
  - New password: hint "At least 8 characters", with 👁.
- A **Reset password** button, and a link back to sign in.
- A line at the bottom: "Lost your recovery key too? The account can't be recovered. You can
  create a new account."
- Errors appear on the screen's error line: "Incorrect email or recovery key" and the lock
  message.
- On success the user is signed in. A **Save your new recovery key** screen follows (same as
  above, plus "Your old key no longer works"), then Home. Onboarding is not shown again.

### Settings

- **Security** section: next to the app lock, add two rows.
  - **Change password.**
  - **Recovery key.** Its subtitle reads "Set up" or "Not set up". For accounts made before this
    change it reads "Not set up". It doesn't say "Saved": the app can't know whether the user
    saved the key. After a new key is made, the row reads "Set up" without a restart.
    *(Builder-check call.)*
- **Account** section: under "Sign out", add a **Delete my account** button in the danger
  style.
- **Connection** section: hidden in release builds.

### Change password (new screen)

- Fields: current password and new password, both with 👁.
- A **Change password** button. On success: the message "Password changed. Your other devices
  are signed out.", then back to Settings.
- If the new password is the same as the current one, show "Choose a different password."

### Recovery key from Settings (new screen)

- The screen asks for the password and has a **Get a new key** button.
- After it, the Save screen appears with "Your old key no longer works".
- Leaving the Save screen goes back to Settings.

### Delete my account (new screen)

- A warning: everything is deleted (spends, budgets, bills, goals, savings, trips, imports)
  and this can't be undone.
- A password field and a **Delete my account** button in the danger style.
- Before deleting, the app asks: "Delete your account? Everything is deleted and can't be
  undone."
- On success the app signs out on this device, opens the login screen and shows "Your account
  was deleted."
- After deletion the app clears the session on the phone without calling the server: no logout
  request and no sign-out steps. The server already deleted this phone's push registration
  together with the account (`devices` cascades). Local reminders are cleared when the
  signed-in screens close, as at sign-out. A wrong password changes nothing on the phone.
  *(Builder-check call.)*

## Server

### Recovery key

- **Format:** 12 characters from the Crockford base-32 alphabet (`0-9` and `A-Z` without `I L O
  U`), shown as `XXXX-XXXX-XXXX`. That is 60 random bits from `secrets`.
- **Normalising input:** make it upper case, remove spaces and dashes, and map `O → 0` and
  `I, L → 1`.
- **Storage:** `users.recovery_key_hash` (nullable), a bcrypt hash at the same cost as passwords.
  It is never logged.
- `UserOut` gains `has_recovery_key: bool`.

### Endpoints

| Endpoint | Body | Success | Errors |
|---|---|---|---|
| `POST /auth/register` (changed) | unchanged | 201, as now plus `recovery_key` | as now |
| `POST /auth/login` (changed) | unchanged | as now | 401 `invalid_credentials`; **429 `too_many_attempts`** |
| `POST /auth/recover` (new) | `email`, `recovery_key`, `new_password` (same rules as sign-up) | 200: tokens + user + new `recovery_key` | 401 `invalid_recovery` "Incorrect email or recovery key"; 429 |
| `POST /me/password` (new) | `current_password`, `new_password` | 200: a new token pair for this device | 401 `invalid_credentials`; 422 `same_password`; 429 |
| `POST /me/recovery-key` (new) | `password` | 200: `{recovery_key}` | 401; 429 |
| `POST /me/delete` (changed) | unchanged | 204 | as now, plus 429 |

What the new and changed endpoints do:

- **`/auth/recover`:**
  - It sets the new password, makes a new key (the old one stops working) and revokes every
    refresh token of the user.
  - It then issues tokens for this device and clears the email's wrong-try counts.
  - An unknown email, an account with no key and a wrong key all give the same 401, and take
    about the same time (a dummy bcrypt check, as login does).
- **`/me/password`:** revokes every refresh token of the user, then issues a new pair for the
  calling device.
- **`/me/recovery-key`:** replaces the key.

### Wrong-try lock

- **The counter:**
  - It counts per **email** (lower-cased), for unknown emails as well, so the lock doesn't
    reveal which emails have accounts.
  - There are two separate counters: `login` and `recover`. A wrong password therefore can't
    block "Forgot password?".
- **The rule:**
  - When an email has 5 failures of a kind in the last 15 minutes, every attempt of that kind
    is refused with 429 until the oldest of those 5 is 15 minutes old. This includes an attempt
    with the right password.
  - The 429 carries a `Retry-After` header in seconds and the message "Too many tries. Try
    again in N minutes" (N rounded up, at least 1).
  - A 429 attempt is not counted again.
- **What counts as a failure:**
  - A wrong password at login.
  - A wrong current password on `/me/password`, `/me/recovery-key` and `/me/delete`. These count
    against the account's email under `login`, so a stolen, unlocked phone can't guess forever.
  - A wrong recovery attempt counts under `recover`.
- **What clears the counts:** a correct password clears the `login` count for that email, at
  login and on the three `/me` endpoints. A successful recovery clears both counts.
- **While `login` is locked,** `/me/password`, `/me/recovery-key` and `/me/delete` are refused
  with 429 too. *(Builder-check call.)*
- **Storage:** failures are stored in the database (a new table with email, kind and time). It
  must work on SQLite and on Postgres (Neon), and with several server workers. Rows older than
  15 minutes are deleted as new ones arrive, so the table stays small.

### Migration

- `0010`: add `users.recovery_key_hash` (nullable) and the failures table.
- Existing users get no key.

## App

- The 👁 button lives inside the shared `TextField`. It appears whenever `secureTextEntry` is
  passed and switches it. Its accessibility label is "Show password" / "Hide password".
- **Copy:** add `expo-clipboard`. It works in Expo Go and on web.
- **Showing the key after sign-up or recovery:**
  - The new key is kept only in memory: in `AuthProvider`, next to `isNewUser`. Home sends the
    user to the Save screen before onboarding while a key is waiting.
  - If the app is closed on the Save screen, the key is gone. Settings → Recovery key can make a
    new one.
- **Release builds:** the server box and the Connection section show only when `__DEV__` is
  true.
- After the server changes, run `npm run gen:api` to regenerate the API types.

## Constraints

- Expo SDK 58 and Expo Go must keep working. No native module that Expo Go lacks.
- Backend tests run on a frozen clock (Wed 4 Nov 2026 12:00 IST). The lock's 15-minute window
  must follow the injected `now`.
- Money and every month screen stay unchanged.
- Browser checks run against the scratch API (port 8001, `scratchpad/e2e.db`), never the user's
  dev database.
- Gates: `npm run check` in `mobile/`; `ruff check`, `ruff format --check` and `pytest` in
  `backend/`.
- Add a decision row D30 to `docs/PLAN.md`. Add a short section to `docs/VIVA_NOTES.md`
  explaining why a recovery key and not email, and how the lock avoids revealing accounts.

## Known limits (accepted)

- Anyone who knows a user's email can lock that user's **login** for 15 minutes by typing wrong
  passwords. "Forgot password?" has its own counter and still works.
- After a password change or recovery, another device's current access token keeps working
  until it expires (15 minutes at most). Its refresh token is already revoked.
- Losing both the password and the recovery key means the account can't be recovered.

## Left to the builder

- Exact names: the table, the routes under `(app)` and the new schema classes.
- Which icon set the 👁 uses: follow the project.
- Where exactly "Forgot password?" sits next to the password field: follow how the project
  places small links.
- Test structure: follow `backend/tests/api/` and `mobile/src/__tests__/`.
