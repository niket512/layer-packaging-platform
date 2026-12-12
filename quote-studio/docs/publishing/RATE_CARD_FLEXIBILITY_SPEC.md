

======== TAB: Tab 1 ========
:
We are building a tool for manufacturers. If you could help with these insights , that will be helpful. Thanks!

1. Initial Follow-ups: How much time and effort go into following up with brands to clarify their packaging requirements when they first reach out?

2. Quotation Process: How much time and effort does your team spend preparing quotations? What takes the most time or involves manual work?

3. Automation: If a tool could guide buyers on packaging requirements and generate instant quotations, what inputs and calculations would it need to get right for you to trust and use it?






- How costing engine for the most complex product works?
- How formula , variable changes as per the design of the boxes?Any variables values which changes from design to design apart from the paper , material dimensions
- What areall the variables in the costing engine? What can be all the possible values and unit for each variable?
- How much values changes in a moth or year and does it depend on design of boxes
- What is the final formula in use?d what exactly the formula you us
- What are the other variables in the costing aprt from production and conversion
- How does moq changes the price and values in each variable and comes into formula also ?
- How do you generally negotiate the price?




Wastage, conversion cost , cutting cost

Miscellaneous cost 


How do you derive the dieline cost?



======== TAB: Tab 2 ========
Needed to match your formula
- Blank allowance: the engine adds 4 × flute thickness (E 1.5, B 3, C 4, BC 7 mm) to both blank dimensions. Add an allowance field that defaults to that and accepts 0. Make flute thickness its own field, since it still sets the outside size. This is worth ₹0.55 on the base box.
- Glue flap, edge trim and gap between blanks: these are fixed at 35 mm, 10 mm per side and 4 mm. Make each one a field. Trim and gap are worth ₹0.49.
- Wastage on print and finishing: one 5% currently applies to paper, corrugation, cutting, print and lamination. Add a separate % for print and finishing, worth about ₹1.1–1.2 on a digital-printed box.
Nice to have 4. Starch price: fixed at ₹30/kg. Show it beside the starch GSM field. 5. Cutting per kg: add this as a charging basis next to per-1,000-sheets (your rate_cut). 6. Other charges: a small table of name, basis (per box, sheet, kg, m² or job) and ₹, to cover misc and similar costs. 7. Tooling spread: let the factory choose the order quantity or a fixed number of boxes, and whether margin applies. Today it divides by the order quantity and adds no margin. 8. A and F flutes: add take-up fields (the engine uses hidden 1.5 and 1.2) and list A, F and EB in the tester's flute list.
Fixes 9. Remove the word "null" under the price. 10. Make sure a typed 0 stays 0 in the form, the saved draft and the request to the server, with no fallback to a default. I only confirmed that the server accepts 0. 11. Reword the wastage hint ("set-up and trimming") now that trim is its own field. 12. Show a cost split on the result and calibrate cards: paper, corrugation, cutting, joining, packing, print, finishing and margin. Today there is one "Box (board, cutting, joining)" line and paper cost appears nowhere, so a factory can't line the model up with its own sheet. 13. Audit the pricing code for other fixed numbers. Windows, inserts and the litho press-size limits (in the saved rate card but with no field) weren't tested.




# Rate card flexibility: changes for the maker portal
6 Dec 2026 · @aniket
## Goal
Make every number the pricing engine hard-codes a rate-card field, so each factory can reproduce its own costing. On 15 test boxes the portal prices 13–33% above the formula in Reference and limits, and 68% above on a 500-box order. Setting every existing rate-card field to 0 still leaves 6–13%, because two allowances live only in the engine.
Two rules apply to every change:
- A new field defaults to today's value, so existing quotes and saved drafts do not move.
- Every cost and allowance field accepts 0, and a typed 0 stays 0.
## Where the gap comes from
[embed: node/349be4bf-72b1]
A factory can already zero the grey items; the two blue items need the new fields below.
## Changes needed to match the formula
The first two items are the engine-only allowances in the chart above; the third matters on printed boxes.
- Blank allowance. Add a field for the allowance added to both blank dimensions (today 4 × flute thickness: E 1.5, B 3, C 4, BC 7 mm). Default it to today's value and accept 0. Keep flute thickness as its own field, since it sets the outside size.
- Glue flap, edge trim and gap between blanks. Add three fields for the values fixed today at 35 mm, 10 mm per side and 4 mm. Accept 0 for trim and gap.
- Wastage on print and finishing. Today one 5% applies to paper, corrugation, cutting, print and lamination. Add a separate percentage for print and finishing, worth ₹1.1–1.2 a box on a digital-printed box.
## Nice to have
- Starch price. Show the ₹/kg (fixed at ₹30) beside the starch GSM field.
- Cutting per kg. Offer per kg of board as a charging basis next to per 1,000 sheets, so the formula's rate_cut fits.
- Other charges. Add a small table (name, basis of per box, sheet, kg, m² or job, and ₹) for misc and similar costs.
- Tooling spread. Let a factory spread dies and plates over the order quantity or a fixed number of boxes, with or without margin. Today the portal divides by the order quantity and adds no margin, while die/1000 in the formula carries the margin.
- A and F flutes. Add take-up fields (the engine uses hidden values of 1.5 and 1.2) and list A, F and EB in the tester's flute list.
## Fixes
- The word null. The result card prints null under the price.
- Zero handling. Keep a typed 0 as 0 in the form, the saved draft and the request to the server, never falling back to a default. The server accepts 0 and the number boxes have no minimum; typing 0 into the form is untested.
- Wastage hint. It says "sheets lost in set-up and trimming", yet trim is already in the sheet size, so trim may be charged twice (about 4% on the base box). Reword it once trim is its own field.
- Cost split. Show paper, corrugation, cutting, joining, packing, print, finishing and margin on the result and calibrate cards. Today one "Box (board, cutting, joining)" line shows and paper cost appears nowhere, so a factory cannot line the model up with its own sheet.
- Other fixed numbers. Audit the pricing code for further constants. Windows, inserts, features and the litho press-size limits (in the saved rate card, with no field) were not tested.
## Done when
- With the defaults, every Today price in the table is unchanged and saved drafts still load.
- With starch GSM, packing, slotter set-up and rate, digital set-up, minimum job, and the new allowance, trim, gap and print-wastage fields all at 0, and the glue flap at 35 mm, each box returns its Target price within 0.2% (whole-sheet rounding).
- A typed 0 survives save and reload.
Target is the formula's price. All cases are Shipping box (RSC), new design, one item, no insert and no cut-outs; prices are ₹ per box.
| Box (inside mm) | Qty | Board and options | Today | Target |
| 300×200×150 | 1,000 | 3-ply, auto (B) | 14.26 | 12.22 |
| 300×200×150 | 5,000 | 3-ply, auto (B) | 13.90 | 12.22 |
| 300×200×150 | 1,000 | 3-ply, E-flute | 13.72 | 11.98 |
| 300×200×150 | 1,000 | 3-ply, C-flute | 14.72 | 12.46 |
| 300×200×150 | 1,000 | 3-ply, auto (B), heavy-duty | 15.97 | 13.79 |
| 300×200×150 | 1,000 | 3-ply, auto (B), extra heavy-duty | 20.63 | 18.08 |
| 300×200×150 | 1,000 | 3-ply, auto (B), gloss lamination | 17.97 | 15.47 |
| 300×200×150 | 1,000 | 3-ply, auto (B), digital print 1 colour | 41.08 | 34.54 |
| 300×200×150 | 1,000 | 3-ply, auto (B), digital 4 colours + gloss lamination | 44.79 | 37.78 |
| 150×100×80 | 1,000 | 3-ply, auto (B) | 4.76 | 3.58 |
| 150×100×80 | 500 | 3-ply, auto (B) | 6.00 | 3.58 |
| 200×150×100 | 1,000 | 3-ply, auto (B) | 7.91 | 6.42 |
| 250×250×250 | 1,000 | 3-ply, auto (B) | 19.73 | 17.27 |
| 500×350×250 | 500 | 3-ply, auto (C) | 39.55 | 34.97 |
| 400×300×250 | 2,000 | 5-ply, auto (BC) | 49.54 | 42.98 |
## Reference and limits
Your formula, as supplied (A is the sheet area in m²):
\begin{aligned}
\text{sheet}_L &= 2(L+W)+J, \quad \text{sheet}_W = H+W, \quad A = \text{sheet}_L\,\text{sheet}_W / 10^6 \\
g_i &= \text{GSM}_i \cdot \text{takeup}_i \cdot A \cdot (1+w), \quad \text{paper} = \sum_i \frac{g_i}{1000}\,\text{rate}_i \\
\text{conv} &= \text{rate}_{corr}\,\text{kg}_{web} + \text{rate}_{cut}\,\text{kg} + \frac{\text{die}}{1000} + \text{paste} + \text{misc} \\
\text{extras} &= \text{print} + \text{rate}_{lam}\,A + \frac{\text{side}}{1000} + \text{misc} \\
\text{price} &= \frac{\text{paper}+\text{conv}+\text{extras}}{\text{ups}}\,(1+\text{profit})
\end{aligned}
How the portal prices a plain RSC, read from its outputs rather than its code:
- Blank: (2(L+W) + 4t + 35) × (H + W + 4t) mm, with flute thickness t = 1.5 (E), 3 (B), 4 (C) and 7 (BC).
- Sheet: blanks laid out with 4 mm gaps and 10 mm trim on every edge; the area per box is the sheet area ÷ ups.
- Board per m²: Σ GSM × take-up × ₹/kg, plus starch at 8 GSM per glue line and ₹30/kg.
- Sheets: quantity ÷ ups × 1.05, rounded up; the 5% also applies to print and lamination runs.
- Cost: paper + corrugation ₹9/kg + slotting (₹400 + ₹450 per 1,000 sheets) + side-seam gluing ₹0.4/box + packing ₹0.15/box; digital print (₹55/m² + ₹1,200) and gloss lamination (₹8/m²) are charged on the whole sheet.
- Price: cost × 1.12 ÷ quantity, with a ₹3,000 minimum job; dies and plates are one-time lines, or spread over the order quantity without margin.
Limits of the testing
- The pricing runs on the server (POST /api/price). The values above come from 15 RSC cases plus one mailer and one litho-lam what-if, so allowances for other box styles are unchecked.
- The formula is read as J = 35 mm, one blank per sheet (ups = 1), A_in² as m² at ₹8/m², side at ₹400 per 1,000 boxes, and rate_cut, misc, paste and die at 0 for a plain RSC. Other readings move the numbers.
- Zero tests ran through the pricing call on a copy of the rate card; the saved draft was not changed or published.
- An independent Python rebuild matches the portal within ₹0.006 a box on all 15 cases, and within ₹0.004 with every zeroable field at 0.


