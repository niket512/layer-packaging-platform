# 3. System design

## Architecture

```
 Brand studio (web/brand)          Factory workspace (web/maker)        Console (web/console)
  chat · 3D · dieline · spec        rate card · inbox · calibrate         tables · health
            │  fetch JSON                    │                                  │
            └────────────────────┬───────────┴──────────────────────────────────┘
                                 ▼
                    backend/server.py  (stdlib HTTP, one process, port 8787)
        ┌──────────────┬──────────────┬──────────────┬──────────────┬─────────────┐
        │ spec.py      │ chat.py      │ pricing.py   │ dieline.py   │ db.py       │
        │ fields,      │ turn engine, │ rate card →  │ style → cut/ │ SQLite +    │
        │ inference,   │ rule parser, │ itemised     │ crease lines,│ uploads     │
        │ next question│ LLM merge    │ quote        │ blank, ups   │             │
        └──────────────┴──────┬───────┴──────────────┴──────────────┴─────────────┘
                              ▼
                        llm.py → OpenAI Chat Completions (JSON mode, vision)
```

- One shared backend serves both apps and the console, so a brief written by a brand is the same record a factory reviews.
- localStorage holds per-browser drafts: the factory's rate-card draft (autosaved on every change) and the brand's current brief id. The backend is the source of truth once published or sent.

## Data model (SQLite, JSON columns)

- **makers** `id, data(json), active, created, updated`. `data` is the rate card (below).
- **briefs** `id, session, status(draft|submitted), data(json), created, updated`. `data.fields[key] = {value, source(user|chat|image|suggested), at}`; `data.assets = {logo, images[]}`; `data.brand_colour`.
- **messages** `id, brief_id, role(user|assistant), data(json: text, images, options, updates), created`.
- **quotes** `id, brief_id, maker_id, status, data(json), created, updated`. Status: `estimate` (auto-drafted) → `confirmed` | `adjusted` | `declined`; `needs_review` when a rule needs the factory's eyes.

## Brief fields (spec.py)

| Group | Fields |
|---|---|
| Product | product_name, category, items_per_box, product_dims (mm), weight_band, fragility |
| Use | usage (courier, retail, gift, bulk) |
| Box | style (rsc, mailer, tuck_end), inner_dims (mm) |
| Board | ply (3, 5, 7), flute (E, B, C, BC), board_colour (kraft, white) |
| Look | print_look (none, logo, full), print_method (none, flexo, offset, digital), print_colours, print_sides, coverage, finish (none, gloss_lam, matte_lam, varnish), extras (spot_uv, foil) |
| Inside | insert (none, partition, insert) |
| Order | quantity, quantity_breaks, city, pincode, needed_in_days, sample, artwork, notes |

**Suggestions** (from `brand-brief.md` Part 3) fill any field the brand has not set: clearance by fragility (5 / 12 / 20 mm a side), style by use and weight, ply by weight (≤7 kg → 3, ≤15 → 5, else 7), flute by style and size, print route by look and quantity (full colour ≥500 → offset litho-lam, <500 → digital; logo → flexo), white board for full colour, partition for several fragile items.

**Question order.** product → usage → size → weight → style → quantity → look → finish → insert (only if fragile or several items) → delivery → timeline → artwork → review. Each question returns an options widget: `{slot, kind: chips|cards|dims|number|upload|text, items[], allow_skip}`.

## Chat turn (chat.py)

1. A chip or form sends `action {slot, value}` and is applied directly.
2. Free text runs through the rule parser (size "25x18x8 cm", "1k boxes", "2 colour", "matte", "5 ply", city and pincode, "in 10 days", "fragile", item counts).
3. If an OpenAI key is set, the model gets the system prompt, field schema, current spec, next question, last 12 messages and any images, and returns JSON `{reply, updates, image_findings[], brand_colour}`. Updates are validated against the schema (enums, ranges); invalid ones are dropped.
4. Suggestions are recomputed, the next question is chosen, options are built, and an instant estimate is priced across active factories.
5. Reply: the model's text, or a template that acknowledges what changed and asks the next question.

Images go to the model as data URLs. It classifies each as product, logo, reference box or sketch and proposes updates, marked "From photo". A logo is placed on the 3D lid. With no key, the chat asks what the image is.

## Dieline engine (dieline.py)

- Styles: **RSC** (FEFCO 0201: four panels, glue flap, half-width flaps, slots), **mailer** (FEFCO 0427: base, double side walls with locking tabs, back wall, lid with dust flaps, tuck flap, front with ears), **tuck-end** (reverse tuck end: four panels, glue flap, lid + tuck top and bottom, dust flaps).
- Input: inner L × W × H and flute caliper (E 1.5, B 3, C 4, BC 7 mm). Panels grow by board thickness; outside size is reported.
- Output: segments `[x1, y1, x2, y2, cut|crease]`, labelled panels, blank W × H, cut length, crease length, net board area.
- **Sheet layout:** ups in both orientations with trim and gripper margins, inside the factory's max sheet (corrugated) or press size (offset, litho-lam). Area per box = sheet area ÷ ups.

## Pricing model (pricing.py)

Follows the flowchart, per factory rate card, at every quantity break `q`:

| Flowchart node | Formula |
|---|---|
| Sheet area | `sheet_m2 / ups`; sheets `n = ceil(q / ups × (1 + wastage))` |
| Board construction | layers by ply: liners GSM + medium GSM × flute take-up + starch; litho-lam swaps the outer liner for the printed top sheet |
| Material consumption | `n × sheet_m2 × Σ(kg/m² × ₹/kg)` |
| Corrugation | `n × sheet_m2 × corrugated kg/m² × ₹/kg conversion` |
| Printing operations | flexo: plates `colours × plate_cm² × ₹/cm²`, make-ready per colour, run per 1,000 sheets per colour; offset: plates and make-ready per colour, run per 1,000; digital: ₹/m² + setup. Inside print doubles. |
| Lamination / coating / UV / foil | ₹/m² of sheet; blocks one-time; foil run per 1,000 |
| Litho-lam pasting | `n × sheet_m2 × ₹/m²` |
| Die-cutting / creasing | die = base + rule length (m) × ups × ₹/m (one-time); make-ready; run per 1,000 sheets. RSC: slotter set-up and run instead of a die. |
| Gluing / packing | side seam glue or stitch per box (RSC, tuck-end); packing per box |
| Insert production | partition strips or die-cut insert from board area |
| Machine time | operations list with set-up and run hours from indicative speeds; informs lead time |
| Production economics | per-box lines × (1 + margin) × calibration; minimum job charge; tooling separate (or spread, a factory setting) |
| Delivered price | box weight × q × ₹/kg by zone (same pincode prefix: local; same 2 digits: state; else national) or ex-works; GST 5% |

**Weight-based method.** A factory that prices by kg sets `method = weight`: the box line becomes box weight × selling ₹/kg; print and finishes are added as usual.

**Feasibility.** Unsupported style, ply, flute, print method or colours, or a blank larger than the sheet: the factory cannot make it and gets no quote. Below MOQ, unsupported finish or extras, insert, or a factory rule: `needs_review`.

**Calibration.** A factory enters one past quote (spec, quantity, their per-box price). Factor = actual ÷ model, stored and applied to per-box lines. The demo litho factory is fitted to the real itemised quote.

## Rate card (makers.data)

```
profile:     name, city, pincode, contact, phone, years, gst
capability:  styles[], plies[], flutes[], print_methods[], max_colours, finishes[], extras[], inserts,
             max_sheet_mm [w,h], press_max_mm [w,h], press_min_mm [w,h], min_qty, monthly_capacity
method:      material | weight      selling_rate_per_kg (weight method)
materials:   kraft_per_kg, white_top_per_kg, liner_gsm, medium_gsm, takeup{E,B,C,F}, starch_gsm,
             top_sheet_gsm, top_sheet_per_kg, wastage_pct
making:      corrugation_per_kg, pasting_per_m2, die_base, die_per_m, diecut_makeready, diecut_per_1000,
             slotter_setup, slotter_per_1000, glue_per_box, packing_per_box, min_job_value
printing:    flexo_plate_per_cm2, flexo_makeready, flexo_per_1000, offset_plate, offset_makeready,
             offset_per_1000, digital_per_m2, digital_setup
finishing:   gloss_lam_per_m2, matte_lam_per_m2, varnish_per_m2, spot_uv_block, spot_uv_per_m2,
             foil_block, foil_per_1000
commercial:  margin_pct, gst_pct, tooling (separate|spread), payment, validity_days,
             freight{mode, local, state, national ₹/kg}, lead{plain, printed, new_die},
             review_rules{below_moq, new_die, extras}, auto_approve
calibration: factor, references[]
```

## API

| Method | Path | Purpose |
|---|---|---|
| GET | /api/health | LLM on/off, model, counts |
| GET | /api/catalog | enums, labels, rate-card template and defaults, sample specs |
| GET, POST | /api/makers | list, create |
| GET, PUT | /api/makers/{id} | read, publish rate card |
| POST | /api/makers/{id}/calibrate | model vs actual → factor (optionally save) |
| GET | /api/makers/{id}/quotes | factory inbox |
| POST | /api/price | price a spec with a stored maker or an inline rate card |
| POST | /api/dieline | geometry for a spec |
| POST | /api/briefs | new brief (returns greeting + options) |
| GET, PATCH | /api/briefs/{id} | full state; edit fields from the spec panel |
| POST | /api/briefs/{id}/chat | `{text, images[], action}` → messages, brief, options, estimate |
| POST | /api/briefs/{id}/submit | price for every capable factory → quotes |
| POST | /api/quotes/{id}/action | approve, adjust (lines), decline (reason) |
| GET | /api/console | recent rows for the console |

## Security and limits (prototype)

- No login: the factory picks its profile from a list. Production needs auth per factory and per brand.
- Images: JPEG/PNG/WebP only, ≤ 6 MB, re-encoded in the browser to ≤ 1,600 px.
- The OpenAI key lives in `quote-studio/.env`, read by the server only, never sent to the browser.
- Static files are served only from `web/` and `data/uploads/`, with path traversal blocked.
