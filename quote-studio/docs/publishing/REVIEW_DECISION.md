# Review: the decision (after research and debate)

Debate files are `rdebate_A.md`, `rdebate_B.md` and `rdebate_C.md`, each with a critique round at the end. The majority view is taken where the three differ.

**Target height:**
- desktop: about 350 px of the 640 px between the stepper and the chat bar (today 1,150–1,450 px);
- phone (390 px): about 440 px.

## 1. Layout
- **No card frames, no h2, no intro block.**
- **Three group lines,** each with a small muted left label: BOX (design + size), BOARD, LOOK & ORDER.
  - Each takes at most 2 lines on desktop, separated by a hairline.
- **Values flow in each line with joining words.** Examples:
  - BOX: `Cube mailer · 11.5 × 11.5 × 12.5 cm inside · for 200 ml candle jars, 1 per box`
  - BOARD: `3-ply B · 150/120/150 GSM · white top`
  - LOOK & ORDER: `Full colour, printed outside · no finish · 500 boxes`
- **Opaque values get a short prefix** so they read on their own: "Inside", "GSM", "printed outside".

## 2. Tags
- The head line, once: `★ Recommended · tap any value to change`
- Our picks: `★ <2–3 word reason>` in small accent text right after the value, using `reasons.py`. Example: `3-ply B ★ for glass`.
- Our guesses at the brand's product or order: a muted `typical` after the value.
- The brand's own values: no tag.

## 3. How change works
- Every value is a button that calls the existing `ctx.go(level, focus)`. It has a hover and focus tint, a trailing `›`, and an aria-label ("Change board").
- All the Change buttons go.
- After the jump, the level the brand landed on shows a small "Back to review" pill.
- Chat edits keep working.

## 4. Price and Send
- **The price card goes:** no big price, tiles or card.
- **The left column ends with:**
  - `₹41.37 a box · ₹20,685 total · ₹7,417 die & plates · 15 days` (bold price)
  - `GST 5% extra · freight by pincode · Breakdown ›`. "Breakdown" opens the existing breakdown inline.
  - A full-width `[Send to <factory> →]`.
- **The sidebar on Review** keeps only its price, next to the 3D, with no Send button. There is one Send.

## 5. Optional details and notes
- One link: `+ Artwork, sample, date, pincode`.
  - It sits on the row with the totals or just above Send.
  - It opens the existing optional grid inline.
  - Values once set become values on the LOOK & ORDER line.
- Notes for the factory (unmet asks) add one line: `1 note for the factory: "<text>" · may change the price`.

## 6. Phone
- The groups wrap; each value is a 40 px tappable line box.
- The sticky bottom bar on Review becomes `₹41.37 a box [Send →]`, replacing "Next →", and the Send inside the review is hidden.
- Tapping the price opens the breakdown.
