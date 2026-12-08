"""One chat turn: apply a chip/form answer or free text (+ images) to the brief, then ask the next question.

The spec engine decides what to ask and which options to show, so options are always valid.
The LLM (when a key is set) reads free text and images, proposes field updates and writes a short
acknowledgement; the app appends the next question itself.
"""
import json
import re

import llm
import spec

QUESTION = re.compile(r"\?\s*$|^\s*(what|why|how|which|when|can|could|should|is|are|does|do|will|difference|explain|"
                      r"tell me|kya|kaise|kaunsa)\b", re.I)
AFFIRM = re.compile(r"^\s*(yes|yeah|yep|ok|okay|sure|sounds good|go ahead|fine|that works|perfect|haan|ha|theek hai)\W*$", re.I)
UNSURE = re.compile(r"^\s*(skip|not sure|don'?t know|no idea|later|pata nahi|nahi pata|no)\W*$", re.I)
SMALLTALK = re.compile(r"^\s*(hi|hello|hey|thanks|thank you|thx|great|cool|nice)\W*$", re.I)


def ai_reason(text, images, rule_changed):
    """When the AI is worth a call. Everything else runs on rules, so AI use stays rare."""
    if images:
        return "image"
    t = (text or "").strip()
    if not t or SMALLTALK.match(t) or AFFIRM.match(t) or UNSURE.match(t):
        return None
    if QUESTION.search(t):
        return "question"
    if not rule_changed and len(t) >= 4:
        return "not understood"
    return None

SYSTEM = """You are the assistant inside Snaplogo's Box Studio. Snaplogo connects Indian D2C brands with box \
factories. You help a brand describe a custom box so factories can price it instantly.

Style: warm, brief, plain English (no jargon unless the brand uses it). At most 60 words. Indian context (₹, mm/cm/inches).
Never state or guess prices: the studio panel shows prices from factory rate cards. If asked about price, say the
estimate on the right updates as the spec fills in. Never invent sizes or quantities the brand did not give.

Return ONLY a JSON object:
{
 "reply": "1-2 sentences on what you understood or saw, or answering the brand's question. Do NOT ask the next question (the app adds it) and do not claim you changed settings or colours.",
 "updates": {"<field>": <value>, ...},
 "images": [{"index": 0, "kind": "product|logo|reference_box|sketch|other", "description": "short", "updates": {...}}],
 "brand_colour": "#RRGGBB or null (main colour of a logo, if one is attached)"
}

Fields you may set (omit anything not stated or clearly visible):
- product_name: short text, e.g. "Vitamin C serum, 30 ml dropper bottle"
- category: one of skincare, food, candles, apparel, electronics, jewellery, books, other
- items_per_box: integer
- product_dims: [L, W, H] in mm, the product's own size with wrapping (convert cm ×10, inches ×25.4)
- inner_dims: [L, W, H] in mm, only when the brand gives the box's inside size
- weight_band: lt0.5 | 0.5-2 | 2-7 | 7-15 | gt15  (packed box, kg)
- fragility: low | medium | high
- usage: courier | retail | gift | bulk
- style: mailer | rsc | hsc | fol | telescope | tray | tuck_end | crash_lock | sleeve
  (rsc = regular slotted shipping carton; hsc = open top; fol = full-overlap flaps; telescope = lid and base;
   tuck_end = printed product box; crash_lock = product box with self-locking bottom; sleeve = open-ended tube)
- features: [window, handle_holes, tear_strip, vents]   (things cut into the box)
- strength: standard | medium | heavy | extra_heavy ;  stacking: none | light | medium | heavy
- design_status: new | repeat | modified   (repeat = reorder of an existing design) ;  order_frequency: one_time | monthly | quarterly
- quantity: integer number of boxes
- quantity_breaks: [int, int, int]
- ply: 3 | 5 | 7 ;  flute: E | B | C | BC ;  board_colour: kraft | white
- print_look: none | logo | full   (logo = logo/text in 1-2 colours; full = full-colour design)
- print_colours: integer 0-4 ;  print_sides: outside | both
- finish: none | matte_lam | gloss_lam | varnish ;  extras: [spot_uv, foil]
- insert: none | partition | insert
- city: text ;  pincode: 6 digits ;  needed_in_days: integer (0 = flexible)
- artwork: none | logo | draft | print_ready ;  sample: none | plain | printed ;  notes: text

Images: classify each attached image. For a product photo, describe it and set product_name, category, fragility,
items_per_box if visible; estimate product_dims ONLY if a scale reference is visible, and say it is an estimate.
For a logo, set artwork "logo" and brand_colour. For a reference box, infer style, print_look, finish, board_colour."""


PURPOSE_SLOTS = ("purpose", "recommend")


def _llm_turn(brief, history, text, images, next_q, estimate_line, purpose_only=False):
    eff, sug = spec.effective(brief)
    state = {k: v for k, v in spec.values(brief).items()}
    ctx = (f"Current brief (fields the brand set): {json.dumps(state)}\n"
           f"App suggestions for unset fields: {json.dumps({k: v[0] for k, v in sug.items()})}\n"
           f"Question the app will ask next: {next_q}\n"
           f"Price estimate shown in the panel: {estimate_line or 'not ready yet'}\n"
           + (f"You speak for one factory, {brief.get('maker_name')}. It makes only these styles: "
              f"{', '.join(brief.get('maker_styles') or [])}; prints: {', '.join(brief.get('maker_prints') or [])}. "
              "Never promise anything else; if asked, say the app will suggest what they can make."
              if brief.get("maker_id") else ""))
    if purpose_only:
        ctx += ("\nThe brand is telling you what the box is for. Set ONLY usage (courier | retail | gift | bulk), "
                "plus category/product_name if stated. Do not change the box and do not suggest boxes: the app "
                "recommends from the factory's rate card.")
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "system", "content": ctx}]
    for m in history[-6:]:
        if m.get("text"):
            msgs.append({"role": m["role"], "content": m["text"][:1500]})
    content = [{"type": "text", "text": text or "(The brand attached image(s) without text.)"}]
    for im in images:
        content.append({"type": "image_url", "image_url": {"url": im["data_url"], "detail": "low"}})
    msgs.append({"role": "user", "content": content})
    out, used = llm.chat_json(msgs)
    return out, used


def turn(brief, history, text="", images=None, action=None, estimate_line=None, fit=None, unmade=None):
    """Mutates brief. Returns {reply, changed, options, slot, findings, llm, error}."""
    images = images or []
    pending = brief.get("pending_slot")
    changed, findings, ack, err, used = [], [], "", None, None

    if action:
        slot, value = action.get("slot"), action.get("value")
        if value == "__edit__":
            ack = "Sure. Tell me what to change, or edit any line in the Spec tab on the right."
        elif value == "__upload__":
            ack = "Tap the paperclip to attach your logo (PNG or JPG). I'll put it on the 3D preview."
        elif slot == "image_kind":
            ack = _apply_image_kind(brief, value)
        else:
            changed += spec.apply_action(brief, slot, value)

    reason = None
    if text and not images and pending and (AFFIRM.match(text) or UNSURE.match(text)):
        _eff, sug = spec.effective(brief)
        key = {"style": "style", "insert": "insert", "finish": "finish"}.get(pending)
        if AFFIRM.match(text) and key and key in sug:            # "yes" accepts the suggestion on screen
            changed += spec.set_fields(brief, {key: sug[key][0]}, "user")
        elif UNSURE.match(text) and pending not in ("product", "size", "quantity", "style", "look", "review"):
            brief.setdefault("skipped", []).append(pending)       # "not sure" skips an optional question
        text = ""
    if text or images:
        rule_updates = spec.parse_text(text, pending) if text else {}
        nounit = rule_updates.pop("_dims_nounit", None)
        if nounit:
            brief["unit_check"] = nounit
        changed += spec.set_fields(brief, rule_updates, "rules")
        reason = ai_reason(text, images, changed)
        if reason and llm.available():
            try:
                q_next = spec.question(spec.next_slot(brief, fit), brief)
                out, used = _llm_turn(brief, history, text, images, q_next, estimate_line,
                                      purpose_only=pending in PURPOSE_SLOTS)
                ups = out.get("updates") or {}
                if pending in PURPOSE_SLOTS:          # here the AI only reads the purpose; the rate card picks boxes
                    ups = {k: v for k, v in ups.items() if k in ("usage", "category", "product_name")}
                    out["reply"] = ""
                changed += spec.set_fields(brief, ups, "chat")
                for f in out.get("images") or []:
                    i = f.get("index", 0)
                    if not isinstance(i, int) or not 0 <= i < len(images):
                        continue
                    kind = f.get("kind", "other")
                    im = images[i]
                    im["kind"], im["analysis"] = kind, f.get("description", "")
                    changed += spec.set_fields(brief, f.get("updates") or {}, "image")
                    if kind == "logo":
                        brief.setdefault("assets", {})["logo"] = im["url"]
                        changed += spec.set_fields(brief, {"artwork": "logo"}, "image")
                    findings.append({"url": im["url"], "kind": kind, "description": im["analysis"]})
                bc = str(out.get("brand_colour") or "").strip().lstrip("#")
                if re.fullmatch(r"[0-9a-fA-F]{6}", bc) and not brief.get("brand_colour"):
                    brief["brand_colour"] = "#" + bc.upper()
                ack = (out.get("reply") or "").strip()
            except llm.LLMError as e:
                err = str(e)
        if images and not findings:
            brief["pending_images"] = [im["url"] for im in images]
        for im in images:
            brief.setdefault("assets", {}).setdefault("images", []).append(
                {"url": im["url"], "kind": im.get("kind"), "analysis": im.get("analysis")})

    changed = list(dict.fromkeys(changed))
    if action and action.get("slot") == "start" and not ack:
        ack = spec.start_ack(brief)
    quiet = (action and action.get("slot") in ("essentials", "change", "recommend")) or (brief.get("unit_check") and not changed)
    if not ack and not quiet:
        ack = _template_ack(brief, changed, text)

    # unclassified images (no LLM): ask what they are
    if brief.get("pending_images"):
        slot = "image_kind"
        q = "What is this image?"
        opts = {"slot": "image_kind", "kind": "chips", "items": [
            {"label": "My logo, put it on the box", "value": "logo"},
            {"label": "The product", "value": "product"},
            {"label": "A box I like", "value": "reference"}]}
    else:
        slot = spec.next_slot(brief, fit)
        q = spec.question(slot, brief)
        opts = spec.options(slot, brief)
    brief["pending_slot"] = slot
    # what was just asked that this factory doesn't make, said plainly (a line the question already says is dropped)
    no = [x for x in (unmade(brief, changed) if unmade and changed else []) if x.split(" ", 1)[-1].split(".")[0] not in q]
    if no:
        ack = (ack + "\n\n" if ack else "") + " ".join(no)
        who = brief.get("maker_name")
        if who and q.startswith(who + " ") and ". " in q:     # the question's own "X doesn't make …" said it already
            q = q.split(". ", 1)[1]
    reply = (ack + "\n\n" + q).strip() if ack else q
    return {"reply": reply, "changed": changed, "options": opts, "slot": slot, "findings": findings,
            "llm": bool(used), "model": used, "error": err, "ai_reason": reason if used else None}


def _apply_image_kind(brief, kind):
    urls = brief.pop("pending_images", []) or []
    if not urls:
        return ""
    for im in (brief.get("assets") or {}).get("images", []):
        if im["url"] in urls:
            im["kind"] = kind
    if kind == "logo":
        brief.setdefault("assets", {})["logo"] = urls[-1]
        spec.set_fields(brief, {"artwork": "logo"}, "user")
        return "Your logo is on the lid in the 3D preview. You can switch the box colour under the preview."
    if kind == "product":
        return "Thanks, that helps. Factories will see the photo with your brief."
    return "Noted. Factories will see it as a reference for the look you want."


def _template_ack(brief, changed, text):
    v = spec.values(brief)
    if not changed:
        if text:
            return "I didn't catch a box detail in that. You can pick an option below or type it, e.g. \"25 x 18 x 8 cm, 1000 boxes\"."
        return ""
    parts = []
    for k in changed:
        if k in ("quantity_breaks",):
            continue
        if k == "product_name":
            parts.append(v[k])
        else:
            parts.append(f"{spec.FIELDS[k].lower()} {spec.describe(k, v.get(k))}")
    return "Noted: " + "; ".join(parts) + "." if parts else ""


def greeting(brief):
    slot = spec.next_slot(brief)
    brief["pending_slot"] = slot
    who = brief.get("maker_name")
    hello = (f"Hi! I'm the box assistant for **{who}**. I'll get you an instant price in about three taps, "
             f"then {who} confirms it." if who else
             "Hi! I'll get you an instant price for your boxes in about three taps, then send it to "
             "factories for confirmed quotes.")
    return {"reply": hello + "\n\n" + spec.question(slot, brief),
            "options": spec.options(slot, brief), "slot": slot}
