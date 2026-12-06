# Trip plan — design

Date: 2026-12-06 · Status: approved by the owner on 2026-12-06

## Why

The owner wants one place to keep track of a trip's money. When they buy a train ticket, a
hotel night or a meal on the trip, they add it to the trip and see at once how much of the
trip's budget is left. Their words: "track my trip expense", "very user friendly".

## What it is

A new **Trips** tab in the bottom bar. Each trip has its own budget and its own list of
expenses, grouped by day. Every expense has a kind with its own picture (🚆 for a train
ticket). The owner can also add their own kinds.

## Decided with the owner

- **Its own tab** in the bottom bar, not a row in More.
- **Trip spending stays separate.** Trip expenses are not normal expenses. They never appear in
  Transactions, Home, the monthly budget, the heatmap, the forecast, insights or the simulator.
  The trip's budget is the only budget they count against.
- **Built-in kinds, each with an emoji:** 🚆 Train, 🚌 Bus, ✈️ Flight, 🚕 Cab/Auto, 🛏 Hotel,
  🍽 Food, 🎟 Tickets & entry, 🛍 Shopping, ➕ Other.
- **Server storage**, like Wishlist: new tables and endpoints in the FastAPI backend, and the
  app reads them through TanStack Query. Trips survive a reinstall and follow the account.

## Proposed by me and not objected to (owner can still change)

- A trip has a **name**, **start and end dates** and a **budget**. **Destination** and
  **notes** are optional.
- **Custom kinds:** the owner can add a kind with a name and one emoji ("🏄 Surfing",
  "⛽ Petrol"). Custom kinds belong to the account and appear on every trip.
- Any trip and any trip expense can be **edited or deleted**.
- **A trip expense's day is the day the money was paid**, like every other expense in the
  app. It cannot be in the future. A ticket booked a month early is dated the day it was
  paid, so it lands under "Before the trip". One paid after the trip lands under "After the
  trip".
- The **Transactions** tab label becomes **Spends**, so six labels fit (about 65 px each on a
  390 px phone). Only the tab label changes; the screen keeps its title.

## Goals

1. Adding a trip expense takes no more than: open the trip, tap add, type the amount, tap a
   kind, save.
2. The trip page answers "how much is left?" at a glance, with "where did it go?" (by kind)
   and "what did I spend each day?" (by day) underneath.
3. It looks and behaves like the rest of the app: the same cards, chips, Art tiles, motion
   and empty and error states.

## Non-goals (not in this version)

- Splitting costs with friends, or tracking who paid.
- Other currencies.
- A sample trip in the demo data. "Remove demo data" does not touch trips.
- Bookings, itinerary, packing lists, photos of tickets.
- Turning imported bank SMS into trip expenses.
- A trip budget per day or per kind. The trip has one total budget.

## Anti-goals (a failure even if it works)

- Trip spending leaking into any monthly number: Home, budget, heatmap faces, forecast,
  insights, simulator, morning notification.
- Adding an expense needing a long form, or more steps than goal 1.
- Clipped tab labels, or a tab bar that looks cramped.

## Constraints

- Money is integer **paise** throughout, like the rest of the backend.
- Trip expense dates are plain local dates (YYYY-MM-DD) with no time, the same as the app's
  `local_date`.
- Every row belongs to a user. Another user's trip, expense or kind returns 404.
- The schema changes in a new Alembic migration, `0009`, after `0008_devices`.
- The OpenAPI types for the app are regenerated with `npm run gen:api`.
- `npm run check` (tsc, lint, jest) and the backend tests and ruff must pass.

## Approaches considered

1. **Server tables, like Wishlist (chosen).** New `trips`, `trip_expenses` and `trip_kinds`
   tables, a `/trips` router, and screens that use TanStack Query. It matches every other
   feature, keeps data on the account, and is tested the same way.
2. **Phone-only storage.** Quicker to build and works offline, but data is lost on reinstall
   or a new phone, and it is the only feature that would work this way. Rejected.
3. **Normal expenses with a trip label.** This would reuse the expense editor and rows. But
   every budget, heatmap, forecast and insight total would then have to skip trip expenses,
   and one missed spot would quietly mix them back into the month. Rejected, because it works
   against "keep it separate".

The owner handed me the choice of how to build it; approach 1 is my call.

## The design

### Data (backend)

- **trips:** id, user_id (cascade on user delete), name (≤ 60), destination (≤ 60, optional),
  start_date, end_date (≥ start_date), budget_paise (> 0), note (≤ 500, optional), timestamps.
- **trip_kinds** (custom kinds only): id, user_id, name (≤ 30), emoji (one emoji; ≤ 16 bytes
  stored, since emoji can be several code points), timestamps. A user's names are unique,
  ignoring case, and also must not match a built-in kind's name.
- **trip_expenses:** id, trip_id (cascade on trip delete), user_id, amount_paise (> 0), day
  (date, not after today in the user's timezone: the server refuses it as `future_date`, as
  expenses do), deleted_at (soft delete, so swipe-delete can be undone, decision D14), kind (a built-in key: `train`, `bus`, `flight`, `cab`, `hotel`, `food`, `tickets`,
  `shopping` or `other`), custom_kind_id (optional), note (≤ 100, optional), timestamps.
  When custom_kind_id is set, it wins over kind.
- **Deleting a custom kind** moves its expenses to ➕ Other, in the service layer, before the
  kind is removed.
- The built-in kinds live in code, not in the database. Their names and emoji are defined in
  one place, and the app reads them from the API.

### API

The builder may adjust the shape.

- `GET /trips`: every trip with spent_paise and left_paise, newest first.
- `POST /trips`, `PATCH /trips/{id}`, `DELETE /trips/{id}`.
- `GET /trips/{id}`: the trip, its totals, a by-kind breakdown (largest first), and its
  expenses grouped into sections. The sections are, in order: "Before the trip", "Day 1 · Mon
  12 Jan" … "Day N", then "After the trip". Each section has a total. Days of the trip with no
  expenses are left out.
- `POST /trips/{id}/expenses`, `PATCH /trips/{id}/expenses/{eid}`,
  `DELETE /trips/{id}/expenses/{eid}` (soft delete), and
  `POST /trips/{id}/expenses/{eid}/restore` (Undo).
- Every total, by-kind sum and day section skips soft-deleted expenses.
- `GET /trip-kinds` (built-in kinds plus the user's own), `POST /trip-kinds`,
  `DELETE /trip-kinds/{id}`.
- No existing endpoint changes, and no existing total reads the new tables.

### App

**Tab bar.** Six tabs: Home · Spends · Insights · Simulator · **Trips** · More. Trips uses
lucide's `Luggage` icon. The floating "Add expense" button is **hidden on the Trips tab**,
because there it would add a normal expense, which is confusing next to trips (my call).

**Trips tab.**
- The title "Trips" and a "New trip" button.
- Trips are grouped as **On now**, **Coming up** and **Past**.
- Each card shows the name, dates, the number of days, "₹5,400 of ₹8,000", a progress bar,
  and "₹2,600 left". It shows "₹600 over" in the warning tone when the trip is over budget.
- An empty state invites the owner to plan a first trip.

**Trip page** (stack screen).
- The header shows spent, left and budget, with the progress bar.
- While the trip is on, a line reads "About ₹520 a day for the 5 days left" (my call).
- A row of kind totals, largest first, each with its Art tile.
- Day sections, each with its total. Each expense row shows its Art tile, its note or the
  kind's name, and the amount. Tap a row to edit it. Swipe it to delete, like
  TransactionRow: the delete happens at once, and a toast offers Undo (D14).
- An "Add trip expense" button, and an edit-trip entry in the header.

**Add or edit a trip expense.**
- A big amount field.
- The kinds as tappable Art tiles: the 9 built-in kinds, then the owner's own, then
  "＋ Your own".
- The day defaults to **Today**. A "Yesterday" chip and a date picker cover any other
  day up to today, the same as the normal expense editor.
- An optional note, then Save.
- "＋ Your own" opens a small form with a name and an emoji. The new kind is selected once it
  is saved. A long press on a custom kind offers to delete it.

**New or edit trip.** Fields for name, destination, start date, end date, budget and notes.
In edit mode there is also "Delete trip", with a confirmation that names how many expenses
go with it.

## Tests

- Backend domain and API tests:
  - totals and by-kind amounts;
  - the day sections, including before and after the trip;
  - the 404s for another user's data;
  - deleting a custom kind moves its expenses to Other;
  - a guard test: adding trip expenses changes no dashboard, budget, heatmap or forecast
    number.
- App: jest tests for the pure helpers (trip status: on now, coming up or past; which
  section a day falls in; the "a day left" text).
- UI: the ui-consistency checks against the existing screens, and a run in the web build.

## Settled after the builder review (my calls)

- An expense's day is the day it was paid, never in the future, and it defaults to Today.
  The first draft also defaulted to the trip's first day, which contradicted this.
- Swipe-delete with Undo follows D14: soft delete plus a restore endpoint.

## Left to the builder

- Exact endpoint and schema names, file layout, and query keys.
- Whether day sections are built on the server (proposed) or in the app.
- The ordering inside a day. Newest-added first is the suggestion.
- The wording of empty and error states, following the app's existing strings.
- Motion details, within the app's existing `Reveal`, `Pop` and `PressableScale` pieces.
