# Snaplogo Quote Studio

Brands design a box in a chat and get instant prices. Factories set their rates once and approve auto-drafted quotes in one tap.

**One factory at a time.** The studio is meant to sit on a manufacturer's own site, serving that factory's clients, so a brief is scoped to one factory (`maker` on create, `maker_id` on PATCH). The demo has a factory picker in the header (`/brand/?maker=MK-NANDI` deep-links one). The chat, presets, box styles, prices and the brief all come from that factory's rate card. Families, designs and options the factory can't make are not shown. When the brand names a box the factory doesn't make (typed, or via "Don't see your box?"), the chat asks what the box is for straight away, before size and quantity, and recommends up to three boxes the factory does make, priced on a typical box for that purpose and shown in 3D. If the size or print is what doesn't fit, the same happens after the essentials card. A brand who taps a box type gets a "What it's for" row in the essentials card (still two steps to a price); if the box suits that purpose poorly (STYLE_FIT ≤ 1), better boxes are offered next to "Keep my …". Recommendations come from rules over the rate card, never the AI. The AI is used here only to read a purpose described in the brand's own words, and in that step it may set nothing but the purpose. The earlier multi-factory version (quotes from every factory side by side) is saved in `../quote-studio-v1-multi-factory/`.

- **Brand · Box studio** (`/brand/`, starts a blank brief on every page load; reopen one with `/brand/?brief=BR-XXXXXX`, deep-link a design with `?d=0427`): a visual flow in five steps on **one vertical page** (chosen after a research and debate round): every step the brand has reached stays open (nothing folds back), steps not reached yet stay folded to one row with our recommended summary (tap to open; skipping ahead opens the steps in between). Moving on opens the next step and scrolls to it once. The stepper stays pinned on top and the chat bar at the foot. Feedback needs no reading: the 3D and a price-change chip ("▲ ₹x") react first; a control the chat changed gets an outline and the old value struck through until seen; a step changed off-screen gets a dot on the stepper and "↓ Step" in the answer; the page scrolls only when the chat completes the open step or changes several steps. Asks the factory doesn't make get a plain answer ("Kaveri Litho Cartons doesn't make pillow boxes."); nothing is swapped in, the ask is logged for our demand data, and only text typed on Review becomes a note for the factory. Mixed asks apply what we have and name the rest ("✓ Hexagon gift box · – No ribbon here").
  - **Two paths.** Box type says "Not sure? Type what you pack ↓" and the bar is labelled "What are you packing?". A product we know (76 common Indian D2C products in `backend/usecases.json`, matched by `backend/usecases.py`; the AI only names the nearest one for products we don't list, tagged "Size estimated") switches the page to the **product path**: Your box → Look & order → Review. "Your box" (rows set by a second debate): "{Noun} size" in the brand's words, "Each box holds" (1 jar · Set of 2 · Set of 4; hidden where it barely moves the price, still read from their words), "Packed weight" bands (Under 2 kg · 2–7 · 7–15 · Heavier, matching the board steps; only where contents vary: hampers, kits, unlisted) and "Boxes to order", typical answers preselected and tagged. Up to 3 boxes this factory makes, priced, the first preselected ("★ Recommended", its why line under the name). Under the heading one summary line says the whole recommendation ("Cube mailer, 3-ply for glass, full colour for gifting."; if full colour doesn't fit the factory's sheet it ends "logo print (full colour won't fit)"). The box size carries "★ Recommended · fits 1 jar", the typical weight chip shows the sum ("≈ 430 g"). Facts the product entry assumed are stored as preset (tagged Typical); only what the brand said or tapped is theirs. "Board options" opens the board rows only (size, quantity and weight are asked above). Unlisted products: the AI estimates one item's size, weight and fragility (tagged "Estimated"); size chips show their cm and "My size" takes the brand's own. Answers in the brand's words are read ("4 candles in 200 ml jars per box", "500 boxes"). "Pick a box type instead" (or Undo) goes back and keeps the answers. Backend: `backend/level_product.py` (GET/POST/DELETE /api/briefs/<id>/product).
  - **L1 Box type**: the six families this factory makes (mailer, product carton, shipping carton, lid and base, sleeve and drawer, tray and display), drawn in our own style with "from ₹X". One tap gives a real price at a typical size. Not sure? The brand types what they pack ("candles in glass jars") and the studio picks the family and design.
  - **L2 Design**: the catalogue designs in that family (66 in all, coded to the FEFCO standard, drawings ours, `backend/designs.json`), ranked by fit to use, shape and packed weight, each priced. One tap chooses; "Details" opens a drawing you can turn.
  - **L3 Material and size**: one card of chips: size (product or box inside, cm/mm/in, saved on leaving the step), packed weight, ply, strength with the factory's GSM per layer, board colour, flute. The recommended chip reads "★ Recommended · <reason>" (2–3 words); every other option shows its price difference.
  - **L4 Look and order**: print look (with the brand's logo), colours, print sides, extras, insert, and a quantity slider over the price curve with the factory's MOQ.
  - **Review** (decided after a research and debate round, fits one screen: ≈310–360 px at 1360×900): no cards; three lines, BOX (design, product and count, use, size, weight), BOARD and LOOK & ORDER, each value with joining words and a short prefix ("11.5 × 11.5 × 12.5 cm inside", "150/120/150 GSM", "printed outside", "no finish"; `lines` and `phrase` in `GET /api/briefs/<id>/review`). The head says "★ Recommended · tap any value to change"; our picks carry "★ <reason>" after the value, our guesses "typical", photo values "from your photo", the brand's own values nothing. Every value is a button (trailing ›) to the step that changes it on this path (`where()` in `level_look.py`); that step shows a sticky "↓ Back to review" pill until the brand leaves it or returns. One "+ Artwork, sample, date, pincode" link opens the optional fields inline; set ones join the LOOK & ORDER line. Unmet asks are one line ("1 note for the factory: … · may change the price"). Then one totals line (price a box · total · die & plates · days), "GST 5% extra · freight by pincode · Breakdown ›" (opens the breakdown inline) and one full-width "Send to <factory> →". On a phone the sticky bar becomes "₹x a box [3D] [Send →]" (tap the price for the breakdown) and the in-page Send hides.
  - **Reasons**: every 2–3 word reason (step tags, Review, Spec tab, the product summary, the sidebar's "Our picks") comes from one place, `backend/reasons.py` (at most 3 words and 22 characters, else the bare tag; none for tautologies or the brand's own values). The long `why` sentences from `spec.suggest` are kept for the chat only. While the design is still our pick, changing an L2 filter moves it to the best match.
  - **Always there**: a "Your box" strip of earlier choices (tap to change; chips flash when the chat changes them), and one chat bar at the foot of every step (`POST /api/briefs/<id>/ask`, "/" focuses it). It is deliberately minimal (chosen after a research and debate round): the bar, then one answer line that the next answer replaces: "✓ changed · Undo", up to 3 closest options with their price effect ("Ways to save" for "cheaper"), or "sent to the factory as a note" (listed on Review). No header, hints, tiles, panel or thread; the answer clears when the brand changes a tile. The AI only picks from options the factory has and never prices; without a key, rules answer. Requests we can't meet are logged (`asks` table, console "Asked for, not shown") and go to the factory with the brief.
  - **Photos** (`backend/vision.py`, decided after a research and debate round): on Box type, Design and Your box a photo in the chat (up to 2) goes through one vision call (gpt-4.1-mini, 1280 px at high detail, about ₹0.11 a photo, 15 s timeout, usage logged) that names what it sees from our lists only: a product (one of `usecases.json`, or unlisted with a size class), a box (family, closest design, print look, finish, board colour, styles we don't make), a listing screenshot, a logo or nothing useful; the server drops any id or value not on our lists, and the model gives no confidence and no size from pixels. A product switches to Your box as if typed: product, count and fragility (glass, ceramic) come from the photo; the size only when a number printed in the photo ("200 ml" on a label, a listing, a ruler) names or sits near a preset, else it stays Typical; unlisted products are Estimated. Typed words beat the photo on the product and numbers; the photo wins on the box look (design pinned, card tagged "★ Recommended · like your photo"). A box with no product stays on the box path and asks "What goes in it?"; a style we don't make gets "We don't make rigid boxes. Closest: lid-and-base box." (logged as an ask). Two products ask "Which one is this box for?" (the tap reuses the reading, no second call). Answer line: "200 ml candle jars · 4 per box · from your photo · Undo · Change"; Your box tags the product, the read size and the summary ("From your photo: …"). Fields set from a photo have source `photo`: above our presets, below the brand's own answers. Without a key a photo gets "Photos need our AI, which is off here. Type what you ship." (it is still saved); on Material, Look and Review photos go to the general chat as before.
  - **Preview and price**: the right pane draws the chosen design at the real size, open or closed, with board colour, print colour and logo, and keeps the same view across steps. The price starts as a range (each assumed value priced at plausible alternatives with the factory's own rates) and narrows to the final price as the brand confirms design, size, quantity, print and board; from L3 on, one line names what the price still rests on ("Our picks: logo print · typical size · 3-ply E", largest price swing first, each a link). On Review the panel shows only the price.
- **Factory · Workspace** (`/maker/`): two rate views that autosave in the browser and publish to Snaplogo, with a live sample quote. **Factory & capability** (set once): profile, use cases served and product categories, plies 3/5/7/9, flutes, printing, finishes, sheet sizes, MOQ, which operations they run, the **box designs they make** (picked by family on a page of drawings, or a PDF upload Snaplogo maps), and the **dies they already hold** (a matching brief skips the die charge). **Quotation** (update when mill rates change): paper and board rates, any number of board grades with top liner / flute / inner liner GSM and BF and top paper, wastage per job (set-up sheets per operation plus a running % by process; or one flat %), operation, print and finishing rates, margin and terms. Quotes are ex-works (freight at actuals). Also: test-and-calibrate, and the quote-request inbox (bottom of the sidebar) to approve, adjust or decline; "Save this die" on confirmed quotes that paid for a new die.
- **Backend · Console** (`/console/`): every factory, brief and quote in the shared database, and whether the AI is connected.

## Run it

```
cd quote-studio
python3 backend/server.py          # or ./start.sh
```

Open http://localhost:8787. Python 3.10+ only; nothing to install.

To turn on the AI (free-text understanding and image reading):

```
cp .env.example .env               # then put your key after OPENAI_API_KEY=
```

Restart the server. The AI is called only when rules can't cope: an image is attached, the brand asks a question, or the rules found nothing in a message. Chips, forms, sizes, quantities, "yes"/"skip", the brand colour (read from the logo's pixels) and every price never use it. The console shows how many chat replies used AI. Without a key the chat runs fully on rules; a photo on its own gets "Photos need our AI, which is off here. Type what you ship."

Tests: `QS_QUIET=1 python3 -m unittest discover -s backend/tests -v`

## Settings, admin key and the brand link

**Settings** (environment, or `quote-studio/.env`):

- `HOST` (default `127.0.0.1`; `0.0.0.0` on Railway) and `PORT` (default `8787`).
- `DATA_DIR`: where the database and `uploads/` live (default `quote-studio/data`; `/data` on the Railway volume).
- `ADMIN_KEY`: guards every maker write and maker-only read, the console, the global asks list and the funnel. The server refuses to start on a public `HOST` without it. Unset on localhost, everything stays open as before.
- `FRAME_ANCESTORS`: who may put the brand studio in an iframe (default `'self' https://snaplogo.in https://www.snaplogo.in https://*.lovable.app https://*.lovableproject.com`). It is sent as `Content-Security-Policy: frame-ancestors …` on `/b/<slug>` and `/brand/`; the workspace and console allow only `'self'`. No `X-Frame-Options` is sent.
- `AI_CAP_VISITOR_DAY` (40), `AI_CAP_VISITOR_PHOTOS_DAY` (10), `AI_CAP_GLOBAL_DAY` (1500): daily AI calls (India time) per visitor, of which with photos, and for everyone. Over a cap the chat answers on rules only, a photo on its own gets "We've read a lot of photos today. Type what you ship and we'll carry on.", and an `ai_capped` event is logged. `0` switches a cap off. Counted in `ai_usage`.
- `REQUIRE_CONTACT=1`: Send needs a name and phone (off until the Phase 2 form ships). `SEED_ONLY_DEMO=1`: see below.
- `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_FALLBACK_MODEL`, `OPENAI_BASE_URL`: the AI (see above).

**Admin key.** Send it as the `X-Admin-Key` header (or `Authorization: Bearer …`, or `?key=` for a quick look). The factory workspace and the console ask for it once (`web/shared/admin.js`) and keep it in this browser's localStorage; opening `/maker/?key=…` saves it and removes it from the address bar. Brand routes (briefs, ask, product, board, look, review, catalog, designs, the factory list, events) stay public. `/api/health` is public but shows only `ok`, `llm` and `model` without the key.

**Brand link `/b/<slug>`.** Every factory has a `slug` (`kaveri` for `MK-KAVERI`; a new factory gets its name, numbered on a clash; change it with `slug` in `PUT /api/makers/<id>`). `/b/kaveri` serves the brand studio for that factory: the page is `web/brand/index.html` as it is, with `window.QS_LINK = {slug, maker, name, visitor, via, internal}` and `data-maker` / `data-maker-slug` on `<html>` added on the way out, and `?maker=MK-KAVERI` added to the address so the studio opens on that factory. (Hiding the factory picker comes with Phase 2.) It takes attribution in the query: `utm_source`, `utm_medium`, `utm_campaign`, `utm_term`, `utm_content`, `gclid`, `ref` or `referrer`, `landing` or `landing_path`, and `via` (who shared the link; default `b/<slug>`), and `internal=1` for our own testing. On the first visit it creates the visitor with that first touch, sets a `qs_vid` cookie (`SameSite=None; Secure; Partitioned` over HTTPS, so it also works in the snaplogo.in iframe) and logs `link_open`. Briefs created from that page get `maker_slug` and the visitor; later visits never overwrite the first touch. It works inside an iframe: nothing assumes the page is top-level.

**Fresh database.** A new `DATA_DIR` starts empty with only the demo factories. `SEED_ONLY_DEMO=1` does the same for an existing one: the old file is renamed `quote_studio.<time>.bak.db` (never deleted) and a new one is made; the new one remembers this, so restarts with the switch still on keep their data. Schema changes are numbered migrations in `db.init()` (`PRAGMA user_version`, now 2), all additive; the first upgrade marks every older brief `internal` so our testing stays out of the funnel.

**Ids.** Briefs, quotes, factories and uploads get 12 random hex characters (`BR-1A2B3C4D5E6F`); a new row never overwrites an existing id. Old 6-character ids keep working.

## Events and the funnel

**Tables** (migration 2): `visitors` (anonymous id, first-touch utm source/medium/campaign/term/content, gclid, referrer, landing path, via, device class, first and last seen, `internal`), `events` (id, visitor, session, brief, name, step, path, props JSON, ts, received, source client/server, `internal`), `contacts` (brief, name, phone as +91XXXXXXXXXX, created), `ai_usage`, `meta`. Briefs gained `visitor_id`, `session_id`, `maker_slug`, `step_reached` (furthest of L1, P/L2, L3, L4, review), `sent_at`, `internal`, `first_action_at` (the first real brand action; a brief made on page load and never touched stays null and is left out of "active"). Asks gained `latency_ms` and `cost_inr` (the model was already there).

**`POST /api/events`** (public, same origin, works with `sendBeacon`):

```
{"anon_id": "…", "session_id": "…", "internal": false, "attribution": {…optional first touch…},
 "events": [{"event_id": "uuid", "name": "step_view", "ts": 1764936000123, "brief_id": "BR-…",
             "step": "L2", "path": "box", "props": {…}}]}
```

Answers `204` with `X-Events-Accepted` / `X-Events-Dropped` headers. At most 100 events a batch and 256 KB a body; props over 2 KB are replaced by `{"_truncated": true}`; ids are 6–64 characters, and a repeated id is ignored (retries are safe). Names must be on the allowlist: `session_start` (its props are the first touch), `step_view`, `step_complete`, `path_switch`, `choice`, `ask_sent`, `ask_suggestion_tap`, `ask_undo`, `photo_upload`, `logo_upload`, `price_shown`, `cant_make`, `view`, `factory_switch`, `error`, `idle`, `active`, `page_hidden`, `send_click`, `contact_shown`. Ids may also come as `X-Anon-Id` and `X-Session-Id` headers on any API call (or the `qs_vid` cookie); `X-Internal: 1` or `internal: true` marks our own testing, and that sticks to the visitor. A `step_view` with a brief raises its `step_reached`.

**Server events** (the browser can't send these): `link_open`, `brief_created`, `ask` (level, engine, model, outcome, ms, ₹, photos, capped), `photo_read` (kind, ok, why, ms, ₹), `quote_sent` (factories, qty, unit and landed price, one-time, days, version, unmet count, contact captured), `contact_submitted`, `ai_capped`, `server_error` (endpoint, status, message; all 5xx, and 4xx on brief and ask routes).

**Send with a contact.** `POST /api/briefs/<id>/submit` takes an optional `{"contact": {"name": "…", "phone": "…"}}` (a 10-digit Indian mobile, with or without +91 or 0), stored in `contacts`; a bad one is a 400 naming the `field`.

**`GET /api/admin/funnel?since=2026-12-01&until=…&internal=1`** (admin key; dates in India time or epoch seconds; `internal=1` includes our testing). It runs the queries in `docs/analytics.sql` (edit them there; the endpoint splits the file on `-- name:`) and returns:

```
{"window": {since, until, internal_included},
 "totals": {visitors, sessions, events, briefs, briefs_active, briefs_sent, contacts, asks, ai_cost_inr, ai_capped, link_opens},
 "funnel": [{path, step, sessions}],            Q1, from step_view
 "steps_reached": [{step, briefs, sent}],       Q1 from the server, works before the tracker
 "drop_off": [{step, sessions}],                Q2, last step of sessions that never sent
 "time_on_step": [{step, n, median_ms, p75_ms}],Q3
 "choices": [{field, prev_source, source, n}],  Q4, recommended accepted vs changed
 "chat": {outcomes: [{outcome, engine, n, avg_ms, cost_inr}], top_unmet: [{tag, unmet_kind, n}],
          briefs_with_ask, asks, asks_per_brief, inr_per_brief, inr_per_sent},     Q5
 "photos": [{kind_read, ok, why, n}],           Q6
 "price_at_exit": [{sent, kind, sessions, avg_low, avg_high}],                     Q7
 "attribution": {first_touch: [{utm_source, utm_campaign, via, visitors, sent}], links: [{link, briefs, active, sent}]},  Q8
 "errors": {sessions_with_error, dropped_within_60s},                              Q9
 "paths": [{path, switched, sessions, sent}]}   Q10
```

## How a quote is worked out

The whole price as one equation (parameters, derived variables, the quote, a worked example): `docs/05-quote-math.md`.

Each step follows the founders' flowchart (`docs/03-system-design.md`):

1. **Size.** Product size plus padding by fragility gives the inside size. Board thickness gives the outside size.
2. **Dieline.** Every catalogue design has its own parametric dieline (`backend/dielines/`: slotted, telescope, mailers, cartons, trays, inserts), drawn to the FEFCO construction at the brand's inside size and board caliper, with optional window, handle holes, tear strip and vents. That gives the blank (→ sheet layout), net board area, the inches of each rule type (→ die cost), cut-outs, joints, lock bottom and pieces. Tests run every design at four sizes and three boards and check each base / lid / wall panel against the box's own L, W and H. Inserts chosen in L4 (partition, die-cut holder, tray, paperboard) are priced from their own dielines too.
3. **Sheet.** As many blanks as fit on the factory's sheet or press size; litho-lam uses the factory's standard sheet sizes.
4. **Board.** The board grade sets GSM and BF for each layer; priced from paper ₹/kg by BF plus corrugation, or from the factory's bought-sheet rate (the cheaper, if it does both).
5. **Operations.** Printing (flexo, offset or digital), litho-lam pasting, lamination, then the cutting and joining operations the factory switched on (slotter, flat die, rotary die, digital cutting; glue, stitch, tape or lock bottom; stripping, window patching). Every cutting route the factory offers is priced and the cheapest at the ordered quantity is used. Reorders skip the die and plates.
6. **Economics.** Margin and the calibration factor are applied. Die and plates are separate one-time lines. Freight is priced by pincode zone; GST is 5%.

The demo litho factory's (Kaveri Litho Cartons) rates reproduce a real itemised quote within 1% at 1,000, 5,000 and 10,000 boxes. This is checked in the tests.

## What lives where

- `backend/`: `server.py` (API and static files, admin key, `/b/<slug>`), `track.py` (request context, visitors, events), `budget.py` (daily AI caps), `analytics.py` (the funnel endpoint over `docs/analytics.sql`), `pricing.py`, `dieline.py`, `spec.py` (brief fields, suggestions, questions, text parser), `designs.py` + `designs.json` (families and catalogue designs; each prices on one of the nine dielines, scaled by its area and rule factors), `level_board.py` (L3), `level_look.py` (L4, review), `reasons.py` (the short reasons next to our picks), `ask.py` (the describe box), `vision.py` (photos in the chat), `chat.py`, `llm.py` (OpenAI over urllib), `db.py`, `catalog.py` (form labels, demo factories)
- `web/`: `brand/` (`brand.js` shell, L1 and L2; `board.js` L3; `look.js` L4 and review; `ask.js`), `maker/`, `console/`, `shared/` (`boxart.js` our box drawings, 3D viewer, dieline renderer, quote breakdown), `dev/` (test pages)
- `data/` (or `DATA_DIR`): the SQLite database and uploaded images, created on first run. Delete the folder to reset (or use `SEED_ONLY_DEMO=1`); demo factories are re-seeded.
- `docs/`: inputs, wireframes, system design, plan, `analytics.sql` (the funnel questions)

## Good to know

- **Security.** There is no per-factory login yet: one `ADMIN_KEY` opens every factory, the console and the funnel. Without it the server listens on localhost only. Uploaded files under `/uploads/` are served without the key (their names are random); brief links (`?brief=`) are bearer links.
- **Sample data.** The eight factories are demo data with invented names and typical Bengaluru rates, one of each kind of shop: litho-lam cartons (Kaveri), corrugated plant (Nandi), digital short run (Printloop), young mailer specialist (Foldwell), premium gift boxes (Ivory Lane), heavy export cartons (Vrishabha), high-volume rotary (Rotaline) and a generalist (Lakeview). The brand sees an instant quote from each factory that can make the box. The old three demo factories are removed on start.
- **Office network.** It intercepts TLS, so on macOS the server builds a certificate bundle from the keychain (`certs/ca.pem`) for calls to OpenAI.
- **Keep `.env` private.** Never share or commit it; `.gitignore` already excludes it, along with `data/` and `certs/`.
