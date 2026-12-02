#!/usr/bin/env node
/**
 * Builds src/data/box-makers-bangalore.json for /lp/box-makers from the research export.
 *   node scripts/build-box-makers.mjs path/to/platform_bangalore.json
 * Keeps only makers marked listing_status "list" and only the fields the page shows.
 * Emails, internal flags, call priority and names or numbers from private notes/quotes are left out.
 */
import fs from "node:fs";
import path from "node:path";

const input = process.argv[2];
if (!input) { console.error("Usage: node scripts/build-box-makers.mjs platform_bangalore.json"); process.exit(1); }
const raw = JSON.parse(fs.readFileSync(input, "utf8"));
const out = path.resolve(path.dirname(new URL(import.meta.url).pathname), "../src/data/box-makers-bangalore.json");

/* Google Maps pins (locality, city, lat, lng) per maker from the platform pipeline's places data. */
const PINS = JSON.parse(fs.readFileSync(path.resolve(path.dirname(new URL(import.meta.url).pathname), "box-maker-pins.json"), "utf8")).pins;
/* Where the Maps pin is an office but the address names the factory elsewhere, use the factory. */
const FACTORY = { 3: ["Bommasandra", 12.8167, 77.6783] };
/* WhatsApp numbers Snaplogo has confirmed with the maker, used when the export has none. */
const WHATSAPP = { 32: "+91 78929 44100" };
/* Fallback locality centres (by rank100) for makers without a pin. */
const AREAS = {
  1: ["Hosur (Zuzuvadi)", 12.775, 77.787], 2: ["Hosur (Belagondapalli)", 12.735, 77.86], 3: ["Bommasandra", 12.8167, 77.6783],
  4: ["Tavarekere", 12.94, 77.39], 5: ["Hosur (SIDCO)", 12.73, 77.83], 6: ["Kachohalli", 13.01, 77.43], 7: ["Chikkabanavara", 13.08, 77.5],
  8: ["Kumbalgodu", 12.897, 77.43], 9: ["Rajajinagar", 12.9916, 77.552], 11: ["Peenya", 13.0285, 77.5197], 12: ["Jigani", 12.786, 77.641],
  13: ["Bommasandra", 12.8167, 77.6783], 14: ["JP Nagar", 12.875, 77.585], 15: ["Kamakshipalya", 12.983, 77.52], 16: ["Rajajinagar", 12.9916, 77.552],
  17: ["Electronic City", 12.835, 77.66], 18: ["Bommanahalli", 12.9, 77.623], 19: ["Peenya", 13.017, 77.5], 20: ["Kachohalli", 13.01, 77.43],
  21: ["Machohalli", 12.99, 77.43], 22: ["Jigani", 12.786, 77.641], 24: ["Tavarekere", 12.94, 77.39], 25: ["Rajajinagar", 12.9916, 77.552],
  27: ["Hongasandra", 12.9, 77.625], 28: ["Sudhama Nagar", 12.955, 77.59], 29: ["Magadi Road", 12.99, 77.47], 30: ["Hosur (Kagganur)", 12.74, 77.82],
  31: ["Kumbalgodu", 12.897, 77.43], 32: ["Kachohalli", 13.01, 77.43], 34: ["JP Nagar", 12.91, 77.588], 36: ["Chikkabanavara", 13.08, 77.505],
  37: ["Virgo Nagar", 13.03, 77.72], 38: ["Kadabagere", 12.99, 77.44], 39: ["Hosur", 12.74, 77.83], 41: ["Kengeri", 12.89, 77.45],
  43: ["Bommanahalli", 12.9, 77.623], 45: ["Peenya", 13.0, 77.51], 46: ["Peenya", 13.0285, 77.5197], 47: ["Harohalli", 12.68, 77.47],
  48: ["Magadi Road", 12.995, 77.415], 49: ["Banashankari", 12.935, 77.56], 50: ["Bommanahalli", 12.9, 77.623], 51: ["Bommanahalli", 12.895, 77.63],
  52: ["Bommasandra", 12.8, 77.66], 53: ["Kachohalli", 13.01, 77.43], 54: ["Dobbaspet", 13.233, 77.345], 55: ["Bommanahalli", 12.895, 77.63],
  56: ["Bommasandra", 12.8167, 77.6783], 63: ["Jigani", 12.786, 77.641], 96: ["Doddaballapura", 13.29, 77.54],
};
const TYPE = { mailer: "mailer", shipping_carton: "shipping", mono_carton: "mono", rigid_box: "rigid", food_box: "food", tray_sleeve: "tray_sleeve", die_cut_other: "die_cut", inserts_partitions: "inserts", paper_bag: "paper_bag", paper_tube: "paper_tube" };
const FINISH = { lamination_matte: "matte", lamination_gloss: "gloss", spot_uv: "uv", foil: "foil", emboss_deboss: "emboss", varnish: "varnish", velvet_soft_touch: "soft", window: "window", lamination_unspecified: "lam" };
const PRINTS = new Set(["offset", "flexo", "digital", "screen", "uv"]);

/* From build_platform_site.py (extraction notes of 2 Dec 2026). */
const SOLICITED_IDS = new Set([1, 2, 4, 8, 9, 16, 17, 18, 19, 20, 29, 32, 34, 45, 63]);
const ADVANCE_COMPLAINTS = new Set([2, 3, 11]);
const BOX_WORD = { mailer: "mailer boxes", shipping_carton: "shipping cartons", mono_carton: "mono cartons", rigid_box: "rigid boxes", die_cut_other: "die-cut boxes", food_box: "food boxes", paper_bag: "paper bags" };
/** "Startup friendly" from published terms: a stated minimum of 500 or less plus design help (stated, or confirmed by buyers). */
function startupTerms(r, rank) {
  const warn = (r.review_warnings ?? []).map(w => w.marker);
  if (ADVANCE_COMPLAINTS.has(rank) || /\badvance\b/i.test(r.reviews?.complaints ?? "") || r.large_runs || warn.includes("Advance not honoured") || warn.includes("Not for small orders")) return null;
  const stated = (r.box_types ?? []).filter(b => b.moq?.value).map(b => [b.moq.value, b.type]);
  if (r.moq_general?.value) stated.push([r.moq_general.value, null]);
  const small = stated.filter(x => x[0] <= 500);
  const helps = r.design_help?.text || (r.review_markers ?? []).some(m => m.marker === "Helps with design");
  if (!small.length || !helps) return null;
  const [v, t] = small.reduce((a, b) => (b[0] < a[0] ? b : a));
  return `Their published minimum is ${v.toLocaleString("en-IN")} pcs${BOX_WORD[t] ? " for " + BOX_WORD[t] : ""}, and they help with box design`;
}
const isPublic = src => typeof src === "string" && /^https?:\/\//.test(src);
const text = v => (typeof v === "string" && v.trim() ? v.trim() : null);
const num = v => (v == null || v === "" || Number.isNaN(+v) ? null : +v);
const stated = (o, keys = ["text"]) => (o && keys.some(k => o[k] != null && o[k] !== "") ? o : null);
const digits = p => String(p).replace(/\D/g, "");
const mobile = p => { const d = digits(p).replace(/^(91|0)(?=\d{10}$)/, ""); return /^[6-9]\d{9}$/.test(d) ? d : null; };
const fmtPhone = p => { const m = mobile(p); if (m) return `+91 ${m.slice(0, 5)} ${m.slice(5)}`; const d = digits(p).replace(/^91/, "").replace(/^0/, ""); return d.length >= 8 ? `+91 ${d.replace(/^80/, "80 ")}` : null; };
const proxy = p => (p && p.proxy ? p : null);
/* IndiaMART desk numbers route to an IndiaMART call desk, not the maker (extraction spec rule 5): never shown as contacts. */
const DESK = ["8037", "8045", "8046", "8047", "8048", "8069", "7942", "7949"];
const isDesk = p => DESK.some(d => digits(p).replace(/^(91|0)/, "").startsWith(d));

const quotes = [];
const makers = [];
for (const r of raw) {
  const rank = +r.rank100;
  for (const p of r.price_log ?? []) {
    const t = TYPE[p.box_type];
    if (t && num(p.price_per_box)) quotes.push({ t, spec: p.spec, qty: num(p.qty), price: +p.price_per_box, date: p.date });
  }
  if (r.listing_status !== "list") continue;
  const pin = PINS[String(rank)];
  const area = FACTORY[rank] ?? (pin ? [pin.city === "Bengaluru" ? pin.locality : `${pin.locality}, ${pin.city}`, pin.lat, pin.lng] : AREAS[rank]);
  if (!area) throw new Error(`No pin or locality for ${r.firm} (rank ${rank}); add it to box-maker-pins.json or AREAS`);
  const types = [], other = [];
  for (const b of r.box_types ?? []) {
    const t = TYPE[b.type];
    if (!t) { if (text(b.note)) other.push(b.note.trim()); continue; }
    if (types.some(x => x.t === t)) continue;
    const v = num(b.moq?.value);
    types.push({ t, ...(v ? { moq: { v, text: b.moq.text, src: b.moq.src } } : {}) });
  }
  const moqEst = {};
  for (const [k, p] of Object.entries(r.moq_proxy ?? {})) {
    const t = TYPE[k];
    if (t && p && num(p.point)) moqEst[t] = { v: +p.point, lo: num(p.low) ?? +p.point, hi: num(p.high) ?? +p.point, conf: p.confidence, basis: p.basis };
  }
  const g = num(r.moq_general?.value);
  const methods = (r.printing?.methods ?? []).filter(m => PRINTS.has(m));
  const pp = proxy(r.printing_proxy), lp = proxy(r.lead_proxy), pay = proxy(r.payment_proxy), fp = proxy(r.founded_proxy), yp = proxy(r.ply_proxy);
  const lt = r.lead_time ?? {};
  const dm = r.decision_maker ?? {};
  const c = r.contacts ?? {};
  const phones = (c.direct_phones ?? []).filter(p => !isDesk(p)).map(fmtPhone).filter(Boolean);
  const whatsapp = [...(c.whatsapp ?? []), ...(c.direct_phones ?? []), ...(WHATSAPP[rank] ? [WHATSAPP[rank]] : [])].filter(p => !isDesk(p)).map(mobile).filter(Boolean);
  const label = m => ({ name: m.marker, n: m.count ?? (m.quotes ?? []).length, quotes: (m.quotes ?? []).map(q => ({ d: q.date, t: q.text })) });
  makers.push({
    id: rank, name: r.firm, area: area[0], lat: area[1], lng: area[2], addr: text(c.address), summary: text(r.summary),
    specialisation: r.specialisation ?? [], trust: r.trust_markers ?? [], types, other,
    ...(g ? { moqGeneral: { v: g, text: r.moq_general.text, src: r.moq_general.src } } : {}), moqEst,
    print: methods.length ? { methods, src: r.printing.src } : null,
    printEst: !methods.length && pp ? { methods: pp.methods.filter(m => PRINTS.has(m)), basis: pp.basis } : null,
    fin: [...new Set((r.finishes ?? []).map(f => FINISH[f.finish]).filter(Boolean))],
    ply: r.materials?.ply?.length ? r.materials.ply : null, plyEst: yp ? { ply: yp.ply, basis: yp.basis } : null,
    machines: (r.machines ?? []).map(m => m.name).filter(Boolean),
    lead: lt.days_min || lt.days_max || text(lt.text) ? { min: num(lt.days_min), max: num(lt.days_max), text: text(lt.text), src: lt.src } : null,
    leadEst: lp ? { min: lp.min, max: lp.max, conf: lp.confidence, basis: lp.basis } : null,
    pay: stated(r.payment_terms) ? { text: r.payment_terms.text, src: r.payment_terms.src } : null,
    payEst: pay ? { text: pay.text, basis: pay.basis } : null,
    samples: text(r.sample_policy?.text), design: text(r.design_help?.text), delivery: text(r.delivery?.text),
    certs: (r.certifications ?? []).map(x => x.name + (x.status === "claimed" ? " (claimed)" : "")),
    clients: (r.brands_claimed ?? []).map(b => b.name),
    founded: num(r.founded?.year) ? { y: +r.founded.year, src: r.founded.src } : null,
    foundedEst: fp ? { y: fp.year, basis: fp.basis } : null,
    contact: text(dm.name) && isPublic(dm.src) ? [dm.name, dm.role].filter(Boolean).join(", ") : null,
    phones: [...new Set(phones)].slice(0, 3), whatsapp: [...new Set(whatsapp)].slice(0, 1),
    website: text(r.website), maps: text(r.google?.maps_link),
    /* Ranking v1 inputs (build_platform_site.py): own photos, a named contact (any source; only a yes/no ships), plain-only printing. */
    ownPhotos: (r.photos ?? []).filter(p => p.own_work === "likely").length + (r.maps_photos ?? []).filter(p => p.kind === "product" || p.kind === "machine").length,
    hasContact: Boolean(text(dm.name)), plainOnly: JSON.stringify(r.printing?.methods ?? []) === '["none"]',
    photos: [
      ...(r.photos ?? []).filter(p => p.own_work !== "stock" && p.url).map(p => ({ url: p.url, shows: p.shows, by: "site" })),
      ...(r.maps_photos ?? []).filter(p => p.url).map(p => ({ url: p.url, shows: p.shows, by: "maps", author: p.author })),
    ].slice(0, 8),
    seen: r.photo_capability_seen ?? [],
    rating: num(r.google?.rating) ?? 0, reviews: num(r.google?.reviews) ?? 0, solicited: SOLICITED_IDS.has(rank), startupTerms: startupTerms(r, rank),
    chips: (r.review_markers ?? []).map(label), warns: (r.review_warnings ?? []).map(label),
    praise: text(r.reviews?.praise), complaints: text(r.reviews?.complaints),
    prices: (r.price_log ?? []).filter(p => num(p.price_per_box)).map(p => ({ item: p.spec, t: TYPE[p.box_type] ?? null, qty: num(p.qty), price: +p.price_per_box, date: p.date })),
    quoted: (r.price_log ?? []).length > 0 || JSON.stringify(r).includes('"snaplogo_quote"'),
    smallOrders: text(r.small_orders), largeRuns: text(r.large_runs),
  });
}
makers.sort((a, b) => a.id - b.id);
fs.writeFileSync(out, JSON.stringify({ source: path.basename(input), makers, quotes }, null, 0) + "\n");
console.log(`Wrote ${makers.length} makers and ${quotes.length} quotes to ${path.relative(process.cwd(), out)}`);
