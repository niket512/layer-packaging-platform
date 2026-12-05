# Image understanding: the decision (after research and debate)

Debate files:
- `idebate_A.md`, `idebate_B.md`, `idebate_C.md`;
- each has a "## Critique round" at its end, with that advocate's final design.

All three converged on what follows. Where they differed, the majority view is taken.

## 1. Vision call: new `backend/vision.py`
- **The call:** one call per chat message, covering both photos.
  - Model gpt-4.1-mini, falling back to gpt-4o-mini, through `llm.chat_json`.
  - Use the stored 1280 px image at `detail: "high"`, with a `json_object` response.
  - Log usage. It costs about ₹0.13 a photo.
  - Time out at 15 s.
- **The schema:** the server checks every id and allowed value against our lists and drops anything unknown.
  - The model gives no confidence field and no size measured from the pixels.
  ```
  {"images":[{"kind":"product|box|product_and_box|screenshot|logo|other",
              "usecase_id": "<an id from usecases.json or null>", "name": "<item in 1-4 words>",
              "count": <int or null>, "material": "glass|ceramic|metal|plastic|paper|fabric|other|null", "fragile": bool,
              "read": {"text": "<numbers/words printed in the image, e.g. '200 ml', '30 x 20 cm'>", "from": "label|ruler|listing|sketch|null"},
              "size_class": "phone|book|shoebox|large|null",     # unlisted products only
              "box": {"family": "<FAMILIES key>|null", "design": "<design code>|null", "print_look": "none|logo|full|null",
                      "finish": "none|gloss_lam|matte_lam|varnish|null", "board_colour": "kraft|white|null",
                      "not_made": ["rigid box", "magnetic closure", ...]} | null,
              "colour_hex": "#rrggbb|null"}]}
  ```
- **Confidence** comes from the server, never the model.
  - "From your photo" applies to what was identified.
  - Size is "From your photo" only when `read.text` gave a number.

## 2. Image kinds handled now
- Product, box, product + box, listing screenshot, and other (irrelevant).
- **Logo:** later. For now its `colour_hex` goes in as a note for the factory: "Logo noted".
- **Sketch or dieline:** later. If numbers are written on it, they are used the same way as `read.text`.

## 3. Size
In this order:
1. The brand's typed numbers.
2. Numbers printed in the photo (`read.text`). These go through `level_product.answers_from_text` to a preset variant. When no preset fits, they become the brand's own item size (`my_dims`), tagged "From your photo".
3. The product's preset, tagged "Typical".

Rules:
- Pixel geometry never sets the size of a listed product.
- An unlisted product goes through the existing `nearest_by_ai` / `other_product` path. It uses `size_class` as the variant, tagged "Estimated".
- Box size and weight are computed as today.

## 4. Merge with the product path
- In `backend/ask.py`, remove the early return in `_product_path` when there are images.
- With images, run the vision call first, then feed `usecase_id` plus a made-up text through the existing product path. The text is built from `name`, `read.text` and `count`.
- **Prefill:** product, count, fragile (glass or ceramic means fragile), and the size variant only when read from the photo.
- **Typed words beat the photo:** text wins on product and numbers; the photo wins on the box look.
- **New field source `photo`:** it ranks above preset and below the brand's own entries (`user` / `chat`). Store it so the tags can show.
- **Tags on "Your box":**
  - "From your photo" on product/count, and on size only when it was read;
  - "Typical" on a preset size;
  - "Estimated" on an unlisted product.
- Undo works as today.

## 5. Box photos
- **Box plus a known product:** the product path with the design pinned to the closest design in that family. When unsure, use the family's main design.
  - That box card's tag reads "★ Recommended · like your photo".
  - Print look, finish and board colour are set from the photo.
- **Box only:** the box-type path, with family, design and look set. The answer line asks "What goes in it?", and the brand types the answer.
- **A style we don't make:** "We don't make rigid boxes. Closest: lid-and-base box."
  - It reuses the existing `UNSUPPORTED` and `CLOSEST` lists in `ask.py`.
  - The ask is logged to `unmet` for our demand data, as asks are today.

## 6. Confirming: nothing blocks
Answer-line copy, with "Undo" and "Change". Change opens the existing chips.
- **Size read from the photo:** "200 ml candle jars · 4 per box · from your photo"
- **Size not read:** "Candle jars · from your photo · size typical"
- **Unlisted product:** "Ceramic planter · size estimated"
- **Box photo:** "Mailer box · full colour, matte · like your photo"
- **Two different products:** "Which one is this box for?" with a chip per product, then the product path for the one chosen.
- **The "Your box" summary**, when a photo started it, is prefixed "From your photo: …", using the existing summary line.

## 7. Failures
- **Busy:** "Looking at your photo…" shows on the answer line while the call runs.
- **Timeout (15 s) or an irrelevant photo:** "Couldn't spot a product or box. What do you ship?"
- **No API key:** "Photos need our AI, which is off here. Type what you ship." The photo is still saved.
- **Junk JSON or an invalid id:** drop it and fall back to the irrelevant-photo line.

## 8. Tests (no API calls)
- Stub `llm.chat_json` with fixture JSON for each kind. Cover:
  - product with a label, product without a label, product + box, box only, a not-made style;
  - screenshot, irrelevant photo, two products, text that overrides the photo;
  - invalid id, junk JSON, no key and timeout.
- Assert that size is never set without `read`.
