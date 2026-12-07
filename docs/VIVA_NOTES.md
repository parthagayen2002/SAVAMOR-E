# Savamore — Viva Notes

Plain-language notes for the project viva, updated at the end of every phase.

Each feature has four parts:
- **What** it does
- **How** it works, in simple words
- **Why** this design was chosen
- **Q** a likely examiner question, with a short answer

---

## 60-second demo script

Before the viva: sign in to an account loaded with **Professional** demo data, re-seeded the same day so the current cycle has data (`uv run python -m app.cli seed-demo --email <you> --profile young_professional --months 6 --seed 1`; seed 1 gives an "on pace" card and an unusual purchase). Start on Home, in the light (Mint Pop) theme. Each line is roughly 8 seconds.

| # | Show | Say |
|---|---|---|
| 1 | **Home**: point at the hero number | "This is Safe to Spend Today: what's left of my monthly budget after unpaid bills, divided by the days left, so it's a real number for today, not a guess." |
| 2 | Tap **Why this amount?** | "Every number explains itself: budget, minus what I've spent, minus bills still due, divided by days left." |
| 3 | **Runway alert**, then an **overdue bill** → tap **Mark paid** | "At my current pace it tells me when the budget runs out, and overdue bills stay in red until I mark them paid." |
| 4 | **Budget bar** and the **three tiles** | "One bar shows where the month's budget went by category; the tiles give my daily average, bills due and savings goals." |
| 5 | Tap **+**, type `180`, tap **Food** | "Adding an expense takes two taps after the amount; Home updates instantly." |
| 6 | **Transactions**: search "swiggy", swipe a row left, tap **Undo** | "Search and filters find anything; deleting is a swipe, and Undo brings it back." |
| 7 | **Insights**: an insight card → tap **Why?** | "Insights are never vague: this one lists the exact purchases behind it and the only numbers it was allowed to use." |
| 8 | **Insights → Forecast**: the chart, then scroll to the leaderboard | "1,000 simulated months give a likely range and an 87% chance of going over. Nine models were tested on my own history; the best one is used, and it even shows how often its ranges were right." |
| 9 | **Simulator**: tap **₹15,000** | "Before I buy, it shows the before-and-after: safe amount, chance of going over, and the earliest date it fits without cutting savings." |
| 10 | **More → Settings**: switch Light/Dark, point at the **Demo data** badge | "All demo rows are labelled synthetic and can be wiped in one tap; no bank passwords are ever stored." |

If time is short, do 1, 2, 7, 8 and 9 only.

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

---

## Phase 2 — Demo data and dashboard

### 16. Synthetic (demo) data generator
- **What:** fills an account with 3–6 months of realistic but made-up spending for a *student* or a *young professional*.
- **How:** for every day, the generator rolls dice that are tilted by realistic patterns:
  - **Weekends cost more:** food delivery, cabs and outings happen more often on weekends.
  - **Payday:** spending jumps right after money arrives and fades over about 4 days. It tightens in the last 5 days before the next payday.
  - **Zero-spend days:** some days have no spending at all.
  - **Amounts:** each category has its own typical amount and spread. Most chai costs ₹20–50, a Swiggy order ₹150–600. Metro fares come from a fixed list (₹10/20/30…).
  - **Big one-offs:** a phone or flight tickets in some months.
  - **Diwali:** extra shopping in the run-up.
  - **Bills:** paid on the due date or a day or two late.
  - **Merchants:** real Indian names such as Swiggy, Zomato, Uber, Ola, Rapido, Metro, Amazon, Flipkart and Blinkit.
- **Why:** a forecasting app needs months of history to show anything, and nobody has that on day one. Real bank data would be private. Synthetic data lets us demo and test safely.
- **Q:** *How do you stop fake data being mistaken for real data?*
  **A:** Every generated row is flagged `is_synthetic`. The app shows a "Demo data" badge, demo data can only be loaded into an account with no real data, and one button deletes all of it without touching anything real.

### 17. "Deterministic with a seed"
- **What:** the same seed number always produces exactly the same data.
- **How:** all the "random" choices come from one random-number generator started from the seed. It's like shuffling a deck in exactly the same way each time.
- **Why:** a demo can be repeated exactly in front of examiners, and a test failure can be reproduced.
- **Q:** *Is the data still random then?*
  **A:** It's *pseudo-random*. It looks random and has realistic variety, but it's repeatable. Changing the seed gives a different, equally realistic history.

### 18. How we know the demo data is realistic enough
- **What:** automatic tests check the generated data's behaviour, not just its format.
- **How:** across many seeds, the tests check that:
  - Weekend spending averages more than 15% above weekdays for the young professional.
  - The two days after payday are clearly above mid-month, and month-end is below it.
  - Zero-spend days and one-off purchases actually occur.
  - A typical month lands within ±20% of the profile's budget.
- **Why:** if a later change broke the patterns, the demo would quietly become unrealistic. The tests catch that.
- **Q:** *Where do the numbers come from?*
  **A:** They're stated assumptions for a metro-city student or professional at 2026 prices, written down in one file (`profiles.py`). They aren't measured from real users, which is exactly why the data is always labelled synthetic.

### 19. Safe to Spend Today
- **What:** the big number on Home is how much you can spend today and still finish the cycle within budget. Below it, a smaller line shows "₹X left today".
- **How:** take the budget, subtract what you spent *before today*, and subtract the bills still to pay this cycle (including overdue ones). Divide by the days left, counting today. "Left today" is that allowance minus what you've spent today.
- **Why:** using spending *before today* keeps the allowance fixed all day, like a daily pocket-money amount, instead of shrinking every time you buy something.
- **Q:** *What happens if you pay your ₹18,000 rent today? Does the allowance jump?*
  **A:** No. A bill paid today stays counted as "reserved" until midnight. Paying it just moves money from "reserved" to "spent", so neither the allowance nor "left today" changes. A test checks exactly this.

### 20. Overdue bills
- **What:** a bill whose due date has passed this cycle and that hasn't been marked paid. It shows in red on Home with a "Mark paid" button.
- **Why:** the money is still owed. Ignoring it would make Safe to Spend look better than reality.
- **Q:** *What if the user already paid but forgot to tap "Mark paid"?*
  **A:** Safe to Spend is slightly too low until they tap it. That's the safer mistake: under-spending, not over-spending.

### 21. Runway: "at this pace, your budget runs out on…"
- **What:** a projected date when spending would pass the budget, or "₹X to spare".
- **How:** take what's been spent so far, then add the average daily spending for each remaining day and each unpaid bill on its due date. The runway date is the first day the running total goes over the budget.
- **Why:** it's a simple, explainable first version. Phase 3 replaces it with a tested forecast.
- **Q:** *Why isn't the runway shown on the first day of a cycle?*
  **A:** There's no complete day of spending yet, so there's no honest "pace" to project. Showing a number would be a guess presented as a fact.

### 22. Average daily spend counts only everyday spending
- **What:** the average uses *variable* spending only. Bills and one-off purchases are left out.
- **Why:** one ₹25,000 phone would make every day look like ₹800 of spending. Rent isn't "daily" spending either.
- **Q:** *Doesn't that hide spending?*
  **A:** No. The total spent and the remaining budget still include everything. Only the "typical day" figure excludes rare and fixed costs.

### 23. Fair month-to-month comparison
- **What:** "This month vs last month" compares the same number of days. On the 10th, we compare 1–10 of this month with 1–10 of last month.
- **How:** we count the day of the cycle (day 10) and cut the previous cycle at its own day 10. If the previous cycle was shorter (February), we stop at its last day.
- **Why:** comparing 10 days with a full month would always say "you're spending less", which is misleading.
- **Q:** *Why include a day-by-day running-total series?*
  **A:** The app draws both months as lines on one chart, so the user can see *when* they got ahead of or behind last month.

### 24. Analytics periods: day, week, month, cycle
- **What:** totals per day, ISO week (Monday–Sunday), calendar month or budget cycle, with empty periods shown as ₹0.
- **How:**
  - Every period is complete, so a week bucket always runs Monday to Sunday.
  - The period that contains today is marked *partial*.
  - Averages use only complete periods.
- **Why:** charts need a value for every period. A missing bar should mean ₹0, not "no data". Partial periods would drag averages down unfairly.
- **Q:** *Why "budget cycle" as well as "month"?*
  **A:** If a user's cycle starts on the 25th (payday), calendar months split each pay period in two. Cycle buckets match how they actually budget.

### 25. One time source for everything
- **What:** all "now" checks, including login token expiry, read one injectable clock.
- **Why:** an earlier version let the login library check token times against the real computer clock, while the app used the frozen test clock. The two disagreed, which broke tests that moved time forward. With one clock, behaviour is consistent and testable.
- **Q:** *Isn't turning off the library's time check a security risk?*
  **A:** No. We still check expiry ourselves, against the same clock as everything else. We only removed a duplicate check that used a different clock.

### 26. The mobile app's building blocks
- **What:** an Android app built with **Expo**, a toolkit on top of React Native that lets one TypeScript codebase run as a native app.
- **How:**
  - **Expo Router** turns each file in `src/app/` into a screen.
  - **NativeWind** lets us style with short class names like `bg-surface text-ink`.
  - **TanStack Query** fetches and caches server data, and refreshes it after changes.
  - **victory-native** draws charts.
- **Why:** it's fast to build, testable on a real phone through the Expo Go app without installing Android Studio, and it can still produce a real APK later.
- **Q:** *Is this a web page wrapped in an app?*
  **A:** No. React Native draws real Android views. Only the app's logic runs as JavaScript.

### 27. Where the login is kept on the phone
- **What:** the app stays signed in safely between launches.
- **How:**
  - The short-lived *access token* is kept only in memory.
  - The long-lived *refresh token* is kept in **expo-secure-store**, which encrypts it with the Android Keystore, the phone's hardware-backed key vault.
- **Why:** plain app storage (AsyncStorage) is unencrypted, and any rooted phone or backup could read it.
- **Q:** *What happens when the access token expires mid-use?*
  **A:** The server answers "token invalid". The app quietly swaps the refresh token for a new pair, then repeats the request once. The user never notices.

### 28. "Single-flight" token refresh
- **What:** if five requests fail at the same moment because the token expired, the app refreshes **once**, not five times.
- **How:** the first failure starts a refresh. The others wait for that same refresh to finish, then retry.
- **Why:** our server treats a reused refresh token as theft and signs out every session (feature 8). Five parallel refreshes would look exactly like theft and log the user out.
- **Q:** *How did you test it?*
  **A:** A unit test fires three requests with an expired token against a fake server and checks that the refresh endpoint is called exactly once and all three requests succeed.

### 29. Quick add in two taps
- **What:** tap **+**, type the amount, tap a category, and it's saved.
- **How:**
  - The amount box opens with the number keypad already up.
  - Categories are ordered by how often you use them, so the usual one sits under your thumb.
  - Tapping a category saves immediately. "Add details" reveals date, note, merchant, tags and type, and then a Save button is used instead.
- **Why:** logging must be faster than forgetting. If it takes 30 seconds, people stop doing it and the forecasts starve.
- **Q:** *What if they tap the wrong category?*
  **A:** The toast confirms what was saved. Tapping the row in Transactions opens it for editing.

### 30. Swipe to delete, with Undo
- **What:** swipe a transaction left to delete it. A toast offers **Undo** for 5 seconds.
- **How:** the delete happens on the server right away, as a soft delete (feature 10). Undo calls a *restore* endpoint that clears the "deleted at" mark.
- **Why:** the alternative, waiting 5 seconds before really deleting, loses the delete if the app closes. It also leaves the totals wrong during those seconds.
- **Q:** *Can Undo ever fail?*
  **A:** Only in one edge case: the expense was a bill payment, and the same bill was marked paid again before Undo. Restoring would then record the bill twice, so the server refuses and the app says so.

### 31. Cartoon theme: "Mint Pop" (light, default) and "Night Toon" (dark)
- **What:** a playful cartoon look that stays easy to use:
  - thick dark outlines and hard "sticker" shadows;
  - chunky rounded cards and buttons that visibly sink when pressed;
  - the rounded Fredoka font.
  Light (cream paper, mint, yellow, pink) is the default. Settings offers Light, Dark or System.
- **How:** every colour is a named token (`bg`, `surface`, `outline`, `ink`, `mint`…) in one file, and each theme sets those tokens differently. There are two mints: `mint` for bright fills, always with dark text on top, and `accent` for mint text that is readable on that background.
- **Why:** the cartoon style makes the app friendly for students, but money apps must stay readable. Outlines make every tappable thing obvious, and bright colours are only used *behind* dark text, never as thin text on cream.
- **Q:** *How do you know a cartoon palette is still accessible?*
  **A:** A unit test checks every colour pairing against the WCAG contrast rules in both themes: 7:1 for main text, 4.5:1 for small text, and 3:1 for outlines around coloured chart and picture fills. The build fails if a colour change breaks one.

### 32. Types shared between server and app
- **What:** the app's TypeScript types for every request and response are generated from the server's API description (OpenAPI).
- **Why:** if the server renames a field, the app stops compiling instead of crashing on someone's phone.
- **Q:** *What problem did you hit?*
  **A:** At first, fields with default values (like `warnings: []`) came out as "maybe missing" in responses, even though the server always sends them. A shared `OutModel` base on the server now marks those fields as always present in responses, while requests can still leave them out.

### 33. How the app was checked without a phone in the loop
- **What:**
  - Type-checking (`tsc`) and linting (`expo lint`).
  - 73 unit tests: money parsing and formatting, dates, the login-refresh logic, theme contrast and the budget-bar maths.
  - `expo-doctor` (20/20 checks).
  - A full Android bundle build.
  - Metro serving that bundle exactly as Expo Go would request it.
- **Why:** these catch wrong types, missing imports and broken configuration before anyone opens the app.
- **Q:** *So it's fully tested?*
  **A:** No. Those checks can't see layout or touch behaviour. The manual test on a real Android phone (the script in `mobile/README.md`) is the final step of Phase 2.

### 34. Home screen order
- **What:** top to bottom: greeting with the Demo data badge → Safe to Spend hero → runway warning (plus overdue bills) → one budget bar split by category → three tiles (daily average, bills due, goals) → recent expenses.
- **How:** the budget bar is one bar whose full width is the month's budget. Each category gets a coloured slice sized by what it spent, and the empty part is what's left. The five biggest categories get slices; the rest are merged into "Other". A legend lists exact amounts.
- **Why:** the most important question ("how much can I spend today?") is answered first, warnings come next, and details come last. Colour is never the only cue, because the legend repeats every amount in text.
- **Q:** *What happens to the bar if you overspend?*
  **A:** The bar becomes full, scaled to total spending instead of the budget, and a red line says how much you are over. A unit test covers this case.

---

## Phase 3 — Intelligence

### 35. Data tiers: what the app is allowed to claim
- **What:** how much the app says about the future depends on how much history it has.
  - Under 14 days: a "Rough estimate", which is just your average so far.
  - 14–59 days: a "Forecast" from the best simple model.
  - 60+ days: the best of nine models, including statistical ones.
- **How:** the server counts the days from your first everyday expense up to yesterday. It then sends the label and a list of *allowed badges* with every forecast. The app shows exactly that label and never makes up its own.
- **Why:** a model trained on 10 days is not "AI". Making the server decide the wording means no screen can overclaim by mistake.
- **Q:** *What happens on day 13 vs day 14?*
  **A:** Day 13 is tier 0, labelled "Rough estimate · based on 13 days · Forecast unlocks in 1 day". Day 14 is tier 1. Tests check the 13/14 and 59/60 boundaries.

### 36. What exactly is forecast
- **What:** the daily total of *everyday* (variable) spending. Bills and one-off purchases are left out of training.
- **How:** missing days count as ₹0. Today is excluded because it isn't over yet. The cycle projection is spent so far + unpaid bills + forecast everyday spending for the rest of the cycle. For today, only what is left of today's forecast is added.
- **Why:** rent is known in advance, so there is nothing to predict. A one-off laptop purchase would make every later day look expensive.
- **Q:** *Why not train on all spending?*
  **A:** One ₹60,000 phone would raise the predicted spending for weeks. Bills are already known exactly, so they're added on their due dates instead of being guessed.

### 37. The nine candidate models
- **What:** five simple ones and four statistical ones.
  - Simple: 28-day average (the *baseline*), 7- and 14-day averages, "same as last week", weekday average.
  - Statistical: exponential smoothing, Croston, Holt-Winters, SARIMA.
- **How, in one line each:**
  - Exponential smoothing: a weighted average where recent days count more.
  - Croston: predicts *how big* spending days are and *how often* they happen, separately. It's useful when many days are ₹0.
  - Holt-Winters: smoothing plus a learnt weekly pattern.
  - SARIMA: a classic time-series model with a weekly cycle. Its settings are chosen by AIC (a score that rewards fit but penalises extra parameters).
- **Why:** no single model is best for everyone. Simple averages are hard to beat on noisy personal spending, so they have to compete honestly.
- **Q:** *Why include such simple models?*
  **A:** As the yardstick. A complex model is only worth using if it beats the simple average on your own data.

### 38. Rolling-origin backtest (how models are compared)
- **What:** each model is tested on your own past, as if you had used the app back then.
- **How:**
  - Pick a past day (an *origin*) and train on everything before it.
  - Predict the next 7 days (tier 1) or 14 days (tier 2), and compare with what really happened.
  - Repeat for up to 30 origins, moving forward through time. Every model uses the same origins.
- **Why:** an ordinary random train/test split would let a model "see the future". Moving forward in time is the only fair test for forecasts.
- **Q:** *How do you prove there's no leakage?*
  **A:** A test changes all the data after an origin, multiplying it by 7 and adding a large amount. It checks that every model's forecast at that origin is unchanged.

### 39. Why the error of the *total*, not of each day
- **What:** models are ranked by the average error of the 7- or 14-day **total**, in rupees.
- **How:** for each origin, error = |predicted total − actual total|. These errors are averaged over the origins. Daily error and *bias* (on average, too high or too low) are shown as extra information.
- **Why:** the app asks "will I stay within budget?", which is about totals. On days with many zero values, a model that always says "₹0" can look good day by day yet be badly wrong over a week.
- **Q:** *Why are two models exactly tied on the leaderboard?*
  **A:** Over a whole week, "same as last week" adds up to exactly 7 × the 7-day average. Their totals are identical even though their daily shapes differ. A tie goes to the simpler model.

### 40. Choosing the model: honest tie-breaks
- **What:** the model with the lowest error wins, with two exceptions:
  - If the simple average is within 5% of the winner, the app uses the simple average and says so.
  - With fewer than 5 test origins, it doesn't trust the comparison and uses the simple average.
- **Why:** a 2% win can be luck. Simpler models are easier to explain and less fragile.
- **Q:** *So the fancy models might never be used?*
  **A:** They are used when they really win. On six months of the professional demo data, SARIMA beat the simple average by about 37% and was selected. On other users the simple average wins, and the leaderboard shows that openly.

### 41. Caching the backtest
- **What:** a backtest runs once and is reused until your history changes.
- **How:** the server stores the result with a *fingerprint* (a SHA-256 hash of every daily value). If the fingerprint matches, it reuses the stored result, which takes about 3 ms. Otherwise it recomputes, which takes about 2 s for 6 months of data. Today's spending isn't in the history, so it never invalidates the cache.
- **Why:** SARIMA is slow to fit 30 times, and recomputing on every screen open would waste battery and server time.
- **Q:** *When does it recompute?*
  **A:** Once a day, when yesterday joins the history. Also straight away if you edit or back-date a past expense.

### 42. Offline evaluation: the evidence (docs/EVALUATION.md)
- **What:** every model was backtested on 100 synthetic users: 50 students and 50 young professionals, each with 120 days of history.
- **How:** the production backtest code ran twice per user:
  - on the first 45 days only (tier 1, 7-day totals);
  - on all 120 days (tier 2, 14-day totals).
  The results are summarised per model. One command reproduces every number.
- **Result in one breath:**
  - With 45 days, nothing reliably beats the simple average. The app picked it for 26 of 50 students and 36 of 50 professionals.
  - With 120 days, SARIMA was best: about 6.5% (students) and 8.3% (professionals) better than the simple average, winning for 40 and 42 of 50 users.
  - Even the best forecast is still about 26–30% off the 14-day total.
- **Why it matters:** it shows the app doesn't pretend. Complex models are used only when they win, and the remaining error is why Phase 3B shows a range and not a promise.
- **Q:** *Isn't testing on your own synthetic data circular?*
  **A:** Partly, yes, and EVALUATION.md says so. The generator has the weekly and payday patterns that the seasonal models can learn, so real users will probably show smaller gains. The evaluation proves the pipeline is correct and leak-free. It doesn't prove real-world accuracy.

### 43. Pictures and animation
- **What:** every expense shows a picture that matches the shop: 🍵 tea stall, 🍛 dhaba, 📦 Amazon, 🛵 Swiggy, 🚇 metro, 🛺 auto, 🎬 movies. The screens move a little too:
  - The Safe to Spend number counts up.
  - Cards and rows slide in.
  - Bars grow from empty.
  - Tiles spring when tapped.
  - A small mood emoji floats on the hero: 😌 fine, 🫣 over today's amount, 🚨 over budget.
  - **Every tap responds** with the same feel. A quick, firm squish on press, then a bouncy "jelly" release. Buttons and tiles sink into their sticker shadow, the + button spins a quarter-turn, the new tab's pill pops and wiggles, a picked category's picture jumps, and chevrons swing open. Main taps give a light haptic tick on the phone.
- **How:** a list of about 40 rules matches the shop name ("chai", "dhaba", "amazon", "metro"…), then the note, then the category. Each match gives an emoji and a colour from the theme. The animations use Reanimated, which runs them on the phone's UI thread so they stay smooth.
- **Why emoji, not logos?** Company logos are trademarks. Emoji need no image files, look the same on every phone and on the web, and are instantly recognisable.
- **Q:** *Doesn't animation hurt accessibility?*
  **A:** Every animation follows the phone's "Reduce motion" setting: the number appears at once and nothing slides or bobs. Screen readers ignore the pictures and read the text instead.

## Phase 3B — Range and probability

### 44. The range, the overrun chance and the runway date (Monte Carlo)
- **What:** instead of one number, the forecast now says "most likely ₹41,100, low case ₹36,500, high case ₹47,600, about a 20% chance of going over budget, and if it happens, the earliest likely day is 26 Nov".
- **How:** the app replays the rest of the month 1,000 times.
  - Each future day copies a random real day from the user's last 8 weeks, with weekend days copied only from weekends.
  - Every replay is then scaled so that, on average, they agree with the chosen model's forecast. The model picks the centre, the user's own history gives the spread.
  - Spent so far and unpaid bills are added on their dates.
  - The low/middle/high case is the 10th/50th/90th percentile of the 1,000 totals. The overrun chance is the share of replays that end over budget. The runway date is the day the replays cross the budget.
- **Why:** a single number pretends to be certain. A range and a probability are honest about how noisy personal spending is.
- **Seeded:** the random numbers come from (user, today's date), so the numbers don't jump on every refresh, and the simulator (Phase 4) can reuse the exact same replays.
- **Q:** *Why not just show the model's confidence interval?*
  **A:** Only some of the nine models have one (SARIMA, smoothing), and they assume normal errors. Spending is never negative and has many ₹0 days. Resampling real days works the same for every model and keeps that shape.

### 45. Checking the range honestly (coverage)
- **What:** coverage asks: "when we said 8 in 10 outcomes fall in this range, did the real total land inside 8 times in 10?"
- **How:** inside the same rolling backtest, at every past origin the range is rebuilt from data *before* that origin only, and compared with what really happened. It is shown per model on the leaderboard.
- **Result:** 68–73% on the synthetic users, below the 80% target. The ranges are a bit too narrow, because the replays capture day-to-day noise but not the chance that the centre itself is off.
- **What we did about it:** the plan was a 7-day block bootstrap. It was measured and made things *worse* on short histories (56–60%), so it was not adopted. Instead each user sees their own measured coverage next to the range: "ranges like this held the real total 73% of the time".
- **Q:** *Isn't it bad that you missed your target?*
  **A:** Missing it and saying so is the point. The number is measured, reproducible and shown to the user. A model that claims 80% without checking is worse. The likely fix (widening by the model's own past errors) is written down as the next step.

## Phase 4 — Purchase simulator

### 46. "Can I afford it?"
- **What:** type a price (say ₹15,000 for a phone) and see, before you buy:
  - today's safe amount and the per-day amount, before → after;
  - the projected month total against the budget, and how much over it would go;
  - how much it would take from savings goals;
  - the chance of going over budget, before → after (20% → 100% in the demo);
  - the earliest date it fits ("1 Dec"), and the price in days of food ("62.6 days").
- **How:** the server takes the same numbers Home uses, adds the price, and reruns the 1,000-month simulation with the **same random numbers**. Nothing is saved.
- **Why the same random numbers?** If the "after" run used fresh randomness, the chance could move a few points just from luck. With the same simulated months, the only difference is the purchase. This is called *common random numbers*. It is also why the exit test can demand the exact same answer for the same question on the same day.
- **Q:** *Isn't telling someone "Over budget" financial advice?*
  **A:** No. The app reports what the numbers say ("This would take you about ₹11,550 over budget") and labels it an estimate. It never says buy or don't buy, and it never recommends investments.

### 47. "Earliest date it fits"
- **What:** the first date the purchase fits without cutting into savings goals (if income is set) or within the monthly budget (if not).
- **How:** the app projects the next 90 days cycle by cycle: income on pay days, bills on due dates, and the forecast for day-to-day spending. It then tries "buy this cycle", "buy next cycle" and so on. With income, money left over in one month carries into the next, like real life.
- **Why whole cycles?** Within one cycle the day you buy doesn't change that cycle's total, so the honest answer is "this cycle" or "from 1 Dec".
- **Q:** *What if even without the purchase the plan doesn't work?*
  **A:** Then the answer is "Already tight without it", not a misleading "never". The app separates "this purchase doesn't fit" from "your plan doesn't fit".

## Phase 3C — Insights and "Why?"

### 48. Insights you can check ("Why?")
- **What:** short findings about this cycle, for example:
  - "Unusual: ₹1,500 at Chai Point. 75× your usual Chai Point spend (usually ₹20)."
  - "Food is up ₹2,000 against the same day last cycle."
  - "Transport is on pace to pass its limit."

  Each one has a **Why?** that lists the exact expenses behind it, and the up-trends and limit warnings add a what-if ("At last cycle's pace you'd have ₹2,000 more left: about ₹95 a day").
- **How:** three checks run on your data every time you open the screen:
  1. unusual purchases and unusual days;
  2. categories over or on pace to pass their limit;
  3. categories up or down against the same day of last cycle.

  Each check fills a fixed sentence template from a small set of verified numbers, called `facts`.
- **Why templates:** the app never makes up a number. A checker scans every sentence and fails if it contains a number that isn't in its facts. Phase 5's optional AI rephrasing has to pass the same check, or the template text is used.
- **Q:** *Why not store the insights in the database?*
  **A:** Then they could go stale. If you delete the ₹1,500 purchase, the "unusual" card must vanish at once. Rebuilding takes about 20 ms. Only "dismissed" is stored, keyed by a stable id, so a dismissed card stays hidden.

### 49. Spotting unusual spending (robust z-score)
- **What:** a purchase is "unusual" when it is far above what you normally pay at that shop (or in that category, if the shop is new), at least 3× the usual amount and at least ₹100 more.
- **How:** the median and the MAD (median absolute deviation) of your earlier purchases give a "modified z-score". The flag goes up when it is above 3.5, the cut-off recommended by Iglewicz and Hoaglin.
- **Why median, not average:** one ₹5,000 order would drag an average up and hide the next one. The median ignores it.
- **Why the same shop first:** your Food category mixes ₹20 chai and ₹600 dinners, so against "Food" every dinner looks unusual. Against the same restaurant, it doesn't. This one change mattered more than any algorithm.
- **Q:** *Why not machine learning (IsolationForest)?*
  **A:** We tested it on 100 synthetic users with 500 planted fake purchases. It caught them, but raised 8–9 false alarms per user per month (F1 31%). Our simple method scored F1 52–70% with 2–4 false alarms, so the simpler, explainable method shipped. The numbers are in EVALUATION.md.

### 50. Trends and limits, fairly compared
- **Trends** compare the same number of days: day 10 of this cycle against day 10 of last cycle, never against a whole month. A trend needs at least day 5 of the cycle, a change of at least ₹500 and 25%, and at least 3 purchases, so one random purchase can't make a "trend".
- **On pace to pass a limit** extrapolates this cycle's daily average, only after 3 complete days and 3 purchases. It adds the what-if "staying within the limit leaves ₹X a day".
- **Q:** *Is "staying within the limit leaves ₹48 a day" advice?*
  **A:** It is arithmetic on the user's own limit: (limit − spent) ÷ days left. It says what the numbers allow, never what to buy or where to invest.

## Phase 3D — The Insights screen

### 51. Three views on one tab
- **What:** the Insights tab has three segments:
  - **Insights:** cards ("Food is on pace to pass its limit", "Unusual: ₹1,615 at Blinkit"), each with a what-if and a **Why?** button. You can hide a card with ✕ and bring hidden ones back.
  - **Forecast:** the expected total, the likely range, the chance of going over budget with the likely date, and a chart. The chart has a shaded band (low to high case), the likely line and the budget as a red line. Below it is the **leaderboard** of all nine models.
  - **Overview:** this cycle against the last, and spending by category.
- **How:** everything shown comes from the API. The badge text ("Forecast · best of 9 models", or "Rough estimate · based on 10 days") is decided by the server, so the app can never call a 10-day average "machine learning". With too little history, the range and chance are replaced by "unlocks in N days".
- **Why a leaderboard on a student's phone?** It is the honest proof behind the forecast: each model's real average error on your own past, how much better it is than a simple average, and how often its range was right ("Range held 63%").
- **Q:** *The range "held 63%" but is meant to be 80%. Isn't that a bug?*
  **A:** No, it's a measurement. Personal spending surprises more than any model expects, so the ranges are a bit narrow. The app shows the measured number instead of hiding it (see notes 44–45).

## Phase 5A — Typing and importing expenses

### 52. "Type it": several expenses in one line
- **What:** in Quick Add, switch to **Type it**, write `chai 20, auto 80 yesterday, lunch 150 at canteen`, and tap **Read it**. Three drafts appear, each with an amount, a date and a category. Fix anything, then **Save 3 expenses**.
- **How:** the text is split at commas. In each piece the app finds:
  1. money marked with ₹ or "rs";
  2. date words ("yesterday", "3 nov", "last friday");
  3. otherwise the last bare number (people write the price last: "2 samosa 30");
  4. "at <shop>".

  The rest becomes the description. The category comes from **your own earlier choices first**, then a keyword guess.
- **Why drafts first:** a parser can misread. Nothing is saved until you have seen it.
- **Q:** *Why not an AI model to read the text?*
  **A:** The rules are predictable, run offline, cost nothing and are fully tested. An AI could invent an amount; this can't. Phase 5D may add AI only to *reword* text, behind the number check.

### 53. Importing bank SMS without reading your inbox
- **What:** copy bank SMS from your messages app, paste them into **More → Import**, review and import.
- **How:** each message is read in pieces:
  - spent or received ("debited", "sent", "spent" vs "credited", "refund");
  - the amount (skipping "Avl Bal" and "Avl Lmt");
  - the date (05/11/26, 05Nov26, 2026-11-05, 05 Nov);
  - the shop ("To SWIGGY", "at MYNTRA", "UPI/P2M/…/UBER INDIA", "zepto.payu@hdfcbank" → Zepto);
  - the account's last digits and the bank reference.

  OTPs, offers, failed payments, bill reminders and money requests are recognised and left out.
- **Why no READ_SMS permission:** Google Play restricts it, and an expense app has no business reading every message (D7). You choose exactly what to share.
- **Evidence:** a corpus of **62 messages** in the real formats of about 25 banks, cards and wallets (HDFC, SBI, ICICI, Axis, Kotak, PNB, BoB, Canara, Paytm, OneCard and more), with made-up numbers. Every one is read correctly. The exit criterion was 50.
- **Q:** *What if a bank changes its format?*
  **A:** The parser doesn't match whole templates, so small changes still work. Anything it can't read is left empty and marked "Needs a look", never guessed. A new format is one more corpus test.

### 54. Duplicates and learning
- **Duplicates:** a row is flagged (not dropped) if:
  - the same bank reference was imported before;
  - the same message appears twice in one paste;
  - or you already typed in the same amount on the same day at the same shop.

  **Import anyway** overrides it.
- **Learning:** when you import or save "Swiggy" as Food, the app remembers it. Next time Swiggy is Food straight away ("Your usual"), even if you filed it somewhere unusual.
- **Bank statements (CSV):** columns are found by their names (date, narration, withdrawal/deposit or amount + Dr/Cr), and the shop is pulled out of codes like `UPI-SWIGGY-SWIGGY8@YBL-…`. Money in is left out.
- **Q:** *Why keep the imported rows in the database at all?*
  **A:** To resume a half-finished review, and to spot duplicates across imports by bank reference.

## Phase 5B — Wishlist and reminders

### 57. The 48-hour wishlist
- **What:** when you want something, put it on the wishlist instead of buying it straight away. It is locked for 48 hours with a countdown. Then you choose **Buy it**, **Still thinking** (+1 day) or **Drop it**.
- **How:** the server stores when the wait ends and refuses "buy" before then (it isn't only hidden in the app). Buying records a *one-off* expense, so a single big purchase doesn't make the daily forecast think you spend like that every day. Each item also shows **when its price fits**, worked out by exactly the same rule as the Simulator.
- **Why 48 hours:** impulse wants are strongest at the moment you see the thing and fade within a day or two (a "cooling-off period", the same idea as cooling-off rules for some purchases). A pause filters out impulses without forbidding anything.
- **"Saved by waiting":** the total of items you decided to drop. It's a plain fact from your list, not an estimate.
- **Q:** *Why not let the user skip the wait?*
  **A:** Then it's just a list. The wait is the feature. You can still buy anything outside the app, and you can drop an item any time.

### 58. "Add to wishlist instead" in the Simulator
- **What:** when "Can I afford it?" says **tight** or **over budget**, a button parks the purchase on the wishlist instead.
- **Why:** the moment you learn something doesn't fit is the moment you're most open to waiting. The button turns the warning into an action.
- **Q:** *Why doesn't it appear when it fits?*
  **A:** Nagging about affordable things teaches people to ignore the button.

### 59. Reminders without a server
- **What:** a reminder the day before each unpaid bill is due, at a time you pick, and one when a wishlist item's wait is over. Both are switched on in Settings → Reminders.
- **How:** the app works out the list (a pure, tested function) and asks the phone to schedule them as **local notifications**. Whenever bills or the wishlist change, the schedule is rebuilt. At most 40 are pending, and they're cleared when you sign out.
- **Why local:** it works in Expo Go and offline, and nothing about your money goes to Google's or Apple's push servers. A daily "morning summary" push needs a server and a development build, so it's Phase 5D.
- **Q:** *What if the bill is paid early?*
  **A:** Paid bills are skipped. The schedule is rebuilt as soon as the app sees the payment.

## Phase 5E — EMIs, insurance and savings

### 60. EMIs: what's left to pay
- **What:** add a loan's EMI (e.g. phone EMI ₹2,500 on the 5th, 6 left, 12 in total). The app shows "6 of 12 done · 6 EMIs left · ₹15,000 to pay · last on 5 May" and a "loan-free by" date.
- **How:** an EMI is a bill with a last date. EMIs left are the due dates from today to that date; left to pay = EMIs left × EMI. Because it is a bill, it is set aside before "safe to spend" (like rent) and gets the day-before reminder.
- **Why not "outstanding loan"?** That needs the interest rate and the bank's schedule. "EMIs left × EMI" is exactly what you will still pay, with no guessing.
- **Q:** *Does an EMI count against my spending budget?*
  **A:** Yes, like any bill: it's money you've promised to pay, so it's never shown as safe to spend.

### 61. Health insurance: cover and renewals
- **What:** list your policies with insurer, cover (sum insured) and premium. You see total cover, premiums per year and per month, and the next renewal date, with a reminder the day before.
- **How:** a policy is a yearly (or monthly) bill with a cover amount. "Per month" is the yearly premium ÷ 12, so you can see what it really costs each month.
- **Q:** *Does the app tell me if my cover is enough?*
  **A:** No. That would be financial advice. It only adds up what you entered.

### 62. Savings and investments: money put in
- **What:** SIP, mutual funds, stocks, LIC, FD, RD, PPF, NPS and gold. Add the plan, tick off each month's SIP with **Mark saved**, add one-off amounts, and optionally type today's value from your app or passbook. You see what you saved this month, this financial year (April–March, the year Indian tax uses) and in total.
- **How:** every rupee shown is something you recorded. A regular SIP also counts in the check "does income minus budget cover my savings?", together with savings goals.
- **Why no market prices or account linking:** live prices need a paid data feed, and linking demat or bank accounts would mean handling credentials, which the project forbids. Showing only your own entries keeps every number honest.
- **Q:** *Why are savings separate from spending?*
  **A:** The budget is a *spending* budget (D1). Putting ₹5,000 into a SIP isn't spending, so it never lowers "safe to spend". It's checked against your income instead.

### 63. "My savings": one place for everything saved
- **What:** a **My savings** card on Home opens a screen with: total put in (and this month, this financial year); a bar showing *where it is* (stocks, mutual funds & SIPs, LIC, FD & RD, PPF & NPS, gold); your protection (health/term insurance cover, life cover in LIC); and your savings goals. Tap a type to see only those plans.
- **How:** the app adds up the plans you recorded. Percentages use "largest remainder" rounding, so they always add to exactly 100%. Each type always has the same colour, whatever else you hold.
- **Why a Home card and not a tab:** the bottom bar already has five tabs. A card on Home is one tap away without crowding small phones (the user chose this).
- **Q:** *Is the total your net worth?*
  **A:** No. It's what you put in, as recorded. Where you typed a current value, that's shown separately and labelled as yours. There are no market prices and no account linking.

## Phase 5C — Spending heatmap

### 64. When do I spend? (the heatmap)
- **What:** Insights → **Heatmap**. **Days** colours each day of your cycle by how much you spent and counts your no-spend days. **Hours** is a grid of weekday × hour over the last 8 weeks. It says, for example, "Afternoon (12 pm–5 pm) is when you spend most: 36% of the money. Your biggest day is Wednesday." Tap any day or square for its exact amount.
- **How:** each expense is placed by its local time (IST). Bills are left out, because the biller decides when they're paid. Expenses saved with only a date are left out of the hour grid and counted separately, rather than given a made-up time.
- **Colours:** one colour (mint) in four strengths plus grey for "nothing". Each strength holds about a quarter of your spending days, so one big rent-sized day doesn't make every other day look empty. The legend gives the ₹ range of each strength, so colour is never the only clue.
- **Q:** *Why quartiles instead of "fraction of the biggest day"?*
  **A:** Spending is skewed. With fractions, one ₹10,000 day would make every ₹200 day look the same pale colour. Quartiles keep everyday differences visible.

## Phase 5D — Lock, morning summary, AI wording

### 65. App lock
- **What:** Settings → Security → **App lock**. Savamore then asks for your fingerprint, face or phone PIN when it opens, and again if you come back after more than 30 seconds.
- **How:** the phone's own biometric check (expo-local-authentication). The app only learns "yes, it's you" or "no"; it never sees your fingerprint. Turning the lock off needs the same check, so someone holding your unlocked phone can't switch it off.
- **Why:** your login token is already in the phone's encrypted secure store; the lock protects the screen from someone who picks up your unlocked phone.
- **Q:** *What if the fingerprint sensor breaks?*
  **A:** The phone falls back to its PIN or pattern, and the lock screen has "Sign out instead"; you can sign back in with your password.

### 66. The morning summary, and why the amount never leaves your phone
- **What:** at a time you pick (6–10 am), a notification such as "☀️ ₹612 is safe to spend today. Rent (₹12,000) is due today."
- **How:** whenever the app is open, it asks the server what tomorrow morning will look like (the same calculation as Home, as at the start of that day) and schedules a notification on the phone. Each money change refreshes it.
- **Why local:** a push from a server travels through Google's or Apple's servers. Doing it on the phone keeps your amounts private and works in Expo Go. For installed builds there is also a server push, but it only says "☀️ Good morning, see what's safe to spend today" (no amounts), and only on days the phone didn't schedule its own.
- **Q:** *Isn't tomorrow's number a guess?*
  **A:** No: spending can only be added through the app, so when the app last closed it knew everything. If you add more, the scheduled message is updated.

### 67. AI wording that can't invent numbers
- **What:** an optional switch, "Friendlier wording (AI)", that rewords insights and the morning summary to sound more natural.
- **How:** the app's own template sentence and its facts (for example `{"safe": "₹612", "days_left": "12"}`) are sent to Claude, which must reply with just a title and a body. Before anything is shown, every number in the reply is checked against the facts. If any number isn't one of them (₹700 instead of ₹612, or "about 2 weeks"), or the reply is too long, refused, slow or fails, the original template is shown instead. Reworded cards say "Reworded by AI · numbers checked".
- **Why:** the project rule is that an AI may only rephrase verified facts and never produce numbers. The check makes that a guarantee, not a hope. It's off unless both the server and the user switch it on, because amounts and shop names are sent to Anthropic.
- **Q:** *How do you test it without paying for API calls?*
  **A:** The tests use a fake Claude client that returns good, invented-number, refused and failing replies, and check that only the good one gets through.

## Branding — Savamore

### 55. The name and the tagline
- **What:** the app is called **Savamore**, with the tagline **"Spend smart. Save more."** It appears under the logo on the login and register screens, the welcome screen and the loading screen.
- **Meaning:** spending smartly *today* (knowing your safe-to-spend amount, testing a purchase in the Simulator, catching unusual spending) is what leaves *more* to save at the end of the month. The name says the same thing: "save more".
- **The logo ("Rising S", D28):** the S of Savamore turns into an arrow going up (your savings grow), with a yellow coin peeking in from the corner, the same yellow as the Safe to Spend card. The wordmark is "sava" with "more" on a mint sticker. The app icon, splash screen and favicon are drawn from the same shapes, so they match everywhere.
- **How it's built:** every brand string (name, tagline, developer, Instagram handle and link) lives in one file, `mobile/src/constants/brand.ts`, so a change is one edit. Internal names such as the `SPENDAHEAD_*` settings were kept on purpose so existing setups keep working (D22).
- **Q:** *Doesn't "Save more" promise a result?*
  **A:** No. It's an encouragement, not a guarantee. The app never promises savings or predictions; it shows ranges and chances and explains them.

### 56. Contacting the developer
- **What:** **More → About Savamore** shows the logo, the version, "Developed by PPG", and a **Message me on Instagram · @p.p.g07** button. The login screen has a one-line footer, "Developed by PPG · @p.p.g07", always visible at the bottom; the register screen shows a small Instagram pill.
- **How:** the button opens `https://instagram.com/p.p.g07`. Android hands that link to the Instagram app if it's installed, otherwise to the browser. If nothing can open it, a message says "Couldn't open Instagram".
- **Why Instagram only:** it's where students already are, and it means no email address or contact form to store, so no extra personal data is collected.
- **Q:** *Does the app send any data to Instagram?*
  **A:** No. It only opens a link. Nothing about your spending leaves the app.

### 68. Tested on the real production database
- **What:** all 495 backend tests pass on **PostgreSQL 16**, the database the app uses once it's online, as well as on SQLite, the small file database used while building it.
- **How:** one setting (`SPENDAHEAD_TEST_POSTGRES_URL`) switches the whole test suite to Postgres. The migrations build one template database. Every test then gets its own fresh copy (`CREATE DATABASE … TEMPLATE`), so tests can't affect each other. The same tests also undo every migration and re-apply it, and check that the tables match the code exactly. GitHub Actions runs the suite on both databases on every push, plus the app's checks.
- **Why both:** SQLite and Postgres differ in small ways: time zones, how columns are changed, strictness about types. A bug that only shows on Postgres would only appear after going live. Running the same tests on both catches it first.
- **Q:** *Why not just use Postgres everywhere?*
  **A:** SQLite needs no server, so anyone can clone the project and run it in a minute. The code only uses features both databases share, and the tests prove it on both.

### 69. Putting the app online
- **What:** the API runs at **https://savamore-api.onrender.com** (Render, Singapore) with a Neon Postgres database. Both are on free plans. The phone app talks to it over HTTPS from anywhere.
- **How:** Render builds the backend's `Dockerfile` from the private GitHub repo on every push. At each start it brings the database schema up to date (`alembic upgrade head`) and then serves the API. Secrets live only in Render's settings: the login-signing key is generated by Render, and the database password is pasted from Neon. Nothing secret is in git; I scanned the history to be sure.
- **Two problems the move online exposed:**
  1. **A hidden forecasting bug.** GitHub's Linux test machines found that when the SARIMA model failed on a *later* day, it threw away its forecasts for *earlier* days too, so future data could change the past. A Mac never hit the numeric failure. Now a failure only affects its own day, and a test simulates it.
  2. **The free server crashed on the first forecast.** The maths library started one thread per core of the big host machine, while the free plan only gets a small slice of one core. Limiting it to one thread fixed it: about 30 s for a brand-new forecast, then fast.
- **Why free plans are fine here:** it's a personal app and a demo. The trade-offs are written down: the server sleeps after 15 minutes idle (the first request takes ~30–60 s and the app waits for it), and a new forecast takes ~30 s.
- **Q:** *How do you know it works online and not just on your laptop?*
  **A:** An end-to-end check runs against the live server: sign up, add demo data, then Home, forecast, leaderboard, insights, heatmap and morning summary, then delete the account. Every step returned success. CI also runs all 500 tests on SQLite and PostgreSQL on every push.

## Sign-in — recovery key, lock and account screens (D30)

### 70. Forgot password without email: the recovery key
- **What:** at sign-up the app shows a **recovery key** once, for example `K7QF-2MXD-9PLA`. "Forgot password?" on the login screen asks for your email, that key and a new password, and signs you in. You then get a fresh key, and the old one stops working. Settings → Recovery key makes a new one at any time (it asks for your password); accounts made before this feature get theirs there.
- **How:** the key is 12 random characters (60 bits) from an alphabet with no look-alike letters (no I, L, O or U). The server keeps only a bcrypt hash of it, like a password, so a copy of the database doesn't reveal it. Typing is forgiving: lower case, spaces, missing dashes, O for 0 and l for 1 all work. The phone keeps the key only in memory, never on disk, until you tap "I've saved it".
- **Why not an email code:** the free Render server blocks outgoing email (ports 25, 465 and 587), and the user chose not to have email codes. A recovery key needs no email service at all. It's the same idea as the backup codes GitHub and Google give you.
- **Q:** *What if I lose the key and forget the password?*
  **A:** The app can't let you back in, and the reset screen says so plainly: you can create a new account. That's the trade-off for not keeping any other way to reach you.

### 71. The wrong-try lock, and why it doesn't reveal who has an account
- **What:** after 5 wrong passwords for one email within 15 minutes, signing in with that email pauses: "Too many tries. Try again in 15 minutes". Recovery keys have a separate count, so a locked sign-in can still be recovered.
- **How:** each wrong try is stored as (email, kind, time) in `auth_failures`. The email is lower-cased and trimmed first, so " Alice@Example.COM " and "alice@example.com" share one count. The 6th try gets a 429 answer that says how long to wait. Tries refused during the lock aren't counted, so hammering can't stretch the lock. A correct password clears the count, and a recovery clears both counts.
- **Why unknown emails are counted too:** if only real accounts got locked, anyone could find out who uses the app by trying an email 6 times. Counting every email the same way makes the answers identical either way. Recovery works the same: a wrong key, an unknown email and an account without a key all get the same message, and the server runs a dummy hash check so even the time taken matches.
- **Q:** *Can someone lock me out on purpose?*
  **A:** For up to 15 minutes at a time, and only for password sign-in: your recovery key still works and clears the lock. Counting per email rather than per IP address means an attacker with many addresses still gets only 5 guesses per 15 minutes.

### 72. Change password, 👁 and delete my account
- **What:** Settings → **Change password**, **Recovery key** (says "Set up" or "Not set up") and **Delete my account**. Every password field has a 👁 button to check what you typed.
- **How:**
  - Changing the password signs out every other phone, but this one gets fresh tokens and stays signed in.
  - Deleting needs your password and asks "Delete your account?" first. The server deletes the account and everything in it in one go. The phone then just forgets its session, without calling the server again.
  - These password checks count towards the same wrong-try lock, so someone holding your unlocked phone can't use them to guess your password.
- **Why:** a real account system needs a way to change a leaked password and a way to leave. Deleting everything, not hiding it, respects your data.
- **Q:** *Why doesn't the app tell the server "sign out" after deleting?*
  **A:** There's nothing left to sign out of: the account, its sessions and this phone's push registration were deleted with it. Extra calls could only fail.

