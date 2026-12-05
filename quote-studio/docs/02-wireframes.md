# 2. Wireframes

Low-fidelity layouts for the three surfaces. Visual language follows the brand prototype (ink, kraft, paper; Bricolage Grotesque).

## Brand: Box studio (desktop)

```
┌──────────────────────────────────────────────────────────────────────────────────┐
│ ▣ snaplogo  Box studio                         [ New brief ]  [ Quotes ● 3 ]       │
├───────────────────────────────────┬──────────────────────────────────────────────┤
│ CHAT                              │  [ 3D preview ] [ Dieline ] [ Spec ]          │
│                                   │ ┌──────────────────────────────────────────┐ │
│  ◐ Hi! What are you packing?      │ │                                          │ │
│    Tell me or upload a photo.     │ │            ╱‾‾‾‾‾‾‾‾‾‾╲  ← logo on lid      │ │
│   (Skincare) (Food) (Apparel)     │ │           ╱  [LOGO]    ╲                    │ │
│   (Candles) (Electronics) (Other) │ │           ╲____________╱│   drag to rotate  │ │
│                                   │ │            │___________│╱                   │ │
│              2 glass jars of  ▢   │ │    316 × 230 × 55 mm (outside)           │ │
│              face cream, 100ml    │ └──────────────────────────────────────────┘ │
│                                   │  Colour: (kraft) (white) (■ brand)            │
│  ◐ Glass, so I'll leave room for  │ ┌ Spec so far ─────────────────────────────┐ │
│    padding. How will they travel? │ │ Style   Mailer box        Suggested       │ │
│   [Courier to customers]          │ │ Inside  250 × 180 × 80 mm You             │ │
│   [Retail shelf] [Gift] [Bulk]    │ │ Qty     1,000             You             │ │
│                                   │ │ Print   ○ not set                          │ │
│                                   │ └──────────────────────────────────────────┘ │
│ ┌───────────────────────────────┐ │ ┌ Instant estimate ────────────────────────┐ │
│ │ 📎  Type a message…       ➤   │ │ │ ₹18 – ₹24 per box at 1,000               │ │
│ └───────────────────────────────┘ │ │ + one-time ₹6,200 – ₹8,000 (die, plates)  │ │
│                                   │ │ 3 factories can make this                 │ │
│                                   │ │ [ Get quotes from factories ]             │ │
│                                   │ └──────────────────────────────────────────┘ │
└───────────────────────────────────┴──────────────────────────────────────────────┘
```

- The option area under the latest assistant message changes with the question: chips (single choice), cards with a small box icon (style), a size form with mm/in toggle (dimensions), number chips plus "Other" (quantity), an upload button (logo).
- Every chip also accepts free text: "about 25 x 18 x 8 cm, 1000 pcs" fills both fields.
- Images: 📎 attaches product photos, logos or reference boxes. The reply says what it saw and which fields it filled ("From photo" badge).

## Brand: dieline tab and quotes

```
┌ Dieline ─────────────────────────────────────┐   ┌ Quotes ─────────────────────────────┐
│   ┌──────┐                                   │   │ Demo Litho Packs · Bengaluru         │
│ ┌─┤ tuck ├─┐   ── cut      - - crease         │   │ ● Confirmed by factory   ₹21.40/box │
│ │ │ lid  │ │                                  │   │   one-time ₹8,200 · 12 days          │
│ ├─┼──────┼─┤   Blank 543 × 603 mm             │   │   [ View breakdown ]                 │
│ │ │ base │ │   Cut rule 6.1 m · crease 4.2 m  │   ├──────────────────────────────────────┤
│ └─┼──────┼─┘   1 up on 23 × 25 in sheet       │   │ Demo Corrugators · Bengaluru         │
│   │front │     Board 0.47 kg/m² · 0.17 kg box │   │ ◌ Estimate, awaiting factory ₹16.10  │
│   └──────┘                                    │   └──────────────────────────────────────┘
└───────────────────────────────────────────────┘
```

## Brand: mobile

```
┌───────────────────────────┐
│ ▣ snaplogo   [Chat|Studio]│   Chat and Studio are two tabs.
│ ◐ How will they travel?   │   A sticky bar shows the estimate
│ [Courier] [Retail] [Gift] │   and "Get quotes" once ready.
│ ┌───────────────────────┐ │
│ │📎 Type…            ➤  │ │
│ └───────────────────────┘ │
│ ₹18–24/box   [Get quotes] │
└───────────────────────────┘
```

## Manufacturer: workspace

```
┌──────────────────────────────────────────────────────────────────────────────────┐
│ ▣ snaplogo / factory   Factory: [ Demo Litho Packs ▾ ]  [+ New factory]           │
├──────────────┬───────────────────────────────────────────────────────────────────┤
│ Inbox    ● 2 │  RATE CARD                                  Saved in this browser ✓ │
│ Rate card    │  ① Factory ② Capabilities ③ Board ④ Making & print ⑤ Finish ⑥ Terms │
│ Test a quote │ ┌───────────────────────────────────────┐ ┌ Live sample quote ──────┐ │
│              │ │ Kraft paper rate     [ 38 ] ₹/kg       │ │ Litho-lam mailer         │ │
│              │ │ Liner GSM            [150] Medium [120]│ │ 312×226×52, 4-col, gloss │ │
│              │ │ Flute take-up  E[1.25] B[1.35] C[1.45] │ │  500  ₹26.10/box         │ │
│              │ │ Wastage              [ 5 ] %           │ │ 1000  ₹22.80/box         │ │
│              │ │ Top sheet (duplex)   [ 46 ] ₹/kg  285g │ │ 2000  ₹21.20/box         │ │
│              │ │  ⓘ why we ask                          │ │ one-time ₹8,200          │ │
│              │ └───────────────────────────────────────┘ │ [plain RSC|flexo|litho]  │ │
│              │  [ Back ]                 [ Publish to Snaplogo ]  └─────────────────┘ │
└──────────────┴───────────────────────────────────────────────────────────────────┘
```

## Manufacturer: quote review

```
┌ Request #RQ-7F3A · Mailer · 1,000 pcs · Bengaluru 560034 · needed in 15 days ────────┐
│ ┌ Spec card ───────────────┐ ┌ 3D │ Dieline ───────┐ ┌ Draft quote (your rates) ───┐ │
│ │ Inside 250×180×80 mm      │ │                     │ │ Box             ₹14.20  [✎] │ │
│ │ 3-ply E, white top        │ │   [box render]      │ │ Printing         ₹3.10  [✎] │ │
│ │ Litho-lam 4 col, outside  │ │                     │ │ Lamination       ₹3.50  [✎] │ │
│ │ Gloss lamination          │ │                     │ │ Per box         ₹20.80      │ │
│ │ Partition for 2 jars      │ │                     │ │ Die ₹5,000 · Plates ₹3,200  │ │
│ │ Logo supplied             │ └─────────────────────┘ │ Lead 12 days · GST 5%       │ │
│ └───────────────────────────┘                         │ ⚠ Below your MOQ (1,500)    │ │
│ Production routing: corrugate → offset 4c → litho-lam → laminate → die-cut → pack   │ │
│                                 [ Decline ]  [ Approve and send ₹20.80 ]            │ │
└──────────────────────────────────────────────────────────────────────────────────────┘
```

## Backend console

```
┌ Console ── LLM: on (gpt-4.1-mini) · DB: data/quote_studio.db ──────────────────────┐
│ Factories 3 · Briefs 12 · Quotes 27 (9 confirmed, 4 need review)                     │
│ [Factories] [Briefs] [Quotes] [Try the pricing API]                                  │
│ table rows… click → JSON                                                             │
└──────────────────────────────────────────────────────────────────────────────────────┘
```
