# 5. The quotation math

How Quote Studio turns a box and a factory's rates into a price, in three layers:
- parameters (what we are given);
- derived variables (what the engine works out);
- the quotation equation.

Last updated: 2026-12-05, after a research and debate round on correctness, simplicity and optimisation. Engine: `backend/pricing.py`.

## 1. Parameters

### From the brand (the box)
- Inside size **L × W × H** (mm) and the **design**. The design gives the dieline.
- **Board:** ply, flute and grade. We recommend these from the packed weight and stacking, and the brand can change them.
- **Print:** method (none, flexo, offset or digital), colours, sides, coverage (logo, partial or full).
- **Finish and extras:** lamination, varnish, spot UV, foil, window.
- **Insert**, if any.
- **Quantity Q.**

### From the factory (its rate card)
- **Paper (the factory's own delivered prices):**
  - kraft ₹/kg by BF, **p_BF** (16, 18, 20, 22, 25), as delivered to the factory;
  - white-top ₹/kg;
  - printed top sheet GSM and ₹/kg (offset only);
  - the date the prices were set.
- **Grades:** GSM and BF of each layer (top liner, flute medium, inner liner).
- **Making board:**
  - corrugation ₹/kg, **c_corr**;
  - corrugator trim %, **t** (default 3%);
  - pasting ₹/m² (litho-lam, offset only).
- **Bought sheets**, if the factory buys board: ₹ per m² (or sqft or kg) of base-grade 3/5/7/9-ply, plus inward freight % and white-top %.
- **Printing:**
  - flexo: plate ₹/cm², make-ready per colour, run per 1,000 sheets per colour;
  - offset: plate per colour, make-ready per colour, run per 1,000 sheets per colour;
  - digital: set-up, and ₹/m².
- **Finishing:**
  - lamination ₹/m² (gloss or matte);
  - varnish ₹/m²;
  - spot UV: screen, plus ₹/m²;
  - foil: block, plus per 1,000.
- **Cutting:**
  - slotter: set-up, plus per 1,000 sheets;
  - flat die: die base and ₹/inch of cut, crease and perforation rule; set-up, plus per 1,000 sheets;
  - rotary die, or a digital cutter, the same way.
- **Joining and handling:**
  - glue, stitch or tape per joint per box; lock-bottom per box;
  - window patching per box, plus film ₹/m²;
  - stripping per cut-out per 1,000; hand assembly per box; packing per box.
- **Wastage:**
  - set-up sheets per operation: die 15, offset 15 per colour, lamination 10, flexo 20 per colour, slotter 10;
  - running % by print method: plain 2, flexo 3, offset 2, digital 1.5;
  - plus 1% for a die, 1.5% for a complex die.
- **Commercial:**
  - margin %, **m**;
  - calibration factor, **k_cal** (1 by default);
  - repeat-order discount %;
  - minimum job ₹;
  - GST 5% (HSN 4819), on the box price and the tooling alike;
  - tooling shown separately or spread.

### Constants (physics, not asked)
- **Flute take-up:** F 1.2, E 1.25, B 1.35, C 1.45, A 1.5. This is the extra paper a fluted medium uses.
- **Starch:** 8 GSM per glue line, at ₹30/kg.
- **Print coverage:** logo 15%, partial 45%, full 95%. Spot UV covers 30%.
- **1 m = 39.37 inches.**

## 2. Derived variables

1. **Dieline**, from the design and L × W × H:
   - blank size and net board area per box, **a** (m²);
   - rule length in inches: cut, crease and perforation;
   - number of joints and cut-outs.
2. **Layout:**
   - how many blanks fit on one sheet, **U** (ups);
   - the area of that sheet, **S** (m²).
   - The engine tries every layout, cutting route and board source the factory has, and keeps the cheapest. It re-checks at every quantity break.
3. **Sheets:** **N = ⌈Q ÷ U × (1 + running %)⌉ + set-up sheets**.
4. **Board area used:** **A = N × S**.
5. **Board weight:** **G** (GSM) = top liner + inner liners + Σ (medium GSM × take-up) + starch.
   - In kilograms per m² this is **w = G ÷ 1,000**.
   - **w_c** is the same weight without a printed top sheet. Corrugation is charged on this.
6. **Board price per m²:** **r_b = Σ over layers (layer GSM ÷ 1,000 × that paper's ₹/kg)**.
   - The bought-sheet rate is **base rate × (this grade's paper cost ÷ base grade's paper cost) × (1 + freight %)**. This was fixed in the debate: it used to scale by weight only.

## 3. The quotation equation

Costs for the whole order, before margin:

```
Board     = A × (r_b + w_c × c_corr) × (1 + t)            board made from reels
          = A × bought-sheet rate                          or bought as sheets
            (+ A × pasting ₹/m² when printed offset)

Printing  = colours × sides × (make-ready + N × run ÷ 1,000)      flexo or offset
          = set-up + A × ₹/m² × sides                             digital

Finish    = A × lamination ₹/m²   (+ A × 0.3 × spot-UV ₹/m²)   (+ Q × U … foil per 1,000)

Cutting   = set-up + N × run ÷ 1,000

Joining   = Q × joints × ₹/joint  +  Q × packing ₹/box

Extras    = Q × cut-outs × strip ÷ 1,000  +  Q × (window per box + window m² × film ₹/m²)

Insert    = Q × insert m² × (1 + running %) × insert board ₹/m²  +  Q × hand assembly
```

Price per box:

```
P = (Board + Printing + Finish + Cutting + Joining + Extras + Insert) ÷ Q
      × (1 + m) × k_cal × (1 − repeat discount)

if P × Q < minimum job:   P = minimum job ÷ Q
```

One-time tooling (no margin; zero on a repeat order or when the factory holds the die):

```
Die       = die base + U × (cut in × ₹/in + crease in × ₹/in + perf in × ₹/in)
Plates    = colours × sides × ₹/plate                                   offset
          = colours × sides × (a × coverage × U × 10,000 cm²) × ₹/cm²     flexo
Blocks    = spot-UV screen, foil block, insert die (as needed)
```

The quote:

```
Landed price per box = P + Tooling ÷ Q
Order total          = P × Q + Tooling            ex-works, freight at actuals
With GST             = Order total × 1.05            5% on box price and tooling
```

## 4. Worked example: the real quote we check against

Kaveri (our demo factory, matched to a real itemised quote) quotes a mailer:
- **Box:** inside 309 × 223 × 49 mm, 3-ply E, 285/120/150 GSM.
- **Print and finish:** 4-colour offset, gloss lamination.
- **Order:** 1,000 boxes.

**Dieline:**
- blank 528 × 589 mm;
- net area a = 0.266 m²;
- rule 108 in cut and 128 in crease.

**Layout:**
- U = 1 up on a 23 × 25 in sheet, S = 0.371 m², 84% used.
- Sheets N = ⌈1,000 × 1.03⌉ + 85 set-up = 1,115.
- Board area A = 413.7 m².

**Board:**
- G = 285 (printed top sheet) + 120 × 1.25 (E-flute medium with take-up) + 150 (inner liner) + 8 (starch) = 593 GSM.
- r_b = ₹24.75/m²; w_c = 0.308 kg/m².

**Costs (₹ for the order):**
- **Board:**
  - paper: 413.7 × 24.75 × 1.03 = 10,546;
  - corrugation: 413.7 × 0.308 × 9 × 1.03 = 1,181;
  - pasting: 413.7 × 7 = 2,896.
- **Cutting:** 800 + 1,115 × 0.6 = 1,469.
- **Packing:** 1,000 × 0.15 = 150.
- **Box total:** 16,242.
- **Printing:** 4 × 400 + 4 × 1,115 × 0.26 = 2,760.
- **Lamination:** 413.7 × 8 = 3,309.

**Price per box (margin 12%):**
- Box: 16,242 × 1.12 ÷ 1,000 = 18.19.
- Printing: 2,760 × 1.12 ÷ 1,000 = 3.09.
- Lamination: 3,309 × 1.12 ÷ 1,000 = 3.71.
- **P = ₹24.99.** The real quote was ₹23.50 (+6.3%).
- At 5,000 boxes: ₹21.49 vs ₹21.50.
- At 10,000 boxes: ₹21.05 vs ₹20.90.

**Tooling:**
- die: 1,200 + 108 × 16 + 128 × 16 = ₹4,973 (real ₹5,000);
- plates: 4 × 800 = ₹3,200 (real ₹3,200).

**Totals:**
- Landed per box: 24.99 + 8,173 ÷ 1,000 = ₹33.16.
- Order: ₹33,163, or ₹34,821 with GST.

## 5. What the debate changed (shipped)

- **Set-up waste fitted to the real quote:** offset 15 sheets per colour (was 60), die 15 (25), lamination 10 (15), offset running 2% (4%).
  - The old defaults priced the real job 23% high at 1,000 boxes.
  - The demo factories now use the same per-job wastage as every new factory.
- **Bought sheets are priced by what stronger paper costs,** not only its weight. Heavy 5-ply sheets were about 9% low.
- **Each quantity break re-plans its layout and cutting route.** At 10,000 and 50,000 boxes the die can carry 2–4 boxes per sheet: the 0427 mailer at Kaveri drops from ₹19.43 at 1k to ₹12.43 at 10k and ₹11.24 at 50k.
- **3% corrugator trim** on board made from reels (editable).
- **Insert board carries its conversion cost**, or the bought-sheet rate.
- **One glue line less on litho-lam board.** The printed top sheet is pasted, which pasting already prices.
- **Board by load, cautious version:** the grade steps up only within the ply's own weight range. A 12 kg stacked carton is now recommended as 5-ply standard, not 5-ply extra-heavy (about 34% cheaper). The factory confirms.
- **Paper prices are the factory's own, as delivered, and carry a date.** Quotes flag prices older than 30 days. The factory sets the date in the Materials section.

## 6. Decided, and parked

- **GST:** 5% on the whole order, box price and tooling (decided 2026-12-05).
- **Paper price:** a factory parameter, the delivered ₹/kg it pays, dated. Our default only fills a new card until the factory enters its own.
- **Parked, not in the current build:**
  - the cheapest board that passes a strength check;
  - offering a die the factory already holds, or a near-standard size;
  - custom-cut offset sheets;
  - a shorter factory form;
  - a flat-die run rate that scales with sheet area.
