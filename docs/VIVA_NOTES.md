# SpendAhead — Viva Notes

Plain-language notes for the project viva, updated at the end of every phase.

Each feature has four parts:
- **What** it does
- **How** it works, in simple words
- **Why** this design was chosen
- **Q** a likely examiner question, with a short answer

---

## Phase 1 — Backend foundation

### 1. Money stored as whole paise
- **What:** every amount is stored as a whole number of paise. ₹180.50 is stored as 18050.
- **How:** the app converts to rupees only when showing a number to the user or exporting a file.
- **Why:** computers store decimals like 0.1 inexactly (*floating-point* numbers). Adding many of them can drift by a paisa. Whole numbers never drift.
- **Q:** *Why not just use a decimal type?*
  **A:** Integers behave the same in SQLite, PostgreSQL, Python and the phone app. Every layer agrees without special decimal handling.

### 2. Budget cycles with a custom start day
- **What:** a "month" can start on any day, for example the 25th if that's payday.
- **How:** a cycle runs from the start day to the day before the next start day. If the start day doesn't exist in a month (the 31st in February), it moves to the last day of that month. This is called *clamping*.
- **Why:** students and employees think in "pay to pay", not calendar months.
- **Q:** *How do you know the cycles never overlap or leave gaps?*
  **A:** A test walks through every day from 2023 to 2029 for all 31 start days. It checks that each day falls in exactly one cycle and each cycle starts the day after the previous one ends.

### 3. Correct days in Indian time
- **What:** an expense at 11:30 pm IST on 31 October counts in October, even though the server clock (UTC) says 6 pm.
- **How:** times are stored in UTC, which is universal time. Each user has a timezone, Asia/Kolkata by default. Before grouping by day, we convert to the user's local time.
- **Why:** grouping by UTC would push late-night spending into the wrong day, and sometimes the wrong month.
- **Q:** *Why store UTC at all?*
  **A:** One unambiguous moment in time. Users can change timezone without their old data shifting.

### 4. Three kinds of expense
- **What:**
  - *Variable*: daily spending like food and auto rides.
  - *Committed*: bills like rent and subscriptions.
  - *One-off*: rare big purchases, like a phone.
- **How:** each expense has a `kind`. Paying a bill through "Mark paid" always creates a committed expense.
- **Why:** forecasting later learns only from variable spending. Rent is known in advance, so there's nothing to predict. A one-off laptop would make every future day look expensive.
- **Q:** *What if a user picks the wrong kind?*
  **A:** They can edit it. Only an expense linked to a bill is locked to "committed", so bill tracking stays consistent.

### 5. Recurring bills and "Mark paid"
- **What:** the user saves a bill once (rent ₹18,000 on the 5th) and the app knows every due date.
- **How:**
  - Due dates are calculated from the rule, not stored one by one.
  - "Mark paid" creates an expense linked to that exact due date.
  - The database refuses a second payment for the same date.
- **Why:** calculated dates can't go out of sync, and a double tap can't record rent twice.
- **Q:** *What is an overdue bill?*
  **A:** A due date earlier than today in the current cycle that isn't marked paid. It still counts as money you owe, so Safe to Spend doesn't look better than reality.

### 6. Spending budget vs savings goals (decision D1)
- **What:** the budget is how much you plan to *spend*. Savings goals are separate targets.
- **How:** if income is set and *income − budget* is less than the monthly savings contributions, the app shows a warning with the exact shortfall.
- **Why:** this matches how students think ("I'll spend ₹30,000 and save ₹5,000"), and it avoids subtracting savings twice.
- **Q:** *Why a warning and not a block?*
  **A:** The user stays in control. The app's job is to show the numbers clearly, not to forbid choices.

### 7. Budget history is versioned
- **What:** changing the budget affects the current and future cycles, never past ones.
- **How:** each budget has an "effective from" date. A cycle uses the most recent budget that started on or before the cycle's first day.
- **Why:** later features ("you overspent last month", counterfactual replays) need the budget as it was then.
- **Q:** *Can a user change last month's budget?*
  **A:** No. That would rewrite history and make past insights wrong.

### 8. Login security
- **What:** the user signs in once and stays signed in safely.
- **How:**
  - **Passwords are hashed with bcrypt.** A hash is a one-way scramble that can't be reversed. bcrypt is deliberately slow, so guessing is expensive.
  - **Access token:** a short pass valid for 15 minutes. It's a *JWT*, a signed token the server can check without a database lookup.
  - **Refresh token:** a long random string used to get a new access token. It works only once (*rotation*), and only its hash is stored.
  - **Theft detection:** if an old refresh token is reused, someone may have copied it, so every session for that user is signed out.
- **Why:** if a phone or network leaks a token, the damage is limited and detected.
- **Q:** *Why does login say "incorrect email or password" instead of "no such user"?*
  **A:** Saying which part was wrong lets attackers discover which emails have accounts. Both cases even take the same time to answer.

### 9. Users can never see each other's data
- **What:** every request only touches the signed-in user's rows.
- **How:** every database query filters by the user's id. Asking for someone else's item returns "not found", not "forbidden".
- **Why:** "forbidden" would confirm the item exists.
- **Q:** *How did you test this?*
  **A:** One test creates data as Alice, then tries every read, edit and delete as Bob, and checks that all of them fail.

### 10. Deleting an expense hides it (soft delete)
- **What:** deleted expenses disappear from the app but stay in the database with a "deleted at" time.
- **Why:** later, insights point to the exact transactions behind them (the "Why?" button). Those links must never break. It also makes "Undo" easy.
- **Q:** *Isn't keeping deleted data a privacy problem?*
  **A:** Deleting the *account* removes everything permanently. Soft delete applies only to single expenses.

### 11. Fast, stable scrolling through transactions
- **What:** the list loads 50 at a time as you scroll.
- **How:** each page remembers the last item it showed (its time and id) and asks for items older than that. This is *cursor pagination*.
- **Why:** with "page 2, page 3" style paging, adding a new expense while scrolling shifts everything, so items get skipped or repeated. A cursor doesn't shift.
- **Q:** *Why include the id in the cursor?*
  **A:** Two expenses can have exactly the same time. The id breaks the tie so none is skipped.

### 12. CSV export
- **What:** download your expenses as a spreadsheet file.
- **How:** amounts are written in rupees. A text cell that starts with `=`, `+`, `-` or `@` gets a `'` in front.
- **Why:** Excel runs such cells as formulas. A note like `=HYPERLINK(...)` could do something harmful, which is called *formula injection*.
- **Q:** *Why is there a strange character at the start of the file?*
  **A:** It's a BOM, a marker that tells Excel the file is UTF-8. Without it, Hindi notes and the ₹ sign show up as garbage.

### 13. One error format
- **What:** every error looks like `{"error": {"code": "...", "message": "..."}}`.
- **Why:** the app needs one way to read errors, and it uses the `code` to choose what to show.
- **Q:** *Why a code and not just the message?*
  **A:** Messages are for people and may change wording. Codes are for the program and stay stable.

### 14. How the backend is tested (119 tests)
- **What:** automatic tests for the date maths, every API endpoint, security, and isolation between users.
- **How:**
  - **Frozen clock:** the tests freeze "now" at 4 Nov 2026, 12:00 IST, so results never depend on the real date.
  - **Real migration:** each test gets a fresh database copied from one built by the actual migration script.
  - **Schema check:** one test confirms the migration and the code describe the same tables.
- **Why:** date bugs only appear on certain days, like month ends or leap years. A frozen clock makes them repeatable.
- **Q:** *What is a migration?*
  **A:** A versioned script that creates or changes database tables. The same steps can then be replayed on any database, such as the phone demo, a classmate's laptop or the server.

### 15. SQLite now, PostgreSQL later
- **What:** development uses SQLite, a database stored in a single file. The deployed server will use PostgreSQL.
- **How:** we only use features both support. Examples are text-based checks instead of PostgreSQL-only enum types, and tag tables instead of array columns.
- **Why:** there's nothing to install for development, and nothing to rewrite for deployment.
- **Q:** *Have you tested it on PostgreSQL?*
  **A:** The migration produces valid PostgreSQL SQL. A full test run on PostgreSQL is scheduled for Phase 6, because Docker isn't installed on the development machine.
