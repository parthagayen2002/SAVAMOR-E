# Say it: add expenses by voice — design

Date: 21 Dec 2026 · Size: small change (short design) · Approach chosen by the user: 1

## Intent

Users don't always want to type. On the Add screen they should be able to tap a mic, say
"chai 20 rupees, 500 for uber", and get ₹20 under Food and ₹500 under Transport, checked and
saved with one tap.

## What exists today

- Add screen (`app/(app)/expense/new.tsx`): segments **Tap** (amount → category) and
  **Type it ✍️** (`features/expense/TypeItPanel.tsx`): free text → `POST /parse/natural` →
  editable drafts ("Check before saving") → `POST /expenses/bulk`.
- The parser (`backend/app/domain/parsing/natural.py`) already gets "chai 20 rupees" (Food, ₹20)
  and "500 for uber" (Transport, ₹500) right.
- Spoken-style text it gets wrong today: "chai twenty rupees" (no amount), "auto 80 and chai 20"
  (one item), "chai 20 auto 80" (one item; speech has no commas), "I spent 200 on lunch" (note
  "I lunch"), "chai 20 rupee" (note "chai rupee").

## Approaches considered

1. **Phone speech-to-text in the app + a smarter parser (chosen).** Free. Works where the
   browser offers speech recognition (Chrome on Android). On an iPhone home-screen app it may
   not: WebKit has said the API is not available to home-screen web apps, and newer reports show
   it breaking. There the button says to use the keyboard's mic.
2. Keyboard mic only + smarter parser: works the same everywhere, less code, less obvious.
3. Record audio and send it to a paid speech service: works everywhere, costs money per use.

Ruled out: letting the AI read the sentence. Rule D27: the AI never produces amounts.

## Design

**Screen.** A third segment: `Tap | Type it ✍️ | Say it 🎤` (a voice section, as asked). Say it
reuses the Type it panel with a big mic button above the text box:

1. Tap 🎤 → the browser asks for the microphone the first time → "Listening… say "chai 20,
   uber 500"". Words appear in the text box as they are heard.
2. It stops when the user stops talking, or taps the mic again. Then it reads the text
   automatically (same as tapping "Read it").
3. The drafts appear under "Check before saving"; the user fixes anything (the text box stays
   editable, for "fifteen" heard as "fifty") and taps **Save N expenses**. Nothing is saved
   without that tap.

**When speech isn't available** (no API, iPhone home-screen app, native build): Say it shows the
text box with a hint: "Tap the 🎤 on your keyboard and say what you spent." Errors are shown in
words: microphone blocked (how to allow it), nothing heard (try again), no internet.

**Language:** English (India), `en-IN`, so "rupees", "auto" and Indian shop names come out
right. A line under the mic says the phone's speech service turns the voice into text.

**Parser (server, helps typing too):**
- number words: "twenty", "two hundred fifty", "one thousand five hundred", "two lakh";
- "rupee" as well as "rupees"/"rs"/"bucks";
- "and" splits items only when the part before it already has an amount ("auto 80 and chai 20"
  splits; "bread and butter 60" stays one item);
- items said in one breath split after an amount when more words with another amount follow
  ("chai 20 auto 80" → two items);
- leading filler is dropped ("I spent", "I paid", "spent", "paid", "bought"), and "on"/"for"
  before the description ("200 on lunch" → "lunch").

## Non-goals

Keeping audio recordings; saving without the user's check; Hindi or Hinglish speech (later);
the AI reading sentences; native-build speech (the keyboard mic covers it).

## Left to the builder

The speech wrapper's shape (a `.web.ts` file beside a fallback, like `features/trips/confirm`),
the mic button's look within the app's existing components, and the exact split rules, as long
as the examples above hold and the parser's existing tests still pass.
