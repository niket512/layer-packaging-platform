# 1. Inputs and decisions

What this project is built from, and the decisions taken before design.

## What we gathered

- **Quotation flowchart (founders' sketch).** Product → dimensions, weight, fragility, transit → internal → external → die-line/blank → sheet area and die-cutting; protection → ply/flute/GSM → board → corrugation; inserts; brand appearance → artwork → print method, colours → print operations; surface finish → lamination, coating, UV, foil; all → production routing → material consumption, machine time, tooling/setup; quantity → production economics; freight → delivered price → final quotation.
- **Brand-side prototype** (`Snaplogo_ packaging discovery prototype.html`). Box types (mailer, RSC, die-cut, product box, carton, rigid), attribute chips, product presets that suggest a box size with padding, an illustrative price, and the ink/kraft visual language.
- **Manufacturer onboarding prototype** (`snaplogo_manufacturer_onboarding (3).html`). Six steps: factory, box capabilities, materials and production, quotation logic, commercial rules, review. The manufacturer approves every quote before a buyer sees it.
- **Our price model** (`tools/price_model.py`). Blank area → board weight × ₹/kg → conversion → print route → finishes → margin. Tested at about 24% median error.
- **A real itemised quote** (Shree Parshwanath, 312 × 226 × 52 mm mailer, 285 GSM top, 4-colour, gloss lamination, 23 × 25 in sheet, 1-up). Box ₹17 / 16.5 / 16, lamination ₹3.5, printing ₹3 / 1.5 / 1.4 at 1,000 / 5,000 / 10,000; die ₹5,000, plates ₹3,200. Our old model was 20–35% high, mostly on lamination (₹25/m² vs their ₹9.4/m²) and setup.
- **Domain rules** (`knowledge/brand-brief.md`). Inference rules (weight → ply, use → style, colours and quantity → print route), clearance by fragility, the 12-line quote format, GST 5% (HSN 4819), tooling on its own line, lead times.

## Decisions

- **Manufacturers give rates, not prices.** Rates per sheet, per m², per kg and per colour carry over to any box size; a per-box price list does not.
- **The dieline is the geometry engine.** Each box style is drawn as cut and crease lines. Blank size, sheet layout (ups), cut-rule length (die cost) and board area all come from the drawing.
- **Quote = instant estimate, confirmed by the factory.** The engine drafts the quote; the factory approves, adjusts or declines. Auto-approve is an opt-in setting.
- **Tooling is separate.** Die, plates and blocks are one-time lines, as the 12-line format requires.
- **The chat fills a fixed spec.** Options shown under each message come from the spec engine, so they are always valid; the LLM parses free text and images and writes the reply. Without an API key the chat still works on rules.
- **No dependencies.** Python standard library backend (HTTP server, SQLite, urllib for OpenAI), vanilla JS frontends. Runs with `python3 backend/server.py`.
- **Office TLS.** The server builds a CA bundle from the macOS keychain at start-up, because the office network intercepts TLS.
- **Demo factories are sample data.** One is calibrated to the real itemised quote, with the firm anonymised.
- **Scope v1.** Corrugated and carton styles: RSC (FEFCO 0201), mailer (FEFCO 0427 roll-end tuck front), reverse tuck-end box. Rigid boxes are out of scope (different industry, per `brand-brief.md`).
