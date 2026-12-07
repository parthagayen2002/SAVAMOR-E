# Sign-in recovery key, wrong-try lock and account screens Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add "Forgot password?" through a recovery key shown once at sign-up, a 15-minute lock after 5
wrong tries, a 👁 on password fields, and Change password, New recovery key and Delete account
screens. Also hide the server box in release builds.

**Architecture:**
- **Server:** a new `throttle` service keeps failures per lower-cased email and kind in the
  `auth_failures` table and raises a 429 `TooManyRequests`. Recovery keys are 12 Crockford
  base-32 characters, stored as bcrypt hashes in `users.recovery_key_hash`. The auth service gains
  `recover`, `change_password` and `new_recovery_key`.
- **App:** a newly issued key lives only in `AuthProvider` memory. A focus effect on Home sends the
  user to a full-screen `/recovery-key` page. The new screens follow the existing signed-out and
  header form screens.

**Tech Stack:** FastAPI, SQLAlchemy 2, Alembic, bcrypt, pytest; Expo SDK 58, Expo Router,
NativeWind, TanStack Query, jest, `expo-clipboard` ~58.0.4.

**Spec:** `docs/superpowers/specs/2026-12-07-sign-in-recovery-design.md`

## Global Constraints

- Lock: 5 failures of one kind (`login` or `recover`) for one lower-cased, trimmed email within
  15 minutes. Then every attempt of that kind gets 429 until the oldest of the latest 5 failures
  is 15 minutes old.
  - Header: `Retry-After: <seconds>`.
  - Error code: `too_many_attempts`.
  - Message: `Too many tries. Try again in N minutes`, with N = ceil(seconds/60) and at least 1.
    Use "1 minute" for N = 1.
  - A refused (429) attempt is not counted.
- Unknown emails are counted and locked exactly like real ones.
- Recovery key: 12 characters from `0123456789ABCDEFGHJKMNPQRSTVWXYZ`, shown as `XXXX-XXXX-XXXX`,
  made with `secrets`.
  - Input is normalised: upper case, spaces and `-` removed, `O→0`, `I→1`, `L→1`.
  - It is stored only as a bcrypt hash (`settings.bcrypt_rounds`). It is never logged and never
    stored as plain text on the phone.
- Wrong recovery: 401 `invalid_recovery`, "Incorrect email or recovery key". The response is the
  same for an unknown email, an account without a key and a wrong key, with a dummy bcrypt check
  for timing.
- New passwords follow the existing sign-up rules: 8–128 characters and ≤ 72 bytes.
- Existing accounts keep working. They have no key until they make one.
- Expo Go must keep working.
- Backend tests use the frozen clock (Wed 4 Nov 2026 12:00 IST). Every time comes from the
  injected `now`.
- Browser checks run only against the scratch API: `http://localhost:8001`, `scratchpad/e2e.db`.
- Gates:
  - `cd mobile && npm run check`
  - `cd backend && uv run ruff check . && uv run ruff format --check . && uv run pytest`
- App copy, exact:
  - "Save your recovery key"
  - "If you forget your password, this key is the only way back into your account. We can't show it again."
  - "Your old key no longer works"
  - "I've saved it"
  - "Copy" / "Copied"
  - "Forgot password?"
  - "Reset your password"
  - "Enter your email, the recovery key you saved when you signed up, and a new password."
  - "Lost your recovery key too? The account can't be recovered. You can create a new account."
  - "Reset password"
  - "Change password"
  - "Password changed. Your other devices are signed out."
  - "Choose a different password."
  - "Get a new key"
  - "Recovery key"
  - "Set up" / "Not set up"
  - "Delete my account"
  - "Delete your account?"
  - "Everything is deleted and can't be undone."
  - "Your account was deleted."
  - "Show password" / "Hide password"

## Review Focus

1. **Email typed in another case or with spaces** (`" Alice@Example.COM "`) in login and recovery
   must hit the same counter and the same account. Pinned in Task 1 and Task 2.
2. **A key typed as the user would type it:** lower case, spaces, no dashes, `O` for `0`, `l` for
   `1`. It must work. Pinned in Task 2.
3. **A second device after recovery or a password change:** its refresh token must fail with 401,
   which the app already turns into a sign-out, never a crash. Pinned in Task 2 and Task 3.
4. **Back on the key screen** (Android back, browser back) before "I've saved it": the key screen
   must come back while the key is still waiting. Pinned in Task 4 (`homeRedirect`) and Task 12
   (browser).
5. **Delete account:**
   - With a wrong password, nothing on the phone changes.
   - With the right one, the app makes no further server calls (no `/auth/logout`, no
     `/devices/...`).
   - Pinned in Task 12 (browser, by watching requests).

---

## Server

### Task 1: Wrong-try lock on login

**Files:**
- Create: `backend/app/services/throttle.py`
- Create: `backend/alembic/versions/0010_sign_in_recovery.py`. It covers both this task's table
  and Task 2's column, so write it once here.
- Modify: `backend/app/models/user.py` (add `AuthFailure`; add `User.recovery_key_hash` now, used
  in Task 2)
- Modify: `backend/app/models/__init__.py` (export `AuthFailure`)
- Modify: `backend/app/errors.py` (add `TooManyRequests`; the handler adds its `Retry-After`)
- Modify: `backend/app/services/auth.py` (`login`)
- Test: `backend/tests/api/test_auth_lock.py`

**Interfaces:**
- Produces:
  - `throttle.check(db: Session, email: str, kind: Literal["login","recover"], now: datetime) -> None`
    raises `TooManyRequests`.
  - `throttle.record_failure(db, email, kind, now) -> None` adds a row and deletes every row with
    `at <= now - 15 min`. It does not commit.
  - `throttle.clear(db, email, kind) -> None`. It does not commit.
  - `throttle.normal_email(email: str) -> str` returns `email.strip().lower()`.
- Produces: `TooManyRequests(retry_after: int)`: `status_code = 429`,
  `code = "too_many_attempts"`, a `retry_after` attribute, and the message from Global
  Constraints.
- Produces: model `AuthFailure`, table `auth_failures`:
  - `id` (Uuid primary key)
  - `email` (String 320, indexed)
  - `kind` (String 16)
  - `at` (`UTCDateTime`, indexed)
- Produces: `User.recovery_key_hash: Mapped[str | None]` (String 100), and a `User.has_recovery_key`
  property returning `recovery_key_hash is not None`.

- [ ] **Step 1: Write the failing tests** in `test_auth_lock.py`, using `client`, `clock`,
  `alice`, `Api` and `error_code` from `tests.conftest`. Helper:
  `def login(client, email, pw): return Api(client).post("/auth/login", json={"email": email, "password": pw})`.
  - `test_five_wrong_passwords_lock_the_email_even_for_the_right_one`:
    - 5 × wrong → each 401.
    - The 6th try, with the right password → 429, `error_code == "too_many_attempts"`,
      `headers["Retry-After"] == "900"`, message `"Too many tries. Try again in 15 minutes"`.
  - `test_lock_ends_fifteen_minutes_after_the_oldest_of_the_five`:
    - 5 wrong, then `clock.advance(minutes=14)` → 429, `Retry-After == "60"`, message ends
      `"in 1 minute"`.
    - `clock.advance(minutes=1)` → right password → 200.
  - `test_refused_attempts_are_not_counted`:
    - 5 wrong, then 3 more → all 429.
    - Advance 15 minutes → right password → 200.
  - `test_failures_older_than_fifteen_minutes_do_not_count`:
    - 4 wrong, advance 15 minutes, 4 wrong → all 401.
    - Then the right password → 200.
  - `test_right_password_clears_the_count`:
    - 4 wrong, right (200), then 4 wrong → all 401 (not 429).
  - `test_email_case_and_spaces_share_one_counter`:
    - 5 wrong spread over `"alice@example.com"`, `" ALICE@example.com "` and `"Alice@Example.COM"`.
    - Then the right password as `"alice@example.com"` → 429.
  - `test_unknown_email_locks_like_a_real_one`:
    - 5 × wrong for `"nobody@example.com"` → 401 each.
    - The 6th → 429 with the same body shape as for a real account.
  - `test_old_failures_are_deleted_as_new_ones_arrive`:
    - 3 wrong for a.com, advance 16 min, 1 wrong for b.com.
    - The `auth_failures` row count through `app.state.session_factory()` is 1.

- [ ] **Step 2: Run them to see them fail**

  Run: `cd backend && uv run pytest tests/api/test_auth_lock.py -q`

  Expected: FAIL. The 6th login returns 200, or `auth_failures` doesn't exist.

- [ ] **Step 3: Build it**
  - **Migration 0010.** Write it by hand in the style of `0009_trips.py`, with
    `down_revision = "0009"`:
    - It creates `auth_failures` with `ix_auth_failures_email` and `ix_auth_failures_at`.
    - It adds nullable `users.recovery_key_hash`, using `batch_alter_table` so it works on SQLite.
    - `downgrade` reverses both.
  - **`throttle.check`.** Load the `at` values of `kind` failures for the email with
    `at > now - 15min`, newest first. If there are 5 or more, `unlock = ats[4] + 15min`; raise
    `TooManyRequests(ceil((unlock - now).total_seconds()))`.
  - **`errors.py` handler.** Send `{"Retry-After": str(exc.retry_after)}` for `TooManyRequests`.
  - **`auth.login`:**
    1. `email = normal_email(...)`, then `throttle.check(db, email, "login", now)` before the
       user lookup.
    2. On either failure branch: `record_failure`, then `db.commit()`, then raise the existing 401.
    3. On success: `throttle.clear(db, email, "login")` before `issue_tokens`.

- [ ] **Step 4: Run the new tests and the whole suite**

  Run: `cd backend && uv run pytest -q -o addopts=""`

  Expected: all pass. `test_migration_matches_models` and `test_downgrade_and_upgrade_again`
  included.

- [ ] **Step 5: Gates and commit**

  ```bash
  cd backend && uv run ruff check . && uv run ruff format --check .
  git add backend && git commit -m "Sign-in 1/12: lock an email for 15 minutes after 5 wrong passwords

  Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
  ```

### Task 2: Recovery key at sign-up and `POST /auth/recover`

**Files:**
- Modify: `backend/app/security.py`, `backend/app/schemas/auth.py`,
  `backend/app/services/auth.py`, `backend/app/api/routers/auth.py`
- Test: `backend/tests/api/test_recovery.py`, plus one assertion added to
  `test_register_returns_tokens_and_normalised_user` in `backend/tests/api/test_auth.py`

**Interfaces:**
- Consumes: `throttle.*`, `TooManyRequests`, `User.recovery_key_hash`, `User.has_recovery_key`
  (Task 1).
- Produces in `security.py`:
  - `RECOVERY_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"`
  - `new_recovery_key() -> str`, returning `"XXXX-XXXX-XXXX"`.
  - `normalize_recovery_key(raw: str) -> str`.
- Produces in `schemas/auth.py`:
  - `UserOut.has_recovery_key: bool`
  - `AuthWithKeyOut(AuthOut)` with `recovery_key: str`
  - `RecoverIn` with `email: EmailStr`, `recovery_key: str` (1–64), and `new_password` (the
    sign-up rules, reusing `_check_password`).
- Produces in `services/auth.py`:
  - `register(...)` now returns `(user, tokens, key)`.
  - `recover(db, data: RecoverIn, settings, now) -> tuple[User, TokenPair, str]`.
  - `_set_new_key(user, settings) -> str`, which hashes `normalize_recovery_key(key)` into
    `user.recovery_key_hash` and returns the shown key.
- Produces routes:
  - `POST /auth/register` returns `AuthWithKeyOut` (201).
  - `POST /auth/recover` returns `AuthWithKeyOut` (200).

- [ ] **Step 1: Write the failing tests** (`test_recovery.py`, helper `KEY = re.compile(r"^[0-9A-HJKMNP-TV-Z]{4}(-[0-9A-HJKMNP-TV-Z]{4}){2}$")`):
  - **Add to the existing register test:**
    - `KEY.match(body["recovery_key"])`
    - `body["user"]["has_recovery_key"] is True`
  - `test_key_is_stored_hashed`: the user row's `recovery_key_hash` doesn't contain the key with
    the dashes removed, and starts with `"$2"`.
  - `test_recover_signs_in_with_a_new_password_and_a_new_key`:
    1. Register and keep `key`.
    2. POST `/auth/recover` with `{email, recovery_key: key, new_password: "brand new pass"}` →
       200. The response has `access_token`, and `recovery_key` is a different key.
    3. Login with the old password → 401. Login with `"brand new pass"` → 200.
    4. Recover again with the old key → 401 `invalid_recovery`.
  - `test_recover_signs_out_other_devices`: the refresh token from registration → POST
    `/auth/refresh` → 401.
  - `test_key_is_accepted_as_people_type_it`: lower case, spaces instead of dashes, every `0`
    written `o` and every `1` written `l` → 200.
  - `test_wrong_key_unknown_email_and_no_key_look_the_same`:
    - The three cases: alice with a wrong key; `nobody@example.com`; alice after setting
      `recovery_key_hash = None` in the DB.
    - Each → 401 with a body equal to
      `{"error": {"code": "invalid_recovery", "message": "Incorrect email or recovery key"}}`.
  - `test_recover_has_its_own_lock`:
    - 5 wrong keys → the 6th, with the right key → 429.
    - Login with the right password still → 200.
  - `test_login_lock_does_not_block_recovery_and_recovery_clears_it`:
    - 5 wrong passwords (login locked) → recover with the right key → 200.
    - Then login with the new password → 200.
  - `test_recover_validates_the_new_password`: `new_password: "short"` → 422.

- [ ] **Step 2: Run them to see them fail.** Run
  `cd backend && uv run pytest tests/api/test_recovery.py tests/api/test_auth.py -q`.
  Expected: FAIL with `KeyError: 'recovery_key'` / 404 on `/auth/recover`.

- [ ] **Step 3: Build it**
  - **`recover`:**
    1. `email = normal_email`, then `throttle.check(email, "recover")`.
    2. Find the user. If there is no user, or no `recovery_key_hash`, run
       `verify_password(..., _dummy_hash(rounds))`.
    3. On any failure: `record_failure("recover")`, then `commit`, then raise
       `Unauthorized("Incorrect email or recovery key", code="invalid_recovery")`.
    4. On success:
       - set `password_hash` and call `_set_new_key`;
       - `revoke_all(db, user.id, now)`;
       - `throttle.clear` both kinds;
       - `issue_tokens`, then `commit`.
  - **The router** passes the key through: `AuthWithKeyOut(**tokens.model_dump(), user=..., recovery_key=key)`.
  - **Expected effect elsewhere:** `conftest.register` still works, because it ignores the extra
    field.

- [ ] **Step 4: Run the whole suite.** Run `cd backend && uv run pytest -q -o addopts=""`.
  Expected: all pass.

- [ ] **Step 5: Gates and commit** as in Task 1, with the message "Sign-in 2/12: recovery key at
  sign-up and POST /auth/recover".

### Task 3: Change password, new recovery key, and the lock on `/me` password checks

**Files:**
- Modify: `backend/app/schemas/auth.py`, `backend/app/services/auth.py`,
  `backend/app/api/routers/auth.py`
- Test: `backend/tests/api/test_account.py`

**Interfaces:**
- Consumes: `throttle.*`, `_set_new_key`, `revoke_all`, `issue_tokens` (Tasks 1–2).
- Produces schemas:
  - `ChangePasswordIn` with `current_password` (1–128) and `new_password` (sign-up rules).
  - `PasswordConfirmIn` with `password` (1–128).
  - `RecoveryKeyOut` with `recovery_key: str`.
- Produces services:
  - `check_password(db, user, password, now) -> None`. It does `throttle.check(user.email,
    "login")`; on a wrong password it calls `record_failure` and `commit`, then raises
    `Unauthorized("Incorrect password", code="invalid_credentials")`; on a right password it calls
    `clear`.
  - `change_password(db, user, data, settings, now) -> TokenPair`.
  - `new_recovery_key(db, user, password, settings, now) -> str`.
  - `delete_account(db, user, password, now)`. It now goes through `check_password`.
- Produces routes:
  - `POST /me/password` returns `TokenPair`.
  - `POST /me/recovery-key` returns `RecoveryKeyOut`.
  - `POST /me/delete` passes `now`.

- [ ] **Step 1: Write the failing tests** (`test_account.py`):
  - `test_change_password_keeps_this_device_and_signs_out_the_others`:
    1. `other = Api(client)`, logged in as alice.
    2. alice POSTs `/me/password` with `{current_password: "correct horse 1", new_password: "new pass 123"}`
       → 200 with an `access_token` that works on GET `/me`.
    3. The refresh tokens of both alice and `other` → `/auth/refresh` → 401.
    4. Login with `"new pass 123"` → 200. Login with the old password → 401.
  - `test_change_password_wrong_current`: → 401 `invalid_credentials`. After 5 wrong tries,
    `/auth/login` with the right password → 429.
  - `test_change_password_same_password`: `new_password == current` → 422, code
    `same_password`, message `"Choose a different password."`.
  - `test_new_recovery_key`:
    - Wrong password → 401.
    - Right password → 200 with a key matching `KEY`, different from the sign-up key.
    - `/auth/recover` with the old key → 401; with the new key → 200.
  - `test_new_key_for_an_account_that_had_none`:
    1. Set the hash to `None` in the DB; GET `/me` shows `has_recovery_key is False`.
    2. POST `/me/recovery-key` → 200.
    3. GET `/me` shows `has_recovery_key is True`.
  - `test_delete_is_refused_while_login_is_locked`: 5 wrong passwords on `/me/delete` (401 each)
    → the right password → 429. The account still exists (`/me` 200).

- [ ] **Step 2: Run them to see them fail.** Run `cd backend && uv run pytest tests/api/test_account.py -q`.
  Expected: FAIL with 404 / 405 on the new routes.

- [ ] **Step 3: Build it**
  - **`change_password`:**
    1. `check_password`.
    2. If `verify_password(new, user.password_hash)`, raise
       `Invalid("Choose a different password.", code="same_password")`.
    3. Set the new hash, then `revoke_all`, then `issue_tokens`, then `commit`.
  - **`new_recovery_key`:** `check_password`, then `_set_new_key`, then `commit`.

- [ ] **Step 4: Run the whole suite.** Run `cd backend && uv run pytest -q -o addopts=""`.
  Expected: all pass. That includes the existing
  `test_delete_account_requires_password_and_removes_all_data`.

- [ ] **Step 5: Gates and commit** with the message "Sign-in 3/12: change password, new recovery
  key, lock on /me password checks".

## App: logic

### Task 4: API calls, `AuthProvider` and the account rules

**Files:**
- Modify: `mobile/package.json` (`npx expo install expo-clipboard`), `mobile/src/api/openapi.json`
  and `mobile/src/api/schema.d.ts` (`npm run gen:api`), `mobile/src/api/types.ts`,
  `mobile/src/api/endpoints.ts`, `mobile/src/auth/AuthProvider.tsx`,
  `mobile/src/app/register.tsx` (use `newPasswordError`)
- Create: `mobile/src/features/account/rules.ts`
- Test: `mobile/src/__tests__/account.test.ts`

**Interfaces:**
- Consumes: the routes from Tasks 2–3.
- Produces in `types.ts`:
  - `AuthWithKey = S['AuthWithKeyOut']`
  - `RecoveryKey = S['RecoveryKeyOut']`
- Produces in `endpoints.ts`:
  - `api.auth.register(...)` returns `Promise<AuthWithKey>`.
  - `api.auth.recover(email: string, recovery_key: string, new_password: string)` returns
    `Promise<AuthWithKey>` (`auth: false`).
  - `api.me.changePassword(current_password: string, new_password: string)` returns
    `Promise<TokenPair>`.
  - `api.me.newRecoveryKey(password: string)` returns `Promise<RecoveryKey>`.
  - `api.me.delete(password: string)` returns `Promise<void>`.
- Produces in `rules.ts`:
  - `newPasswordError(password: string): string | null` returns:
    - `null` for `''`;
    - `'At least 8 characters'` for 1–7 characters;
    - `'Too long (max 72 bytes)'` for over 72 UTF-8 bytes;
    - `null` otherwise.
  - `homeRedirect(s: { recoveryKey: string | null; isNewUser: boolean }): '/recovery-key' | '/onboarding' | null`.
    The key comes first, so a user always sees the key before onboarding.
- Produces in `useAuth()`:
  - `recoveryKey: string | null`
  - `recoveryKeyReason: 'new' | 'replaced' | null`. `signUp` sets `'new'`; `recover` and
    `showRecoveryKey` set `'replaced'`; `clearRecoveryKey` sets it back to `null`.
  - `showRecoveryKey(key: string): void`
  - `clearRecoveryKey(): void`
  - `recover(email: string, key: string, newPassword: string): Promise<void>`. It saves the tokens,
    sets the user, sets `recoveryKey`, sets status `signedIn`, and leaves `isNewUser` false.
  - `changePassword(current: string, next: string): Promise<void>`. It calls `saveTokens` with
    the returned pair.
  - `deleteAccount(password: string): Promise<void>`. On success it runs `clearTokens()` and
    `resetToSignedOut()`, with **no** `api.auth.logout` and **no** `runBeforeSignOut`. On failure
    it throws and changes nothing.
  - `signUp` now also sets `recoveryKey`.

- [ ] **Step 1: Write the failing tests** (`account.test.ts`):
  - `newPasswordError`:
    - `''` → `null`
    - `'1234567'` → `'At least 8 characters'`
    - `'12345678'` → `null`
    - `'€'.repeat(25)` (75 bytes) → `'Too long (max 72 bytes)'`
  - `homeRedirect`:
    - `{recoveryKey: 'K7QF-2MXD-9PLA', isNewUser: true}` → `'/recovery-key'`
    - `{recoveryKey: null, isNewUser: true}` → `'/onboarding'`
    - `{recoveryKey: 'K7QF-2MXD-9PLA', isNewUser: false}` → `'/recovery-key'`
    - `{recoveryKey: null, isNewUser: false}` → `null`
- [ ] **Step 2: Run them to see them fail.** Run
  `cd mobile && npx jest src/__tests__/account.test.ts`. Expected: FAIL, "Cannot find module
  '@/features/account/rules'".
- [ ] **Step 3: Build it** with the interfaces above, then:
  - Run `npx expo install expo-clipboard` and `npm run gen:api`.
  - Change `register.tsx`'s inline `passwordError` to call `newPasswordError`. Its behaviour must
    not change.
- [ ] **Step 4: Run the gates.** Run `cd mobile && npm run check`. Expected: typecheck, lint and
  every jest test pass.
- [ ] **Step 5: Commit** with the message "Sign-in 4/12: app API calls, AuthProvider recovery
  state, account rules".

## App: screens

Each screen task below carries its own checklist (ui-consistency). Steps 1–3 of every screen task
are the same three:
1. Re-read that task's checklist before writing; don't work from memory.
2. Report the page ready for its check. In this plan the check is Task 12's UI checker, a separate
   agent that never wrote a page.
3. Report the status on the task line: `done` once the check has passed, or `parked — <why>`.

Mobile jest tests cover logic only (the project has no component tests). The screens are proven by
`npm run check`, then the browser run in Task 12 and the UI check.

### Task 5: Shared field 👁 and the server box only in development — done

**Files:**
- Modify: `mobile/src/components/ui/primitives.tsx` (`TextField`)
- Modify: `mobile/src/app/login.tsx`, `mobile/src/app/register.tsx`,
  `mobile/src/app/(app)/settings.tsx`. In each, the `ServerAddress` and the Connection section
  render only when `__DEV__` is true.

**Checklist:** `TextField` (shared layer) against the in-content icon buttons. Read on 2026-12-07
from `onboarding.tsx:241`, with 3 members of 6 candidates in the mobile app: bills, onboarding and
wishlist are in content; the trip page's header pencil and the two features/* cards were left out
as other positions.
- [ ] **The toggle.** It shows only when `secureTextEntry` is passed. A local `hidden` state
      starts `true`, and `secureTextEntry={hidden}` goes to the `TextInput`. *As asked (spec).*
- [ ] **The button.** `PressableScale scaleTo={0.8} hitSlop={12} accessibilityRole="button"`,
      placed inside the field row after the `TextInput`. *3 of 3, 3 files.*
      (Search: `scaleTo={0.8}` over `src`.)
- [ ] **Label.** `accessibilityLabel` is `"Show password"` while hidden and `"Hide password"`
      while shown. *As asked.*
- [ ] **Icon.** lucide `Eye` while hidden, `EyeOff` while shown, `size={20}`,
      `color={colors.muted}`.
      - Colour: *3 of 3 use `muted`*.
      - Size: no convention (20, 20, 18 across 3 files). 20 is the size the 2 files with a
        `h-11 w-11` target use.
- [ ] **Target.** `className="h-11 w-11 items-center justify-center"`. *As in bills, the one in-content
      button that sets it.*
- [ ] **Theme values.** Colour comes only through `useTheme().colors`. No literal values, and
      nothing off Tailwind's 4-px base.
- [ ] **Server box.** On login, sign-up and Settings → Connection, wrap the box in
      `__DEV__ &&`. In Settings, both the `SectionTitle` and the `Card` are wrapped. *As asked
      (spec).*
- [ ] **Not copied** from the trip page's pencil: `colors.ink` and size 22 (a header position).

Not in this task: nothing. Then steps 1–3 above, `npm run check`, and commit "Sign-in 5/12: 👁 on
password fields; server box only in development".

### Task 6: Save-your-key page and sending users to it — done

**Files:**
- Create: `mobile/src/app/(app)/recovery-key.tsx`
- Modify: `mobile/src/app/(app)/_layout.tsx`. Add
  `<Stack.Screen name="recovery-key" options={{ gestureEnabled: false }} />`.
- Modify: `mobile/src/app/(app)/(tabs)/index.tsx`. Replace the onboarding `useEffect` with
  `useFocusEffect(useCallback(...))` driven by `homeRedirect({ recoveryKey, isNewUser })`:
  - `'/recovery-key'` → `router.push('/recovery-key')`;
  - `'/onboarding'` → `markOnboarded()`, then `router.push('/onboarding')`.

**Interfaces:**
- Consumes: `useAuth().recoveryKey`, `recoveryKeyReason`, `clearRecoveryKey()`, `homeRedirect`
  (Task 4).
- **Copy:** `Clipboard.setStringAsync(key)` from `expo-clipboard`, then
  `toast({ message: 'Copied', tone: 'success' })`.
- **"I've saved it":**
  1. `clearRecoveryKey()`.
  2. `router.canGoBack() ? router.back() : router.replace('/')`.
- **If no key is waiting** (a reload on web): `router.replace('/')`.

**Checklist:** this page against the full-screen step without a header. Read on 2026-12-07 from
`src/app/(app)/onboarding.tsx:140-158` (its welcome step). That makes 1 member of 1 candidate in
`(app)`, so these are the reference's own way, not a count.
- [ ] **Route.** A `Stack.Screen` with `gestureEnabled: false` and no header. *Reference (onboarding).*
- [ ] **Holder.** `SafeAreaView className="flex-1 bg-bg"` around a
      `ScrollView contentContainerClassName="flex-grow justify-center px-6 pb-6 pt-10"`.
      *Reference.*
- [ ] **Card.** The shared `Card`:
      - title `text-lg font-bold text-ink` ("Save your recovery key");
      - body `mt-2 text-[15px] leading-6 text-muted` with the exact copy;
      - when the user came from recovery or from Settings, a second body line, "Your old key no
        longer works", written the same way.
      *Reference.*
- [ ] **The key.** In the card: `Text` with `mt-4 text-center text-3xl font-bold text-ink
      selectable`. Size: `text-3xl` is on Tailwind's scale, and the other big figure the project
      shows (the amount field) is `text-4xl`. *New position, on the scale.*
- [ ] **Copy.** The shared `Button`, `variant="secondary"`, `title="Copy"`, `className="mt-4"`.
      *The shared piece.*
- [ ] **Leave.** The shared `Button`, primary, `title="I've saved it"`, `className="mt-6"`.
      *Reference ("Let's set up").*
- [ ] **Back while the key is waiting.** Android back or browser back pops the page. Home's focus
      effect pushes it again, because `recoveryKey` is still set. *Spec.*
- [ ] **Not copied** from onboarding: `BrandHeader`, `DeveloperCredit` and the welcome text.

**How the screen knows which second line to show:** "Your old key no longer works" appears when
`useAuth().recoveryKeyReason === 'replaced'` (Task 4).

Not in this task: nothing. Then steps 1–3, `npm run check`, and commit "Sign-in 6/12: save-your-key
page after sign-up".

### Task 7: Forgot password (signed out) and the link on login — done

**Files:**
- Create: `mobile/src/app/forgot-password.tsx`
- Modify: `mobile/src/app/_layout.tsx`. Add `<Stack.Screen name="forgot-password" />` inside the
  `!signedIn` guard.
- Modify: `mobile/src/app/login.tsx`. Add a "Forgot password?" link right after the password
  field.

**Interfaces:**
- Consumes: `useAuth().recover`, `newPasswordError` (Task 4), `TextField` with 👁 (Task 5).
- On success, `recover` signs in and the guard opens `(app)`. Home's focus effect then shows the
  key page (Task 6).

**Checklist:** forgot-password against the signed-out form screens (top-level screens in `src/app`
inside the `!signedIn` guard). Read on 2026-12-07 from `src/app/register.tsx`, with 2 members
(login, register) of 2 candidates; `_layout.tsx` is not a page.
- [ ] **Holder.** `SafeAreaView flex-1 bg-bg`, around a `KeyboardAvoidingView flex-1` (with
      `behavior` `padding` on iOS), around a `ScrollView contentContainerClassName="flex-grow
      justify-center px-6 pb-6" keyboardShouldPersistTaps="handled"`. *2 of 2, 2 files.*
- [ ] **Brand.** `<View className="mb-6 mt-6"><BrandHeader logoSize={64} wordmarkSize={34} /></View>`.
      *Reference (login uses the default sizes, the bigger screen's way).*
- [ ] **Title.** `View className="mb-6"` holding `text-2xl font-bold text-ink` ("Reset your
      password") and `mt-2 text-base text-muted` (the exact copy). *Reference: register is the
      only member with a title.*
- [ ] **Fields.** The shared `TextField`:
      - **Email:** `autoCapitalize="none" autoComplete="email" keyboardType="email-address"`
        (*2 of 2*).
      - **Recovery key:** `autoCapitalize="characters" autoCorrect={false} autoComplete="off"`,
        `placeholder="XXXX-XXXX-XXXX"`.
      - **New password:** `secureTextEntry autoComplete="new-password"`, with
        `error={newPasswordError(pw)}` and `hint="At least 8 characters"`. *Reference.*
- [ ] **Form failure.** `Text accessibilityRole="alert" className="mb-3 text-[15px] text-danger"`
      with `errorMessage(err)`, placed above the button. *4 of 4 failure lines across 4 files.*
      (Search: that exact `className` over `src`.)
- [ ] **Buttons.** The shared `Button`, primary, "Reset password", with `loading={busy}`. Then a
      ghost `Button` `className="mt-2"`, "Back to sign in", which does
      `router.canGoBack() ? router.back() : router.replace('/login')`. *2 of 2.*
- [ ] **Submit state.** Set `busy` around the await; clear the error on submit; check that all
      three fields are filled before calling. *2 of 2.*
- [ ] **Bottom line.** "Lost your recovery key too? …" with `mt-3 text-center text-sm text-muted`.
      *As login writes its tagline, the one centred note in the family.*
- [ ] **Login link.** A ghost `Button` "Forgot password?" placed straight after the password field,
      `className="-mt-2 mb-2 self-end"`, with
      `onPress={() => router.push('/forgot-password')}`.
      - No member has a link under a field; the position comes from the spec ("next to the
        password field").
      - The piece is the shared ghost Button, as the family writes its text links (2 of 2).
- [ ] **Server box.** `{__DEV__ && <ServerAddress />}`. *As asked.*
- [ ] **Not copied** from register: `DeveloperCredit withInstagram`, the name field, and
      "I already have an account".

Not in this task: nothing. Then steps 1–3, `npm run check`, and commit "Sign-in 7/12: forgot
password with the recovery key".

### Task 8: Change password screen — done

**Files:**
- Create: `mobile/src/app/(app)/account/password.tsx`
- Modify: `mobile/src/app/(app)/_layout.tsx`. Add
  `<Stack.Screen name="account/password" options={{ ...header, title: 'Change password' }} />`.

**Interfaces:**
- Consumes: `useAuth().changePassword`, `newPasswordError` (Task 4).
- On success:
  1. `toast({ message: 'Password changed. Your other devices are signed out.', tone: 'success' })`.
  2. `router.back()`.
- An `ApiError` with code `same_password` shows its message as the new-password field's `error`.

**Checklist:** this page against the header form screens. Read on 2026-12-07 from
`src/app/(app)/trip/[id]/edit.tsx`.
- Members: 5 of 12 candidates in `(app)`: expense/new, expense/[id], trip/new, trip/[id]/edit and
  trip/[id]/expense (one form each).
- Left out: bills, budget, goals, import, money, savings and wishlist. They share the holder but
  are lists with a form inside.
- Search: `contentContainerClassName="p-4 pb-12"` over `src/app`.

- [ ] **Header.** Registered in `(app)/_layout.tsx` with `{ ...header, title }`. *5 of 5.*
- [ ] **Holder.** `KeyboardAvoidingView className="flex-1 bg-bg"` (with `behavior` `padding` on
      iOS), around a `ScrollView contentContainerClassName="p-4 pb-12"
      keyboardShouldPersistTaps="handled"`. *5 of 5, 5 files.*
- [ ] **Fields.** The shared `TextField`:
      - **Current password:** `secureTextEntry`, `autoComplete="password"`.
      - **New password:** `secureTextEntry`, `autoComplete="new-password"`,
        `error={newPasswordError(..) ?? sameError}`, `hint="At least 8 characters"`.
      *The shared piece.*
- [ ] **Form failure.** The `alert` line `mb-3 text-[15px] text-danger`. *4 of 4.*
- [ ] **Submit.** The shared `Button`, primary, "Change password", `loading`, `className="mt-4"`.
      *As TripForm, the reference's form.*
- [ ] **Success.** A success toast, then `router.back()`. *Reference ("Saved" → back).*
- [ ] **Not copied** from trip edit: its loading/`ErrorState` branch (nothing loads here),
      `TripForm`, and `router.dismissTo`.

Not in this task: nothing. Then steps 1–3, `npm run check`, and commit "Sign-in 8/12: change
password screen".

### Task 9: New recovery key screen (from Settings) — done

**Files:**
- Create: `mobile/src/app/(app)/account/recovery-key.tsx`
- Modify: `mobile/src/app/(app)/_layout.tsx`. Add
  `<Stack.Screen name="account/recovery-key" options={{ ...header, title: 'Recovery key' }} />`.

**Interfaces:**
- Consumes: `api.me.newRecoveryKey`, `useAuth().showRecoveryKey` (Task 4).
- On success:
  1. Invalidate `keys.me`.
  2. `showRecoveryKey(res.recovery_key)`.
  3. `router.replace('/recovery-key')`. "I've saved it" there then returns to Settings.

**Checklist:** this page against the header form screens. Read on 2026-12-07 from
`src/app/(app)/trip/[id]/edit.tsx`. Members: 5 of 12 candidates in `(app)`, the same family and
search as Task 8.
- [ ] **Header.** `{ ...header, title: 'Recovery key' }`. *5 of 5.*
- [ ] **Holder.** `KeyboardAvoidingView flex-1 bg-bg`, around a `ScrollView p-4 pb-12
      keyboardShouldPersistTaps="handled"`. *5 of 5.*
- [ ] **Explanation.** A `Card className="mb-4"` with `Text className="text-sm leading-5
      text-muted"`: "Your new key replaces the old one. Enter your password to get it." *As
      Settings writes its explanations, 2 of 2 cards; no family member explains above its form.*
- [ ] **Field.** The shared `TextField` "Password", with `secureTextEntry` and
      `autoComplete="password"`.
- [ ] **Form failure.** The `alert` line. *4 of 4.*
- [ ] **Submit.** Primary `Button` "Get a new key", `loading`, `className="mt-4"`.
- [ ] **Not copied** from trip edit: the loading branch, `TripForm`, and `router.dismissTo`.

Not in this task: nothing. Then steps 1–3, `npm run check`, and commit "Sign-in 9/12: new recovery
key from Settings".

### Task 10: Delete my account screen — done

**Files:**
- Create: `mobile/src/app/(app)/account/delete.tsx`
- Modify: `mobile/src/app/(app)/_layout.tsx`. Add
  `<Stack.Screen name="account/delete" options={{ ...header, title: 'Delete account' }} />`.

**Interfaces:**
- Consumes: `useAuth().deleteAccount` (Task 4) and `confirmDestructive(title, message, action,
  onConfirm)` from `@/features/trips/confirm`. That piece already has a `.web.ts` version; it stays
  where it is.
- Flow:
  1. `confirmDestructive('Delete your account?', "Everything is deleted and can't be undone.",
     'Delete', run)`.
  2. `run` awaits `deleteAccount(password)`.
  3. On success: `toast({ message: 'Your account was deleted.' })`. The guard shows `/login`.
  4. On failure: the alert line shows `errorMessage(err)`.

**Checklist:** this page against the header form screens. Read on 2026-12-07 from
`src/app/(app)/trip/[id]/edit.tsx`. Members: 5 of 12 candidates in `(app)`, the same family and
search as Task 8.
- [ ] **Header.** `{ ...header, title: 'Delete account' }`. *5 of 5.*
- [ ] **Holder.** `KeyboardAvoidingView flex-1 bg-bg`, around a `ScrollView p-4 pb-12
      keyboardShouldPersistTaps="handled"`. *5 of 5.*
- [ ] **Warning.** A `Card className="mb-4"` with `Text className="text-sm leading-5
      text-muted"`: "This deletes your account and everything in it: spends, budgets, bills, goals,
      savings, trips and imports. It can't be undone." *As Settings writes explanations, 2 of 2.*
- [ ] **Field.** The shared `TextField` "Password", with `secureTextEntry` and
      `autoComplete="password"`.
- [ ] **Form failure.** The `alert` line. *4 of 4.*
- [ ] **Delete.** The shared `Button` with `variant="danger"`, "Delete my account",
      `className="mt-4"`, and `loading`. *Reference ("Delete trip" is danger).*
- [ ] **Asking first.** Use `confirmDestructive`, the shared piece, **not** `Alert.alert`.
      Settings' own `Alert.alert` does nothing on web.
- [ ] **Not copied** from trip edit: the loading branch, `TripForm`, `router.dismissTo`, and
      `className="mt-3"` on its delete button (here the delete button is the only button).

Not in this task: nothing. Then steps 1–3, `npm run check`, and commit "Sign-in 10/12: delete
account screen".

### Task 11: Settings rows — done

**Files:**
- Modify: `mobile/src/app/(app)/settings.tsx`

**Interfaces:**
- Consumes the routes from Tasks 8–10 and `me.data?.has_recovery_key`.
- **Security section:**
  - Keep `<LockSettingCard />`.
  - Under it, add `<Card className="mt-4 py-1">` with two rows:
    - `ListRow` "Change password" → `/account/password`;
    - `ListRow` "Recovery key", `subtitle` "Set up" or "Not set up" → `/account/recovery-key`.
- **Account card:** add a danger `Button` "Delete my account" → `/account/delete` under "Sign
  out".

**Checklist:** the Settings rows against the navigation rows. Read on 2026-12-07 from
`src/app/(app)/(tabs)/more.tsx`, with 12 rows across 2 files (more, import/index).
- [ ] **Holder.** `Card className="py-1"`, with `mt-4` between two cards in a column. *More: 3
      cards, 2 gaps of `mt-4`.*
- [ ] **Row.** The shared `ListRow` with `title`, an optional `subtitle` and `onPress`. *12 of
      12, 2 files.*
- [ ] **Right.** `<ChevronRight size={18} color={colors.faint} />`. *12 of 12, 2 files.*
- [ ] **Left.** The icon tile:
      - `View className="h-10 w-10 items-center justify-center rounded-xl border-2 border-outline bg-accent-soft"`;
      - lucide `size={20} color={colors.accent}`: `KeyRound` (password) and `ShieldCheck` (key).
      *11 of 12 (More); import rows have none.*
- [ ] **Delete.** The shared `Button` with `variant="danger"`, in the Account `Card className="gap-3"`,
      after "Sign out". *As "Remove demo data", Settings' one danger button.*
- [ ] **Not copied** from More: its `Screen title`. Settings has the stack header.

Not in this task: nothing. Then steps 1–3, `npm run check`, and commit "Sign-in 11/12: Settings
rows for password, recovery key and delete".

## Close

### Task 12: Browser run, UI check, docs

**Files:**
- Modify: `docs/PLAN.md` (decision row D30) and `docs/VIVA_NOTES.md`:
  - why a recovery key and not email (Render's free plan blocks SMTP; the user declined email);
  - how the lock avoids revealing which emails have accounts.
- Create (scratchpad only, never in the repo): `drive-sign-in-e2e.js`, modelled on
  `drive-trip-delete.js`, running against `http://localhost:8001`.

- [ ] **Step 1: Browser run.** Open the LAN Expo URL in mobile emulation and switch the server to
  `:8001`. Each line below is checked:
  1. Register. The key page appears before onboarding; Copy shows "Copied".
  2. Browser back on the key page → the key page again.
  3. "I've saved it" → onboarding → finish.
  4. Sign out. Login with a wrong password 5 times. The 6th try, with the right password, shows
     "Too many tries. Try again in 15 minutes".
  5. "Forgot password?" with the key typed in lower case without dashes, plus a new password →
     signed in → the key page says "Your old key no longer works" → Home.
  6. Settings shows "Set up". Change password works and shows the toast.
  7. Recovery key → a new key → back to Settings.
  8. Delete my account:
     - a wrong password shows the error and the app stays signed in;
     - the right password → the login screen with "Your account was deleted.";
     - from the delete request on, no further request goes to `/auth/logout` or `/devices`.
  9. On every screen, the 👁 toggles the field. No server box shows when `__DEV__` is false.
     (This needs an export build; note it as not checkable in dev, and checked only by reading.)

  Expected: every line OK. Save the screenshots to `scratchpad/shots12/`.

- [ ] **Step 2: Calibrate the UI check.**
  1. Make `mktemp -d` and run `git worktree add` there at HEAD.
  2. In that copy, plant one partial type bundle in each reference:
     - `register.tsx` title → `font-semibold`;
     - `onboarding.tsx` welcome title → `text-base`;
     - `trip/[id]/edit.tsx` → `className="mt-2"` on the danger button.
  3. A separate agent, given `ui-consistency:verifying` and the checklists of Tasks 6, 7 and 8,
     is told only that the copy differs somewhere. Every plant must be named. A miss means the
     check is blind there: say so and stop.
  4. Remove the worktree afterwards.

- [ ] **Step 3: UI check.** A new agent, not the calibrated one and not the author, gets
  `ui-consistency:verifying`, every checklist above and the changed pages. It checks each page,
  then all pages of each kind together.
  - Fix what it reports, at most twice.
  - List anything still open in its own words.
  - Tick Tasks 5–11 `done`, or mark them `parked — <why>`.

- [ ] **Step 4: Final gates and commit.** Run both gates. Then commit "Sign-in 12/12: docs and
  decision D30". Tasks 5–11 are ticked here, and the plan stays in the repo as the record, like
  the trip plan.
