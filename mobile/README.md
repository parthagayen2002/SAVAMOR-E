# Savamore — mobile app

Expo SDK 58 · React Native 0.88 · TypeScript · Expo Router · NativeWind 4 · victory-native · TanStack Query.
The app uses a cartoon theme: **Mint Pop** (light, the default) and **Night Toon** (dark). Tokens live in `src/theme/tokens.ts`, and the font is Fredoka (`@expo-google-fonts/fredoka`). The theme is light by default; Dark and System are available in Settings.

## One-time setup (macOS)

```bash
# Expo SDK 58 needs Node 22+. Node 22 is already installed at ~/.local/node22.
# Add this to ~/.zshrc, then open a new terminal:
export PATH="$HOME/.local/node22/bin:$PATH"
node --version            # v22.x

cd ~/Desktop/spendure/mobile
npm install
cp .env.example .env      # then set your Mac's LAN IP (next section)
```

On your Android phone, install or update **Expo Go** from the Play Store. It must support SDK 58.

## Run on your phone (Expo Go over Wi-Fi)

The phone and the Mac must be on the **same Wi-Fi network**.

1. **Start the API** so the phone can reach it (terminal 1):
   ```bash
   cd ~/Desktop/spendure/backend
   uv run uvicorn app.main:create_app --factory --reload --host 0.0.0.0 --port 8000
   ```
   If macOS asks whether Python may accept incoming connections, choose **Allow**.
2. **Point the app at your Mac.** Find its IP with `ipconfig getifaddr en0` (for example `192.168.1.28`), then set it in `.env`:
   ```
   EXPO_PUBLIC_API_URL=http://192.168.1.28:8000
   ```
   You can also change the server address later on the sign-in screen. Tap the grey address under the buttons; no restart is needed.
3. **Start the app** (terminal 2):
   ```bash
   cd ~/Desktop/spendure/mobile
   npx expo start
   ```
   Open Expo Go and scan the QR code.

Check the connection: open `http://<your-mac-ip>:8000/health` in the phone's browser. It should show `{"status":"ok"}`.

## Run in a browser (laptop demos)

With the API and `npx expo start` running, open **http://localhost:8081** in Chrome.

- The API allows browser calls from the Expo dev server (port 8081) on this Mac or your Wi-Fi. This is outside production only, and the phone doesn't need it.
- On the web, your login is kept **in memory only** and never in browser storage. Reloading the page signs you out. Theme and server address are remembered.
- Charts load Skia's WebAssembly file from `public/canvaskit.wasm`, which `npm install` copies there automatically.

## Install on your iPhone (free Apple ID, lasts 7 days)

A real installed app (own icon, Face ID, works anywhere) without the paid Apple Developer account.
Apple lets a free account install for **7 days**; after that the app won't open until you reinstall
(about 2 minutes, data is safe on the server). The app talks to the online API
(`https://savamore-api.onrender.com`), so the Mac doesn't need to be on afterwards.

**One-time setup**
1. Install **Xcode** from the Mac App Store, open it once, accept the licence and let it install the
   iOS components. Then point the tools at it:
   `sudo xcode-select -s /Applications/Xcode.app/Contents/Developer`
2. Xcode → Settings → **Apple Accounts** → **+** → Apple ID → sign in with your normal Apple ID. It
   appears as "*Your Name* (Personal Team)".
3. CocoaPods (the macOS Ruby is too old for it): install Homebrew from https://brew.sh, then
   `brew install cocoapods`.
4. Connect the iPhone with a **data** cable straight into the Mac, unlock it and tap **Trust** (check it
   shows in Finder's sidebar). On the iPhone: Settings →
   Privacy & Security → **Developer Mode** → on → restart (the option appears once Xcode has seen
   the phone).

**Build and install** (repeat every 7 days)
```bash
cd ~/Desktop/spendure/mobile
npm run ios:install
```
`scripts/ios-free-install.sh` finds your Personal Team and the plugged-in iPhone, generates the iOS
project, builds it in Release mode pointing at `https://savamore-api.onrender.com`, and installs it.
- `SAVAMORE_FREE_APPLE_TEAM=1` (set by the script) leaves out push notifications, which free accounts
  can't sign (see `app.config.js`). Bill and wishlist reminders and the morning summary still work:
  the phone schedules them itself.
- A build takes about 10–15 minutes. The generated `ios/` folder isn't committed and is never edited
  by hand.
- If the Mac asks for "codesign" to use a key in your keychain: enter your Mac password →
  **Always Allow**.
- First launch only: iPhone Settings → General → **VPN & Device Management** → your Apple ID →
  **Trust**.

## Checks (run before committing)

```bash
npm run typecheck   # tsc --noEmit
npm run lint        # expo lint
npm test            # jest: money, dates, API client refresh logic
npm run check       # all three
npx expo-doctor     # dependency/config health
```

## API types

`src/api/schema.d.ts` is generated from the backend's OpenAPI schema. Regenerate it after any API change:

```bash
npm run gen:api     # needs uv on PATH (see backend/README.md)
```

## What to try (manual test script)

1. **Register.** The login screen shows the Savamore logo, tagline, and a one-line "Developed by PPG · @p.p.g07" footer at the bottom (tap the handle: Instagram or the browser opens). After registering, a welcome screen appears; tap **Let's set up**, then set a budget, cycle day, income and bills. The app starts empty: there is no demo data.
2. **Home** (top to bottom).
   - The mint hero is *Safe to spend today*, with "₹X left today" under it. Tap **Why this amount?** to see the sum behind it.
   - The runway alert is amber if your pace runs out before the cycle ends. Overdue bills show in red with **Mark paid**.
   - One budget bar split by category, with a legend of exact amounts.
   - Three tiles: daily average, bills due (opens Bills), goals (opens Goals).
   - Recent expenses. Pull down to refresh.
3. **Quick add.**
   - Tap **+**, type `180`, then tap **Food**. It saves and closes, and Home updates.
   - Tap **+** → **Type it**, write `chai 20, auto 80 yesterday, lunch 150 at canteen`, tap **Read it**, check the drafts, then **Save 3 expenses**.
   - Tap **+** → **Say it 🎤**, tap the mic and say "chai twenty rupees and five hundred for uber". Two drafts appear (₹20 Food, ₹500 Transport); tap **Save 2 expenses**. In a browser without speech (often an iPhone home-screen app) the tab asks you to use the keyboard's 🎤 instead.
4. **Transactions.**
   - Search for "swiggy" and try the filter chips.
   - Swipe a row left to delete it, then tap **Undo** on the toast.
   - Tap a row to edit it.
5. **Insights.**
   - **Insights:** tap **Why?** on a card: the sheet lists the numbers it used and the exact expenses. Tap ✕ to hide a card; "Show hidden" brings it back.
   - **Forecast:** expected total, likely range, chance of going over budget, the chart, then the model leaderboard.
   - **Overview:** this cycle against last, by category.
   - **Heatmap → Days:** tap a day to see what you spent; the arrows show earlier cycles. **Hours:** the darkest squares are when you spend most; tap one for its total.
6. **Simulator** ("Can I afford it?").
   - Tap **₹500**: a mint "Yes, it fits" card. Tap **₹15,000**: a pink "Over budget" card.
   - Pick **Food** and a price: if Food has a limit, a row shows how it would change.
   - Pick **In a week**: the money is set aside like a bill, so today's amount drops only a little.
   - Check twice: the same question on the same day gives the same answer. Nothing is saved.
   - Try a big price (₹60,000). When it says tight or over budget, **Add to wishlist instead** parks it for 48 hours.
7. **More → Import from SMS or statement.**
   - Copy two or three bank SMS from your messages app, paste them (blank line between), and tap **Read messages**.
   - OTPs and "money in" messages are left out. Fix any "Needs a look" row, then **Import**.
   - Paste the same SMS again: it comes back as a **Possible duplicate**.
   - **Photo of a bill** (web app only): tap **Take a photo** and photograph a shop or restaurant bill, or **Choose a photo** for one you already took. The first time, the phone downloads the reader (about 7 MB). The review shows one expense with the bill's total, shop and date; fix anything it misread, then **Import**. A bill with no readable total waits under "Needs a look" for an amount.
8. **More.**
   - **Budget & limits:** set a limit and watch Home's bars change.
   - **Savings goals:** add a goal.
   - **Settings:** switch to the dark theme, sign out.
   - **EMIs & insurance:** add an EMI (₹2,500, 6 left of 12): see "6 of 12 done" and what's left to pay. Add a health policy (₹5 L cover, ₹18,000 a year): see total cover and the next renewal. The EMI also appears under Bills and lowers safe-to-spend.
   - **My savings** (or the 🐷 card on Home): add a SIP, stocks, LIC and an FD. See the total, the "Where it is" bar (tap a type to filter), your cover and goals. **Add money** / **Mark saved** raise "This month".
   - **Wishlist:** add "Earbuds ₹2,499"; it shows a 48 h countdown and whether it fits. **Drop it** adds to "not spent". (Buying unlocks after 48 h.)
   - **Settings → Reminders:** switch on Bills and Wishlist and allow notifications. Bill reminders arrive the day before at the hour you pick. (Phone only, not in the browser.)
   - **Security → App lock:** turn it on (your phone asks for your fingerprint). Close the app, wait 30 seconds, reopen: it's locked. Unlock with your fingerprint.
   - **Reminders → Morning summary:** pick 7 AM. Tomorrow at 7 you get "☀️ ₹… is safe to spend today".
   - **About Savamore:** logo, version, credit; **Message me on Instagram** opens @p.p.g07.

## Troubleshooting

- **"Can't reach the server at …":**
  - Check the API is running with `--host 0.0.0.0`.
  - Check the phone and Mac are on the same Wi-Fi.
  - Check the address on the sign-in screen is right.
  - Some guest or campus networks block devices from reaching each other. Use a phone hotspot instead.
- **Expo Go says the project is incompatible:** update Expo Go. This project is on SDK 58.
- **Styles look missing after changing `tailwind.config.js`:** restart with `npx expo start -c` to clear the cache.
