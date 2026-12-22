# Savamore — Implementation Plan (v2)

**Status**
- v1 approved, with the decisions in §0.
- v2 adds the mobile architecture.
- Phase 1 backend is in progress.
- No mobile code until the Phase 1 API tests pass.

**Product:** an explainable, predictive personal finance assistant for Indian students and young professionals. INR by default, IST by default.

**Hard rules from the master prompt**
- Validate forecasts chronologically.
- Report real metrics only.
- Never guarantee a prediction.
- No investment advice.
- Never store banking credentials.
- An LLM may only rephrase verified facts. It never produces numbers.

---

## 0. Decisions log

| # | Decision |
|---|---|
| D1 | **Budget is a SPENDING budget.** Savings goals are separate entities and are never subtracted from the budget. If income is set and `(income in cycle − budget) < sum of monthly savings contributions`, show a warning. |
| D2 | Under 14 days of data: rough estimate only. No overrun % and no fan chart. |
| D3 | Backend: FastAPI + SQLAlchemy 2 + Alembic + Pydantic 2 + statsmodels/pandas/numpy/scikit-learn. **SQLite in dev**; migrations and types kept portable to PostgreSQL. Mobile: React Native + Expo (TypeScript). |
| D4 | Forecasting choices approved: ranking by total-spend MAE, the simple model wins ties within 5%, an "unreliable" flag under 5 windows, a centred range with ~80% coverage check, seeded simulations, 90-day cash-flow projection for "earliest date", and tier labels supplied by the server. |
| D5 | Money is integer paise end to end. The API accepts and returns `*_paise` integers; the app formats `₹1,23,456.00` with Indian digit grouping. |
| D6 | Mobile auth: the access JWT (15 min) and an opaque refresh token are both returned in the **JSON body** and stored in `expo-secure-store`. There are no cookies. Refresh tokens rotate, and reuse of a rotated token revokes every session for that user. |
| D7 | No `READ_SMS` permission. SMS arrives by paste or the Android share intent and is always confirmed before saving. |
| D8 | Home shows Safe to Spend Today as the **big number** (fixed for the day) and "₹X left today" as a smaller line underneath. Overdue bills appear in **red** on Home with a "Mark paid" action. |
| D9 | Git: commit at the end of every completed sub-step. Secrets live only in `.env`; only `.env.example` files are committed. |
| D10 | Docker isn't installed, so the PostgreSQL test run stays in Phase 6. |
| D12 | Mobile toolchain: Expo SDK 58 (React Native 0.88), which needs Node ≥ 22.13. The existing `~/.local/node22` (v22.23) is used. |
| D13 | Styling: NativeWind 4.2.7 (stable) with Tailwind 3.4. Theme colours are CSS variables set with NativeWind's `vars()` on a root view, so one set of class names works in dark (default), light and system themes. |
| D14 | Swipe-to-delete commits the delete at once, and **Undo** calls `POST /expenses/{id}/restore`. Soft delete makes the undo exact, and nothing is lost if the app closes during the toast. |
| D15 | API types are generated from the backend's OpenAPI schema (`npm run gen:api`). Response models use `OutModel`, so fields with defaults are typed as always present. |
| D17 | Cartoon redesign (user's choice from five mockups): **Mint Pop** light theme is the default and **Night Toon** is the dark option (Settings: Light/Dark/System). The look is thick outlines, hard boxShadow "sticker" shadows, the Fredoka font (one file per weight via a `Text` wrapper), and outlined pastel picture tiles. This replaces D16's palette, and contrast is still enforced by tests. Changes the original "dark by default" requirement at the user's request. |
| D18 | Phase 3B ranges use the **stratified single-day bootstrap**, not the 7-day block bootstrap that FORECASTING §4.6 planned for low coverage. Measured on 100 synthetic users, blocks covered fewer real totals (56–71% vs 68–73%). Coverage is below the 80% target either way, so every range shows the user's own measured coverage, and EVALUATION.md reports it. |
| D19 | Phase 3C insights are **rebuilt from live data on every request**, with stable ids (a hash of user + finding), instead of the `insights` / `insight_sources` tables in §3. Only dismissals are stored (`insight_dismissals`, migration 0004). This way an edited or deleted expense changes the insights at once, and nothing goes stale. The sources ("Why?") come back in the same response. |
| D20 | Anomalies compare a purchase with the **same shop** (at least 5 earlier purchases) before falling back to the whole category, and need z > 3.5, **at least 3× and at least ₹100 above usual**. IsolationForest was evaluated and **not shipped**: it lost on F1 to MAD (EVALUATION.md). Only variable spending is judged; one-offs are already labelled unusual by the user. |
| D21 | Phase 5A parsing is **rule-based and reviewed**, not machine-learned. SMS: each piece (direction, amount, date, shop, account, reference) is found separately, so one parser covers ~25 banks' formats. It is tested on a 62-message real-format corpus. Typed shorthand is stateless (drafts → `POST /expenses/bulk`). SMS and CSV go through a stored review (`import_batches`/`import_rows`) with duplicate flags. Confirmed shop → category choices are learnt (`merchant_rules`) and beat keyword guesses. CSV is sent as text in JSON (no multipart dependency). |
| D22 | **Renamed to Savamore** (tagline "Spend smart. Save more.", credit "Developed by PPG", contact via Instagram @p.p.g07). Every user-facing name and brand string comes from `mobile/src/constants/brand.ts`; the home-screen name is `expo.name` in app.json. Internal identifiers are deliberately unchanged so nothing breaks: the `SPENDAHEAD_*` environment variables (your existing `.env` and JWT secret keep working), the `spendahead.db` file, the Python/npm package names, and the app's slug, URL scheme and Android package id. |
| D23 | **Wishlist and reminders (5B).** A wish waits **48 h** (`wishlist_items`, migration 0006). Buying is refused (409 `still_cooling`) until then, and records a **one-off** expense so it doesn't bend the daily forecast. "Still thinking" adds 24 h from now and never shortens the wait. Each waiting item's "when it fits" reuses the Simulator's `earliest_fit` rule and wording, so the two screens can't disagree. "Saved by waiting" is only the total of items the user dropped: a fact, not an estimate. Reminders are **local notifications scheduled on the phone** (expo-notifications; they work in Expo Go): bills the day before they're due at a chosen hour, wishlist items when the wait ends. The schedule is re-planned from the latest data, at most 40 pending, and cleared on sign-out. Nothing goes to a push service; server push stays in 5D. |
| D24 | **EMIs, insurance and savings (5E), the user's idea.** EMIs and insurance premiums are **bills with details** (`recurring_expenses.bill_type` emi / insurance, plus provider, cover, loan amount and total EMIs; migration 0007). That makes them committed spending, set aside before safe-to-spend like rent, and they get bill reminders. An EMI stores its last date, so "EMIs left" and "left to pay = EMIs left × EMI" are counted, never estimated. Outstanding principal would need the interest rate, so the app doesn't claim it. **Savings plans** (SIP, mutual fund, stocks, LIC, FD, RD, PPF, NPS, gold) are separate from spending (D1). They record money *put in*: regular dues ticked off once each, one-off entries, an opening amount, and an optional value the user types in. The app never fetches prices or suggests products. Regular contributions join savings goals in the D1 "income covers budget + savings" check. Totals are shown for this cycle, the Indian financial year (Apr–Mar) and all time. Bills keep no CHECK on `bill_type`: adding one would rebuild the table on SQLite while payments reference it, so the API validates it instead. |
| D25 | **A dedicated "My savings" screen** (user request), opened from a **Home card**; the user chose no new tab. It brings together everything saved and how the user is protected: total put in, this month, this financial year and regular savings per month; a *share by type* bar with a legend (Stocks, Mutual funds & SIP, LIC, FD & RD, PPF & NPS, Gold, Other), whose rows also filter the plan list; protection (insurance cover from policies, life cover from LIC-type plans); and savings goals. EMIs and insurance stay on "EMIs & insurance". Colours: each group always gets the same chart colour (fixed order, never by rank), "Other" is neutral, and segments are outlined in ink with 2 px gaps. The palette validator passes colour-blind separation (worst adjacent ΔE 13.3); the pastel fills fail its lightness band and warn on contrast against white. That is relieved by the ink outlines and a legend that states each amount and % in text. Shares use largest-remainder rounding, so the percentages add up to 100. Computed in the app from `/savings-plans`, `/commitments` and `/savings-goals`, with no new API. |
| D26 | **Spending heatmap (5C).** Two views under Insights → Heatmap. **Days:** a Monday-first calendar of a cycle, browsable back 24 cycles, with no-spend days and the biggest day (`GET /analytics/calendar`). **Hours:** a 7 × 24 weekday × hour grid over the last 4, 8 or 12 weeks, in the user's timezone, with the busiest slot and a part-of-day split (`GET /analytics/heatmap`). Only day-to-day spending counts (variable + one-off): bills follow the biller's calendar, not habits. Expenses saved without a time are left out of the hour grid and counted in `untimed`, never guessed. The pattern sentence needs ≥ 10 timed purchases. Colour is one hue (mint) in four levels plus a neutral "nothing". Levels are quartiles of the non-zero values, so one huge day can't wash out the rest; the legend shows the ₹ range of each level. The ramp passed the dataviz ordinal validator in both themes: steadily lighter or darker, every step ≥ 2:1 against the card, and day numbers ≥ 4.3:1 on every level. The grid is plain Views (168 cells) rather than Skia: it works on web, and one press area maps the tap to a cell, so the tap target isn't a 12 px square. |
| D27 | **5D: lock, morning summary and AI rewording.** **App lock** (expo-local-authentication, works in Expo Go): fingerprint, face or phone PIN on open and after 30 s in the background; turning it on or off needs a successful check; "Sign out instead" as an escape hatch; the app stays covered until the setting is read. **Morning summary:** `GET /summary/morning?day=` computes that day's safe-to-spend as at the start of the day (same ledger as Home) plus bills due and wishlist items ready, worded only from `facts`. The phone schedules it as a **local** notification, so amounts never pass through a push service. **Server push** (installed builds only; Expo Go has none on Android): `/devices` stores the Expo push token, morning hour and the last day the phone covered itself, and the hourly `send-morning-push` sends a **generic** "Good morning" with no amounts, only on days the phone didn't cover. Dead tokens are removed and the token is unregistered before sign-out. **AI rewording** (optional, off twice: server `SPENDAHEAD_AI_REPHRASE` and the user's switch): `claude-opus-5-5` at low effort, structured `{title, body}` output, server-side refusal fallback `"default"`. It gets only the template text and its facts. Every number in the reply must appear in the facts (`unverified_numbers`) and lengths are capped, otherwise the template is kept; refusals, timeouts and API errors also keep the template. The app shows "Reworded by AI · numbers checked". |
| D28 | **Logo: "Rising S"** (the user's pick of two designs, 7 Nov 2026). The S turns into an up-arrow next to a yellow coin, on a mint sticker badge; the wordmark is "sava" + "more" on a mint sticker. Drawn as SVG in `brand.tsx` (variants mint, cream and ink) and exported to PNG for the iOS icon, the Android adaptive icon (background, foreground and monochrome), the splash and the favicon, replacing Expo's default icons. Uses the app's own theme colours. |
| D29 | **Hosting: Render + Neon, free plans** (user's choice, 7 Nov 2026). API: Render Docker web service in Singapore, built from `backend/Dockerfile`, running `alembic upgrade head` on every start and then uvicorn behind Render's HTTPS proxy. Database: Neon Postgres 16 (Singapore). Secrets live only in Render's environment (JWT secret generated by Render). The free server sleeps after 15 min idle (~30–60 s to wake), so the app's request timeout is 60 s and only a slow answer waits; no connection still fails at once. Since 22 Dec 2026 a scheduled GitHub Actions job (`keep-awake.yml`) visits `/health` every 5 minutes so it doesn't sleep (user's complaint: slow first open of the day); `/health` doesn't touch Neon, which still sleeps. CI (GitHub Actions) runs the backend on SQLite and PostgreSQL 16, plus the app checks. |
| D30 | **Sign-in: recovery key, wrong-try lock and account screens** (user's choice, 7 Dec 2026: no email codes). **Forgot password uses a recovery key** shown once at sign-up: 12 characters from Crockford base32, shown as `XXXX-XXXX-XXXX`, stored only as a bcrypt hash, and accepted as people type it (any case, spaces or no dashes, O→0, I/L→1). `POST /auth/recover` sets a new password, signs out every other device and returns a new key. A wrong key, an unknown email and an account without a key all get the same 401 `invalid_recovery`, with a dummy bcrypt check so the timing matches. **Why not email:** Render's free plan blocks outbound SMTP (ports 25, 465 and 587), and the user declined email codes. **Lock:** 5 wrong tries for one email (lower-cased, trimmed) within 15 min → 429 `too_many_attempts` with `Retry-After`, kept separately for login and recovery (`auth_failures`, migration 0010). Unknown emails are counted and locked exactly like real ones, so the lock never shows which emails have accounts; refused tries aren't counted; a correct password clears the login count, a recovery clears both. The signed-in password checks (change password, new key, delete account) count under login. **App:** 👁 on every password field; Settings → Change password (this phone stays signed in, others are signed out), Recovery key (Set up / Not set up) and Delete my account (asks first). A new key is kept only in memory and shown until "I've saved it". Deleting the account clears the session on the phone with no further server calls. The server box shows only in development builds. Existing accounts keep working and get a key from Settings. |
| D31 | **Home-screen web app on GitHub Pages** (user's choice, 7 Dec 2026: free, no Apple fee; the repo was made public for it). `.github/workflows/pages.yml` builds the web app on every push to `main` with `mobile/scripts/build-web-pages.sh` (single-page output under `/SAVAMOR-E`, the live API built in) and publishes it to https://parthagayen2002.github.io/SAVAMOR-E/. People open it in Safari or Chrome and add it to the home screen (`manifest.json`, icons and Apple tags; links into the app work through `404.html`). **Sign-in on the web is kept in localStorage**, replacing the memory-only rule: without it the home-screen app signs you out every time the phone closes it. The cost is that a script running on the page could read the refresh token, so the page loads no outside scripts and a Content-Security-Policy allows only its own (plus WebAssembly for the Skia charts and the API origin). The safer cookie sign-in needs the site and the API on one domain, which costs money. **Not on the web version:** bill reminders and App lock (phone-only); a passkey (Face ID) lock for the web is possible later. The API always allows the site's origin (`WEB_APP_ORIGIN` in `backend/app/config.py`), so it needs no Render setting. |
| D32 | **No demo data** (user's choice, 21 Dec 2026: "the user will use the app fully fresh"). Every account starts empty: the demo loader is gone from onboarding and Settings, the `/demo` endpoints and the `seed-demo`/`wipe-demo` commands are removed, and so are the "Demo" badges. Migration 0011 deletes the demo rows accounts already had (real rows untouched: a real payment of a demo bill is kept and unlinked; each affected account's cached backtests, dismissed insights and unused tags are reset), then drops the `is_synthetic` columns. It drops them with a plain `DROP COLUMN`, not a SQLite table rebuild, because SQLite migrations run with foreign keys on and a rebuild would cascade into child rows. The synthetic generator stays for the offline evaluations and the tests (`tests/history.py`). Replaces D11. |
| D33 | **Say it 🎤: add expenses by voice** (user's choice, 21 Dec 2026). A third tab on the Add screen. The browser's speech recognition (`en-IN`) turns speech into text on the phone; the text goes through the same parser as Type it, and the person checks the drafts and taps Save (nothing is saved unheard). No audio is kept; the AI does not read sentences (D27). The parser now understands speech: number words ("two hundred and fifty", Indian "three fifty" = 350), "and" and items said in one breath ("chai 20 auto 80") split only when both sides are items, and "I"/"rupee" are dropped. Where speech is missing or refused (often an iPhone home-screen app; the phone build), the tab says to use the keyboard's 🎤. Design: `docs/superpowers/specs/2026-12-21-voice-add-design.md`. |
| D34 | **Photo of a bill: import a bill by camera** (user's request, 22 Dec 2026; the calls are mine). A third card on Import, beside SMS and CSV, in the web app only. The phone reads the photo with Tesseract.js (on the device, free, no AI: D27); only the text goes to the server, and the photo is never uploaded or kept. One bill becomes one expense (its total, shop and date) in the usual review, so nothing is saved until the person taps Import; a bill without a readable total waits for an amount. The reader's files (about 7 MB, downloaded once, then cached) are served from the site itself, because the CSP allows no CDN; `npm install` copies them into `public/ocr/`. New expense source `bill` (migration 0012). Since 0012, `alembic/env.py` turns foreign keys off for SQLite migrations and checks every link before committing, because a batch table rebuild with them on deleted rows that pointed at the table. |
| D16 | "Midnight Mint" theme (Phase 2 review): midnight-navy surfaces, mint accent, `accent-soft`, `info` and a 6-colour chart palette in `mobile/src/theme/tokens.ts`. A unit test enforces WCAG contrast. Home order: header + Demo badge → Safe to Spend hero → runway warning (plus overdue bills) → budget bar by category → 3 stat tiles → recent expenses. Upcoming bills and goal details moved to their screens, reached from the tiles. |
| D11 | Demo data: every generated row has `is_synthetic = true` (expenses, bills, income, goals, budget plans). The app shows a "Demo data" badge, and `DELETE /demo/data` wipes it. The unused `users.is_demo` column was dropped. |

---

## 1. Architecture

```
┌─────────────────────────────────────────┐            ┌──────────────────────────────────────────┐
│ Android phone (Expo Go in dev → APK)     │   HTTPS    │ API — FastAPI (Python 3.12)              │
│ React Native + Expo Router + TypeScript │◀──────────▶│  api/routers → services → models         │
│ NativeWind (dark default), victory-native│  JSON+JWT  │  domain/ (pure Python, no DB, unit tests)│
│ TanStack Query (cache, pull-to-refresh)  │            │   money · cycle · recurrence · ledger    │
│ expo-secure-store (tokens)               │            │   forecasting/ · simulator · insights/   │
│ expo-local-authentication (app lock)     │            │   parsing/ (NL, SMS, CSV) · synthetic/   │
│ expo-notifications (local + remote)      │            │  jobs/ (morning push, Phase 5)           │
│ expo-document-picker (CSV)               │            └────────────────┬─────────────────────────┘
└─────────────────────────────────────────┘                             │ SQLAlchemy 2 / Alembic
               ▲ Expo Push Service (Phase 5)                            ▼
               └──────────────────────────────────────── SQLite (dev) │ PostgreSQL (deploy)
```

**Development loop**
- The API runs on `0.0.0.0:8000`.
- The app reads `EXPO_PUBLIC_API_URL` (for example `http://192.168.1.20:8000`) and runs in Expo Go on your phone over the LAN.

**Release**
- Backend goes to Render or Railway, on Postgres.
- The Android APK is built with EAS Build (`preview` profile).

**Expo Go limits we design around**
- **Remote push** isn't available on Android in Expo Go (SDK 53+). Local notifications work. The morning push therefore needs an EAS **development build**, planned for Phase 5.
- **Share intent** needs a native config plugin, so it also needs the development build. Paste-to-import works in Expo Go.

**API contract.** FastAPI's `/openapi.json` generates `mobile/src/api/schema.d.ts` via `openapi-typescript`. The app never hand-writes response types.

**Portability (SQLite now, Postgres later)**
- `Uuid` type: native on Postgres, CHAR(32) on SQLite.
- Enums are VARCHAR + CHECK, not native enums.
- Tags use junction tables instead of `TEXT[]`.
- Emails are lowercased in the app layer instead of using `CITEXT`.
- Timestamps go through a UTC-normalising type, and partial indexes are supported on both databases.
- CI runs the test suite on both databases in Phase 6.

---

## 2. Folder structure

```
spendure/
├─ docs/            PLAN.md, EVALUATION.md (Phase 3), API.md (generated)
├─ backend/
│  ├─ pyproject.toml          deps, pytest + ruff config
│  ├─ alembic.ini
│  ├─ alembic/                env.py (batch mode for SQLite), versions/
│  ├─ app/
│  │  ├─ main.py              create_app(), routers, error handlers, /health
│  │  ├─ config.py            pydantic-settings (.env): DATABASE_URL, JWT_SECRET, token TTLs
│  │  ├─ db.py                engine, SessionLocal, Base, UTCDateTime type
│  │  ├─ security.py          bcrypt hashing, JWT encode/decode, refresh-token hashing
│  │  ├─ models/              SQLAlchemy ORM, one module per aggregate
│  │  ├─ schemas/             Pydantic request/response models
│  │  ├─ api/deps.py          get_db, get_current_user
│  │  ├─ api/routers/         auth (+ /me), categories, expenses, recurring, finance
│  │  │                       (income, budget, savings, cycles) (P1) · dashboard, analytics, demo (P2) ·
│  │  │                       forecast, insights (P3) · simulate (P4) · imports, wishlist, devices (P5)
│  │  ├─ services/            DB-aware business logic (scoping by user_id lives here)
│  │  ├─ domain/              PURE: money, cycle, recurrence (P1) · ledger, synthetic/ (P2) ·
│  │  │                       forecasting/, anomalies, insights/ (P3) · simulator (P4) · parsing/ (P5)
│  │  └─ jobs/                morning_push.py (P5, run by Render cron)
│  └─ tests/                  domain/ (pure), api/ (TestClient + temp DB), conftest.py
└─ mobile/                    Expo SDK 58 (as built in 2C)
   ├─ app.json, tailwind.config.js, babel.config.js, metro.config.js, eslint.config.js
   └─ src/
      ├─ app/                 Expo Router routes (see §5)
      │  ├─ (auth)/           login, register
      │  └─ (app)/            (tabs)/{index,transactions,insights,simulator,more}, onboarding,
      │                       expense/new (modal), expense/[id], budget, goals, bills, settings
      ├─ api/                 client.ts (base URL, single-flight refresh), endpoints.ts, queries.ts,
      │                       types.ts, schema.d.ts + openapi.json (generated: npm run gen:api)
      ├─ auth/                AuthProvider (session restore, sign in/up/out)
      ├─ components/          ui/ primitives, Toast, states; Screen, TransactionRow, CategoryIcon,
      │                       DayPicker, ServerAddress
      ├─ features/            home/, expense/ExpenseEditor, insights/CompareChart
      ├─ lib/                 money (Indian grouping), dates, storage (secure-store), groupByDay
      ├─ theme/               tokens (CSS-variable palettes), ThemeProvider (dark default)
      └─ __tests__/           jest: money, dates, API client
```

The earlier "repositories" layer is dropped. Services hold the queries, because a separate layer would only add indirection at this size.

---

## 3. Final schema (v2)

Conventions:
- Every user-owned table has `user_id → users ON DELETE CASCADE`.
- Every table has `created_at` and `updated_at`.
- Amounts are `BIGINT` paise with `CHECK (> 0)`.
- Timestamps are stored in UTC.

**Phase 1 (built now)**

```
users             id, email UNIQUE (lowercased), password_hash, display_name, currency='INR',
                  timezone='Asia/Kolkata', cycle_start_day 1..31 (1 = calendar month; clamped),
                  is_demo=false
refresh_tokens    id, user_id, token_hash UNIQUE, expires_at, revoked_at, replaced_by_id
categories        id, user_id NULL (NULL = system), name, icon, color, is_archived
                  System: Food, Transport, Shopping, Entertainment, Education,
                          Bills & subscriptions, Healthcare, Travel, Other
income_sources    id, user_id, name, amount_paise, frequency(monthly|weekly|biweekly|one_time),
                  pay_day NULL, anchor_date NULL, is_active
recurring_expenses id, user_id, name, amount_paise, category_id, merchant,
                  frequency(monthly|yearly|weekly), due_day, due_month NULL,
                  start_date, end_date NULL, is_active
budget_plans      id, user_id, effective_from DATE, budget_paise          ← spending budget only (D1)
                  UNIQUE(user_id, effective_from)
category_budgets  budget_plan_id, category_id, limit_paise   PK(plan, category)
savings_goals     id, user_id, name, target_paise, monthly_contribution_paise, saved_paise=0,
                  target_date NULL, is_active                                ← new (D1)
expenses          id, user_id, amount_paise, spent_at, time_known, category_id,
                  merchant NULL, merchant_raw NULL, note NULL,
                  kind(variable|committed|one_off), recurring_expense_id NULL, occurrence_date NULL,
                  source(manual|nl|sms|csv|recurring|synthetic), deleted_at NULL
                  UNIQUE(recurring_expense_id, occurrence_date) WHERE deleted_at IS NULL
                  INDEX(user_id, spent_at)
tags              id, user_id, name (lowercased)   UNIQUE(user_id, name)
expense_tags      expense_id, tag_id                 PK(expense_id, tag_id)
```

**Later phases (shape fixed now, migrations added per phase)**

```
P3  backtest_runs     id, user_id, run_at, data_fingerprint, tier, history_days, horizon_days,
                      n_origins, results JSON, selected_model, selection_reason
P3  insights          id, user_id, type(trend|anomaly|category_overrun|recommendation|wishlist),
                      title, body, body_source(template|llm), severity, cycle_start,
                      facts JSON (the verified numbers), counterfactual JSON NULL,
                      generator_version, dismissed_at
P3  insight_sources   insight_id, expense_id      PK(insight_id, expense_id)   ← "Why?"
P5  wishlist_items    id, user_id, item, price_paise, category_id, url, remind_at (= +48h),
                      decision(pending|bought|skipped), decided_at, expense_id NULL
P5  import_batches    id, user_id, source(sms|share|csv), filename, status
P5  import_rows       id, batch_id, user_id, raw_text, parsed_amount_paise, parsed_date,
                      parsed_merchant_raw, direction(debit|credit), suggested_category_id,
                      suggested_tags JSON, confidence, dedupe_hash, status, expense_id NULL
P5  merchant_rules    id, user_id, pattern, category_id, tags JSON, hit_count
P5  devices           id, user_id, expo_push_token UNIQUE, platform, last_seen_at
P5  users += notify_morning (bool), notify_morning_time ('08:00'), notify_bills_days_before (1)
```

The natural-language entry is **stateless**: parse → drafts → `POST /expenses/bulk`. It has no staging table. SMS and CSV use `import_batches`, for dedupe and to resume a partial review.

---

## 4. Core definitions (updated for D1)

| Term | Definition |
|---|---|
| Cycle | `[start, end]` from `cycle_start_day` in the user's timezone. `days_left` includes today. |
| Unpaid committed | Recurring occurrences in **`[cycle_start, cycle_end]`** with no linked expense. This includes **overdue** ones (rent due on the 5th, not yet marked paid on the 10th), each flagged `overdue`. Leaving them out would overstate Safe to Spend. |
| **Safe to Spend Today** | `(budget − spent_before_today − unpaid_committed − bills_paid_today) / days_left`, and `left today = allowance − (spent_today − bills_paid_today)`. The allowance stays fixed for the whole day. A bill paid *today* stays counted as reserved until midnight, so marking rent paid doesn't change today's numbers. If the budget can't cover spending plus bills, the allowance is ₹0 and a deficit warning is shown. |
| Savings warning | If income exists: `income_in_cycle − budget < Σ monthly_contribution` of active goals → warning card |
| Runway | First day the projected cumulative spend crosses `budget`. **Phase 2:** run-rate = average daily variable spend over the cycle's complete days, plus bills on their due dates. It is labelled "Rough estimate" and hidden on the first day of a cycle. **Phase 3:** P50 of the tiered forecast. |
| Average daily spend | Variable spending only (no bills, no one-offs) over the complete days of the current cycle. |
| Cycle comparison | This cycle up to today vs the previous cycle up to the **same day of the cycle**, cut off at the previous cycle's last day (so a short February works). |
| Overrun probability | `P(projected cycle total > budget)`, from Tier 1 up |
| Simulator "fits" | Buying at date `d` keeps every cycle in the 90-day projection with `income − spend ≥ savings contributions`. With no income set, the rule falls back to `spend ≤ budget`. |

§4 (forecasting tiers, models, backtest, Monte Carlo, simulator, synthetic generator) from v1 is unchanged and approved. It is now **Phase 3/4** below and lives in [FORECASTING.md](FORECASTING.md), already updated for D1.

**Added from the master prompt (Phase 3)**
- **Category forecasts:** the same tier machinery per category series. Shown only for categories at Tier ≥ 1.
- **Anomaly detection:** robust z-score (median/MAD) per category on transaction amount and on daily category totals, flagged at |z| > 3.5. Each flag explains itself, for example "₹2,400 at Croma is 13× your typical Shopping spend (median ₹180)". scikit-learn's IsolationForest is evaluated offline on synthetic data with planted anomalies. It is only shipped if it beats MAD on precision and recall in `EVALUATION.md`.
- **Optional LLM rephrasing (Phase 5):** the input is the insight's `facts` JSON. The output is rejected if it contains any number not present in `facts`, and the template text is used instead.

---

## 5. Screens → API

**Bottom tabs:** Home · Transactions · Insights · Simulator · More. A floating **+** button sits above the tab bar on every tab.

| Route (Expo Router) | Screen | Calls | Phase |
|---|---|---|---|
| `(auth)/login`, `(auth)/register` | Sign in / up | `POST /auth/login`, `/auth/register` | 2* |
| `onboarding` | Budget, cycle day, income, first bills | `PATCH /me`, `PUT /budget-plans`, `POST /income-sources`, `POST /recurring-expenses` | 2* |
| `lock` | Biometric unlock | — (local) | 5 |
| `(tabs)/index` **Home** | Safe to Spend, left today, budget ring, runway, unpaid bills, savings warning, top categories | `GET /dashboard` (one call; includes overdue and upcoming bills), `POST /recurring-expenses/{id}/mark-paid` | 2 (runway range, overrun % in 3) |
| `(tabs)/transactions` | Day/week/month grouped list, search, filter sheet, swipe to delete, CSV export | `GET /expenses?…&cursor`, `DELETE /expenses/{id}`, `GET /expenses/export.csv` | 2* |
| `expense/new` (modal) | Quick add: amount keypad → category chip **saves** (≤ 3 taps); "more" reveals date, note, merchant, tags, kind; NL text box | `POST /expenses`, `GET /merchants?q=`, `GET /tags` · NL: `POST /parse/natural` → `POST /expenses/bulk` | 2* / NL 5 |
| `expense/[id]` | Edit / delete | `GET/PATCH/DELETE /expenses/{id}` | 2* |
| `(tabs)/insights` | Segments: **Overview** (by category, previous-month comparison, daily/weekly/monthly history) · **Forecast** (tier badge, fan chart, overrun %, runway range, category forecasts) · **Insights** (cards with Why?) · **Heatmap** | `GET /analytics/totals?granularity=day\|week\|month\|cycle`, `GET /analytics/categories?cycle_offset=`, `GET /analytics/compare`, `GET /forecast/current`, `GET /forecast/categories`, `GET /insights`, `GET /analytics/heatmap` | 2 / 3 / 5 |
| `insight/[id]` | Why? source transactions, counterfactual replay | `GET /insights/{id}/sources`, `POST /insights/{id}/replay` | 3 |
| `(tabs)/simulator` | Price + category → before/after cards, days of food, earliest fit date, "Add to wishlist instead" | `POST /simulate/purchase`, `POST /wishlist` | 4 |
| `(tabs)/more` | Menu | — | 2 |
| `more/budget` | Monthly budget + category limits | `GET /budget-plans/current`, `PUT /budget-plans`, `GET /categories` | 2* |
| `more/savings-goals` | Goals, progress, savings warning | `GET/POST/PATCH/DELETE /savings-goals` | 2* |
| `more/recurring` | Bills & subscriptions, mark paid | `GET/POST/PATCH/DELETE /recurring-expenses`, `POST /recurring-expenses/{id}/mark-paid` | 2* |
| `more/income` | Income sources | `GET/POST/PATCH/DELETE /income-sources` | 2* |
| `more/categories` | Custom categories | `GET/POST/PATCH/DELETE /categories` | 2* |
| `more/wishlist` | Cooling-off list, countdowns, total saved | `GET /wishlist`, `POST /wishlist/{id}/decision`, `GET /wishlist/summary` | 5 |
| `more/leaderboard` | Model Leaderboard: MAE, bias, coverage, windows, selected model + reason | `GET /forecast/leaderboard` (no POST needed: the cache recomputes when the history changes) | 3 |
| `more/import` → `import/[batchId]` | Paste SMS / pick CSV → review parsed rows → confirm | `POST /imports/sms`, `POST /imports/csv`, `GET /imports/{id}`, `PATCH …/rows/{row}`, `POST …/confirm` | 5 |
| `more/settings` | Profile, cycle day, theme, notifications, biometric lock, sign out | `GET/PATCH /me`, `POST /me/delete` (account deletion, required by Play Store), `POST /devices`, `POST /auth/logout` | 2 / 5 |

\* The **API** for these exists in Phase 1. The **screen** is built in Phase 2, once mobile work starts.

---

## 6. Component list (`mobile/src/components`)

| Group | Components |
|---|---|
| Primitives | `Screen` (safe area + pull-to-refresh), `Card`, `Button` (min 48 dp), `IconButton`, `Chip`, `Sheet` (bottom sheet), `Skeleton`, `EmptyState`, `ErrorState`, `Toast` (with Undo), `SegmentedControl` |
| Money & data | `Amount` (₹, Indian grouping, paise → rupees), `DeltaPill` (+12% vs last month), `TierBadge` (text from server), `ProbabilityPill`, `SyntheticDataBanner`, `WarningBanner` |
| Home | `SafeToSpendCard`, `LeftTodayBar`, `BudgetRing`, `RunwayCard`, `UnpaidBillsList`, `CategoryLimitRow` |
| Transactions | `TransactionRow` (swipeable), `TransactionSectionList` (FlashList, grouped by day/week/month), `FilterSheet`, `SearchBar`, `ExportButton` |
| Entry | `FloatingAddButton`, `QuickAddSheet`, `AmountKeypad`, `CategoryChipGrid` (recent first), `TagInput`, `MerchantAutocomplete`, `NaturalLanguageInput`, `DraftEntryList` (confirm parsed rows) |
| Charts | `FanChart` (victory-native: P10–P90 band + P50 line + budget line), `CategoryBarChart`, `TrendLineChart`, `ComparisonBars`, `SpendHeatmap` (custom 7×24 Skia grid; phone-width cells ≈ 12 dp, tap a cell for its total) |
| Intelligence | `InsightCard`, `WhyButton` → `SourceTransactionsSheet`, `CounterfactualResult`, `LeaderboardTable`, `ModelErrorBar` |
| Simulator / goals | `SimulatorForm`, `ImpactCompare` (before/after), `EarliestFitCard`, `SavingsGoalCard`, `WishlistItemCard` (48h countdown) |
| System | `BiometricGate`, `NotificationPermissionPrompt` |

**Charts library:** `victory-native` (Skia, runs in Expo Go). Its `Area` with `y0` draws the P10–P90 band directly; gifted-charts can't do bands cleanly. The heatmap is a custom Skia grid, because neither library has one.

**Theme:** dark by default with a light option. Tokens live in `theme/tokens.ts` and are mapped into NativeWind.

**One-handed use**
- Primary actions sit in the bottom 40% of the screen.
- Touch targets are at least 48 dp.
- Category chip order follows the user's own frequency.

**Notifications**
- **Bill due** and **wishlist 48h** reminders are **local** notifications, scheduled on the device from known dates. They work in Expo Go and are re-synced on app open.
- The **morning Safe to Spend** message is a **server push** (Render cron → `jobs/morning_push` → Expo Push API) and needs the development build.

---

## 7. Phases (from the master prompt)

| Phase | Backend | Mobile | Exit criteria |
|---|---|---|---|
| **1 Foundation** ✅ | Scaffold, config, Alembic migration, auth (register, login, refresh rotation, logout), `/me` + account deletion, categories, expenses (CRUD, filters, search, cursor pagination, tags, merchants, bulk, CSV export), income, recurring (+ upcoming, mark-paid), budget plans + category limits, savings goals, `GET /cycles/current` | — | `pytest` green: domain unit tests (cycle clamping, leap years, IST day boundaries, recurrences) + API tests (auth, isolation between users, validation, idempotent mark-paid); `alembic upgrade head` on a fresh DB matches the models |
| **2 Dashboard** | `domain/ledger` (safe-to-spend, run-rate runway, savings warning), `/dashboard`, `/analytics/totals`, `/analytics/categories`, `/analytics/compare`, synthetic generator + `/demo/seed` | Expo app: auth, onboarding, tabs, Home, Transactions, Quick Add, More → budget, goals, recurring, income, categories, settings | Demo user seeded → Home and Transactions usable on the phone |
| **3 Intelligence** | Forecasting tiers, backtest, leaderboard, Monte Carlo, category forecasts, anomalies, insights + sources, recommendations + counterfactual, `EVALUATION.md` | Insights tab (Forecast, Insights, Why?), Leaderboard | Leakage test, tier boundary tests (13/14/59/60), coverage reported |
| **4 Simulator** | `domain/simulator`, `/simulate/purchase` | Simulator tab | Before/after reproducible with a fixed seed |
| **5 Smart** | NL parser, SMS/CSV import, wishlist, heatmap, devices + morning push, optional LLM rephrase | NL entry, import review, wishlist, heatmap, notifications, biometric lock, share intent (dev build) | Parser test corpus ≥ 50 real-format SMS samples |
| **6 Test & deploy** | Postgres CI run, rate limiting on auth, Render deploy | EAS APK | APK installed against the deployed API |

**MVP** = Phases 1–4.

### Progress checklist

- [x] **1 Foundation:** backend, 119 tests (`84d772f`)
- [x] **2A Synthetic data generator:** student and young professional profiles; seeded; `is_synthetic` flags; seed/wipe API and CLI (`f592285`)
- [x] **2B Dashboard and analytics API:** `/dashboard`, `/analytics/{totals,categories,compare}`; 172 tests in total (`4d5247b`)
- [x] **2C Expo app (code complete; on-device test pending):** auth, onboarding, Home, Transactions, Quick Add, edit, Budget & limits, Savings goals, Bills, Settings, Insights (cycle-vs-cycle chart). Checks: tsc, lint, 35 jest tests, expo-doctor 20/20, the Android bundle builds and Metro serves it (`9c45577`)
  - [ ] Your Expo Go test on an Android phone (script in `mobile/README.md` → *What to try*). Results not yet received.
  - [x] Review fixes: tsc under TypeScript 6 (`db60046`); Midnight Mint theme and Home restyle, 73 jest tests (`04adb08`); 60-second demo script in VIVA_NOTES
- [x] **3 Intelligence** (3A–3D)
  - [x] **3A Tiers, models, rolling backtest, leaderboard API:** `GET /forecast/current`, `GET /forecast/leaderboard`, `backtest_runs` cache (migration 0003), `evaluate-forecasts` CLI and `docs/EVALUATION.md`
  - [x] **3B Bootstrap P10/P50/P90, overrun probability, runway date, coverage on the leaderboard:** `range` in `GET /forecast/current`, `coverage` per model; measured P10–P90 coverage 68–73% (target 80%, see EVALUATION.md); 257 backend tests, 98% coverage
  - [x] **3C Explainable insights with source transactions ("Why?") and anomaly detection:** `GET /insights`, dismiss/restore, unusual purchases and days (MAD, shop first), category over limit / on pace, trends vs the same day last cycle, counterfactual "what-ifs"; every sentence is checked against its `facts`; `evaluate-anomalies` CLI with IsolationForest comparison (F1 52–70% shipped vs 31% IsolationForest); 294 backend tests, 98% coverage
  - [x] **3D Insights screen:** segments Insights (cards, what-ifs, Why? sheet with the facts and source expenses, hide/restore) · Forecast (expected total, likely range, overrun chance, runway, fan chart, model leaderboard with error, skill and coverage) · Overview (cycle comparison, categories). 137 jest tests, tsc + lint clean, Android bundle builds; checked in headless Chrome in both themes. Heatmap stays in Phase 5
- [x] **4 Purchase simulator** (built before 3C/3D at the user's request; it needs only 3B):
  - [x] **API:** `POST /simulate/purchase`. Before/after safe-to-spend, budget, savings, overrun probability and runway (same seed), category limit, days of food, earliest date it fits within 90 days. Reproducible with a fixed seed (tested). 275 backend tests, 98% coverage (`dee00b4`)
  - [x] **Simulator tab:** price + quick chips, optional category, Today / In a week / Cycle end, verdict sticker (fits / tight / over budget), before → after rows, "when it fits" and "days of food" tiles. 128 jest tests, tsc + lint clean, expo-doctor 20/20, Android bundle builds; checked in headless Chrome in both themes
- [ ] 5 Smart features
  - [x] **5A Typed shorthand + SMS/CSV import:**
    - **API:** `POST /parse/natural`, `/imports/sms|csv`, review (`PATCH` rows), confirm. Duplicates are flagged; shop → category choices are learnt. The **SMS corpus has 62 real-format messages from ~25 banks, cards and wallets, all read correctly** (exit criterion ≥ 50). 392 backend tests, 98% coverage (`3642ac6`).
    - **App:** Quick Add "Type it" with editable drafts, More → Import (paste SMS / pick CSV) → review → import. 142 jest tests; tsc and lint clean; the Android bundle builds; checked in headless Chrome.
  - [x] **Branding (D22):** renamed to Savamore. Logo (coin with a sprout) + wordmark + tagline on Login, Register, the new onboarding welcome screen and a branded loading screen. "Developed by PPG" on Login as a compact footer pinned to the bottom (with a small @p.p.g07 link), and with the Instagram pill on Register; More → About Savamore (version, credit, "Message me on Instagram"). 144 jest tests; tsc and lint clean; Android bundle builds; checked in headless Chrome at 360 px (no errors, Instagram link opens).
  - [x] **5B Wishlist + reminders (D23):**
    - **API:** `/wishlist` (add, edit, buy after 48 h, drop, "still thinking", delete), with fit per item from the Simulator's rule and a "saved by waiting" summary. 411 backend tests, 98% coverage (`5f0c4ed`).
    - **App:** More → Wishlist (cooling bars, Buy it / Still thinking / Drop it, fit badges), "Add to wishlist instead" in the Simulator when the answer is tight or over budget, and Settings → Reminders (bills the day before at a chosen hour; wishlist when the wait ends). 157 jest tests; tsc and lint clean; expo-doctor 20/20; the full Android export builds; checked in headless Chrome.
  - [x] **My savings (D25):** a Home card opens a dedicated screen (total put in, this month and financial year, share by type with legend filter, protection, goals); More → My savings; "EMIs & insurance" keeps loans and policies. 170 jest tests; tsc and lint clean; the full Android export builds; checked in headless Chrome in light and dark.
  - [x] **5C Spending heatmap (D26):**
    - **API:** `/analytics/heatmap` and `/analytics/calendar`. On the demo data: "Afternoon (12 pm–5 pm) is when you spend most: 36% of the money. Your biggest day is Wednesday." 461 backend tests, 98% coverage (`51730f0`).
    - **App:** Insights → Heatmap with Days (calendar, tap a day, previous cycles) and Hours (grid, tap a square, 4/8/12 weeks, part of the day). 177 jest tests; tsc and lint clean; the full Android export builds; checked in headless Chrome in light and dark.
  - [x] **5D Lock, morning summary, push, AI rewording (D27):**
    - **Lock:** Settings → Security → App lock (`8f5c416`).
    - **Morning summary + push:** `/summary/morning`, `/devices`, `send-morning-push`; Settings → Reminders → Morning summary, scheduled on the phone (`2f2b694`, `897e582`).
    - **AI rewording:** `rephrase.py` with the fact check; Settings → Insights → Friendlier wording (AI) (`1d0fa45`, `102faf4`).
    - **Checks:** 495 backend tests, 98% coverage; 182 jest tests; tsc and lint clean; expo-doctor 20/20; the full Android export builds; checked in headless Chrome.
    - **Not yet tested for real:** server push and the push token need an installed build with an EAS project (Phase 6). AI rewording needs an Anthropic API key in `.env`; its tests use a fake client.
  - [x] **5E EMIs, health insurance and savings/investments (D24):**
    - **API:** bills gain EMI/insurance details; `GET /commitments` (EMIs left, left to pay, loan-free date; cover, renewals, yearly/monthly premium); `/savings-plans` with entries; regular savings join the income check. 446 backend tests, 98% coverage (`ba63a2f`).
    - **App:** More → EMIs, insurance & savings: an "Each month" summary and EMIs / Insurance / Savings tabs with add forms, "X of Y done" bars, "Mark saved", "Add money" and "Update value". EMI and premium reminders are named as such. 164 jest tests; tsc and lint clean; the full Android export builds; checked in headless Chrome.
- [ ] 6 Testing & deployment (including the PostgreSQL test run)
  - [x] **6A PostgreSQL test run + CI:** the whole suite runs on PostgreSQL 16 via `SPENDAHEAD_TEST_POSTGRES_URL` (one migrated template database, a fresh copy per test). 495 tests pass on both SQLite and Postgres, including the migration down/up round trip and the models-vs-migrations check. The psycopg driver was added for production. `.github/workflows/ci.yml` runs the backend on both databases plus the app's typecheck, lint and tests. Locally, Postgres comes from `pgserver` (no Docker).
  - [x] **6B Backend online: https://savamore-api.onrender.com** on Render (Docker, Singapore, free) + Neon Postgres (D29). `backend/Dockerfile` (migrations then uvicorn; non-root; one BLAS thread), `render.yaml`, `postgres://` URLs get the psycopg driver, pooled connections are pre-pinged, and the app waits up to 60 s for a sleeping server. Live end-to-end check (register → demo data → Home, forecast, leaderboard, insights, heatmap, morning summary → delete account): all 200. First forecast for new data ≈ 30 s on the free CPU slice, then cached (0.2–0.4 s for the other screens). Fixes found on the way: CI on Linux exposed a SARIMA backtest flaw (`977f896`); OpenBLAS starting a thread per host core crashed the free instance (`808f877`).
  - [ ] 6C Installable app. **iPhone: installed 8 Nov 2026** (free Apple ID, Release build pointing at the live API, expires after 7 days; renew with `npm run ios:install`). Bundle id `com.spendahead.app`; `app.config.js` drops the push entitlement when `SAVAMORE_FREE_APPLE_TEAM=1`; verified the bundle contains the Render URL and no LAN address. *Next: the user's week of real use, then the Android APK.*
