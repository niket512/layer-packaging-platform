# Packaging project questions: research and how to add a kind

The buyer answers one set of questions for each packaging kind, on the project page and in the WhatsApp sheet.
Two are required in every kind: **What goes in it** (a dropdown of common contents for the kind) and **How many**.
Up to five optional questions follow. Each is a dropdown where the answers are a short closed list, and text only
where the buyer has to describe something.

The questions live in `web/shared/project-questions.json`. They are preloaded with the page; no AI writes them.
The test `backend/tests/test_project_fields.py` fails if a kind has no questions, no "what goes in it" list, or
duplicate options.

## Rules for every question

- Ask only what a maker needs to quote or make the item. Never ask for price, minimum order quantity, lead time, or a
  maker's name.
- Use a dropdown when the answers are a short list. Put "Not sure" or "None" last, so a buyer who does not know is not stuck.
- Use `multi` (several answers at once, shown as toggles) when the buyer can combine options, such as pouch styles. A `multi`
  question has no "Not sure": leaving it empty already means that.
- Use text only when the answer is free-form (capacity, for example). Keep labels and hints under 60 characters.
- Five optional questions at most, so the form stays short.
- Option values name the thing, not the brand. Do not add a supplier's product codes.

## Adding a new packaging kind

1. Add the kind to `web/shared/categories.json` with its types.
2. Research what a maker needs to quote it. Use at least three sources of different kinds: a supplier's RFQ or quote
   form, a supplier's spec sheet or catalogue, and a packaging guide. Write the source links under "Sources" below.
3. Write down the specs a maker cannot quote without (size, material, closure or fitting, print, finish, and the
   one thing that changes the price most for that kind). Keep the five that a buyer can answer without help.
4. Turn each into a question: `dimensions` for size, `select` for a closed list, `choice` for print-style options with
   2–4 values, `text` only for a free answer. Add a "Not sure" option.
5. Add "What goes in it" options for the kind under `items` in the same file (2–10 common contents).
6. Run `python3 -m unittest tests.test_project_fields` from `backend/`.
7. Add the kind's research under "Sources" and "Decisions", and note any gap under "Known gaps".

## Research and the questions it produced

### Boxes (rigid, mailer, shipping, mono carton, die-cut, tray, insert, food)
Sources: paperindex folding-carton RFQ checklist (board grade, caliper, coating, dieline, quantity); retail-insider
rigid box guide; corrugated mailer RFQ guides (ecoenclose, vistaprint).
Decisions:
- **Inside size** with what goes in it. Makers measure from the contents.
- **Box style** (Mailer, Tuck end, Lid and base, Magnetic, Drawer, Sleeve, Not sure). Taken from the reference form.
- **Board or material**: 3-ply and 5-ply corrugated, SBS paperboard, kraft board, greyboard, Not sure. Research says
  name the grade (SBS, CUK, FBB), not "cartonboard". The maker confirms the exact grade.
- **Print coverage** (No print, Logo only, Full colour). Print method is left to the maker; colour standard comes later.
- **Finish** (None, Matte, Gloss, Soft-touch, Embossing, Not sure). From the reference form plus embossing.

### Paper bags
Sources: paperindex paper-bag RFQ sample (size, gsm, handle, gusset, print, finish); DNPackaging and Custom Box Makers
bag specs; Progress Packaging carrier bag guide.
Decisions:
- **Size with gusset**: research says a bag can look tall enough but fail the product mix without gusset.
- **Handle type** (Flat tape, Twisted paper, Cotton rope, D-cut paper, Not sure).
- **Paper type** (Brown kraft, White kraft, Art paper, Not sure). Research: shade matters, and the gsm goes in notes.
- **Print coverage** and **Finish** (None, Matte lamination, Gloss lamination, Varnish, Not sure).

### Paper tubes
Sources: Uline mailing tube listings (end caps, kraft thickness); OX Tube Core spiral-wound spec; IQS paper tube guide.
Decisions:
- **Size** as inside diameter and length. Makers quote from inside dimensions.
- **End closure** (Open ends, Plastic end caps, Paper end caps, One end sealed, Not sure). Research lists open, capped,
  and sealed-one-end options.
- **Wall strength** (Thin for mailing, Standard, Heavy duty, Not sure). Research: wall follows ply count and winding;
  heavy-duty cores are specified by wall and load. We do not list ply numbers because the sources give no standard.
- **Print on the outside** and **Finish** (None, Matte, Gloss, Interior lining, Not sure).

### Pouches
Sources: stand-up pouch spec lists (epacflexibles, EcoEnclose, makestickers); DLA pouch spec for rations (labelling and
closure, not general); Packlane flexible packaging.
Decisions:
- **Size with gusset**: research lists DOY, K-seal, plow bottom and 3-side seal as gusset types, so the buyer gives
  width, height and gusset.
- **Pouch style** is a `multi` question: Stand-up, Flat (3-side seal), Resealable zip, Tear notch. A buyer can pick
  more than one, since research shows zips and tear notches are added to both stand-up and flat pouches.
- **Film or material** (Kraft paper, Foil laminate, Clear film, Recyclable mono-material, Not sure). Research says
  EVOH laminates are usually not recyclable, so mono-material is offered.
- **Barrier needed** (None, Moisture, Oxygen, Moisture and oxygen, Light, Not sure). Research: oxygen barrier for
  dried fruit, nuts, spices and teas.
- **Print coverage**.

### Jars
Sources: PHX 70-400 spec sheet (neck size written as diameter and thread); Oberk and Tricor Braun glass jar listings
(58-400 and 70-400 neck); Bascousa cap and bottle dimensions; cap-maker guides on liners.
Decisions:
- **Capacity** as text (8 oz, 250 ml). Standard sizes vary by supplier, so we do not offer a fixed list.
- **Neck finish** (58-400, 70-400, Not sure). Must match the lid. Research: 58-400 suits powders and non-acidic food
  with pulp and poly liners; 70-400 takes more liner systems.
- **Glass or plastic** (Flint glass, Amber glass, PET plastic, Not sure).
- **Lid type** (Metal lug cap, Metal screw cap, Plastic screw cap, Not sure). The hint asks whether the lid is in the order.
- **Decoration** (No print, Logo only, Full colour).

### Labels
Sources: Consolidated Label and Avery quote forms (size, shape, surface, environment, laminate, die charges);
Formax and Barcodes Inc label specs (material, adhesive).
Decisions:
- **Size** with width and length.
- **Shape** (Rectangle, Round, Custom die-cut, Not sure). Research: a stock shape avoids die charges.
- **Label material** (Paper, Waterproof polypropylene, Polyester, Clear film, Not sure).
- **Adhesive** (Permanent, Removable, Repositionable, Not sure). The hint asks about damp or outdoor surfaces, which
  research names as the main environment factor.
- **Finish** (None, Gloss laminate, Matte laminate, Gloss varnish, Matte varnish, UV outdoor laminate). Research lists
  these exact options.

### Bottles
Sources: Amcor catalogue (24 SP410, 28 SP410 closures, brimful volumes); Berry Global and Pretium PET catalogues;
ISBT and closure-maker notes on neck finish and minimum land.
Decisions:
- **Capacity** as text, with the brimful volume if known. Research: suppliers quote nominal and brimful capacity.
- **Neck finish** (24/410, 28/410, 28/400, Not sure). Research: CRC closures use special requirements, so the maker
  confirms the drawing.
- **Material** (PET, HDPE, Glass, PP, Not sure).
- **Closure** (Screw cap, Flip top, Pump or trigger, Dropper, Not sure).
- **Print or label**.

### Other
A kind the list does not name. Standard questions: size, material, print, finish, and anything else the maker should
know (free text).

## Known gaps
- **Minimum order quantities, lead times and prices** are not in the questions on purpose. Makers give them on their
  own rate card.
- **Ply counts for tubes and board weights** are not standard across suppliers, so the questions ask for strength
  in words and the maker confirms.
- **Valves** for coffee and other degassing pouches: none of the research covered them. Add a question only after a
  maker says it matters.
- **Pantone and proofing**: research mentions colour standards in passing. Add them once a maker confirms they matter.
- **What goes in it lists** are common product categories chosen for each kind, not taken from a standard. Check them
  against real enquiries and change them as buyers use them.
- The research came mostly from supplier pages, so the optional questions are a starting point to check against real
  quotes.
