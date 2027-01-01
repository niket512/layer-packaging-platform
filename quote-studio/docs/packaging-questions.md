# Packaging project questions: research and how to add a kind

The buyer answers one set of questions for each packaging kind, on the project page and in the WhatsApp sheet.
Only two are required in every kind: **What goes in it** and **How many**. The others are optional but shown, so the
maker gets the details it needs to quote.

The questions live in `web/shared/project-questions.json`. They are preloaded with the page; no AI writes them.

## Adding a new packaging kind

1. Add the kind to `web/shared/categories.json`.
2. Research what a maker needs to quote it. Use supplier spec sheets, RFQ checklists and packaging guides. Note the
   sources below, and do not copy prices, minimum orders or capacities into the questions.
3. Write 3–5 optional questions in `web/shared/project-questions.json`, under the kind's key. Each question is
   `{key, label, type, hint?, options?}`. Labels under 60 characters, hints under 60, `choice` needs 2–8 options.
4. Run `python3 -m unittest tests.test_project_fields` from `backend/`. It fails until the new kind has questions.
5. Add the research sources for the kind under "Sources" below.

Never ask for prices, minimum order quantities, lead times or a maker's name in these questions.

## Research and the questions it produced

### Boxes (folding carton, mailer, shipping, rigid)
Sources: paperindex folding-carton RFQ checklist; retail-insider rigid box guide; a corrugated mailer RFQ guide (ecoenclose, vistaprint).
- Inside size with contents, since the box is measured from what it holds.
- Box style (tuck-end, auto-bottom, sleeve, mailer, lid and base).
- Board or material (E or B flute, SBS, greyboard with paper wrap).
- Print coverage (none, logo, full colour).
- Finish (matte or gloss lamination, embossing, soft-touch).

### Paper bags
Sources: paperindex paper-bag RFQ guidance; customboxmakers and dnpackaging bag specs.
- Size with width, height and gusset.
- Handle type and how it is attached.
- Paper and weight (kraft or art paper, gsm).
- Print coverage and finish (lamination or varnish).

### Paper tubes
Sources: Sonoco storage and mailing tubes; Uline tube specs; Vivopak custom paper cylinders.
- Inside diameter and length.
- End closure (folded, plastic caps, paper caps).
- Wall thickness.
- Print on the outside, and finish or interior lining.

### Pouches
Sources: Vistaprint and EcoEnclose pouch guides; Webstaurant stand-up pouch spec; makestickers pouch materials.
- Size (width and height).
- Pouch style (stand-up, flat, zip top, tear notch).
- Film or material, and the barrier needed (moisture, oxygen, light).
- Print coverage.

### Jars
Sources: Oberk glass jar listings (neck finish, capacity); USDA closures handout; containerandpackaging glass jars.
- Capacity (oz or ml).
- Neck finish, which must match the closure.
- Glass or plastic.
- Lid or closure and liner; whether caps are included.
- Decoration.

### Labels
Sources: Consolidated Label quote form; Avery quote guidance; Formax and Fineline label specs.
- Size and shape (rectangle, round, die-cut).
- Label material (paper, waterproof polypropylene).
- Adhesive for the surface and temperature.
- Finish (gloss or matte lamination, UV varnish).

### Bottles
Sources: Amcor rigid packaging stock catalogue; Thermo Fisher bottle and closure specs; Berlin Packaging spirits brochure.
- Capacity (nominal and brim).
- Neck finish, which must match the closure.
- Material (PET, HDPE, glass, PPCO).
- Closure type and liner.
- Print or label.

### Other
Standard questions for a kind the list does not name: size, material, print, finish, and anything else the maker should know.

## Known gaps
- Colour specifications (Pantone targets, tolerance, proofing) came up only in passing in the research. Add them once a
  maker confirms they matter for a kind.
- The research came mostly from supplier pages, so the optional questions are a starting point. Check them against
  real quotes and change them as makers ask for more or less.
