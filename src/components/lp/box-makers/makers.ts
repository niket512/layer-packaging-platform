/**
 * Bengaluru box-maker directory model for /lp/box-makers.
 * Records come from src/data/box-makers-bangalore.json (built by scripts/build-box-makers.mjs).
 * Every figure says whether the maker stated it or it is our estimate; an estimate never hides a maker.
 */
import data from "@/data/box-makers-bangalore.json";

export type BoxTypeId = "mailer" | "shipping" | "mono" | "rigid" | "food" | "tray_sleeve" | "die_cut" | "inserts" | "paper_bag" | "paper_tube";
export type PrintId = "offset" | "flexo" | "digital" | "screen" | "uv";
export type FinishId = "matte" | "gloss" | "uv" | "foil" | "emboss" | "varnish" | "soft" | "window";
export type AreaId = keyof typeof DELIVERY;

export const TYPES: { id: BoxTypeId; name: string; plural: string }[] = [
  { id: "mailer", name: "Mailer box", plural: "mailer boxes" }, { id: "shipping", name: "Shipping carton", plural: "shipping cartons" },
  { id: "mono", name: "Mono carton", plural: "mono cartons" }, { id: "rigid", name: "Rigid box", plural: "rigid boxes" },
  { id: "food", name: "Food box", plural: "food boxes" }, { id: "tray_sleeve", name: "Tray or sleeve", plural: "trays or sleeves" },
  { id: "die_cut", name: "Die-cut or display box", plural: "die-cut or display boxes" }, { id: "inserts", name: "Inserts and partitions", plural: "inserts and partitions" },
  { id: "paper_bag", name: "Paper bag", plural: "paper bags" }, { id: "paper_tube", name: "Paper tube", plural: "paper tubes" },
];
export const TNAME = Object.fromEntries(TYPES.map(t => [t.id, t.name])) as Record<BoxTypeId, string>;
export const TPLURAL = Object.fromEntries(TYPES.map(t => [t.id, t.plural])) as Record<BoxTypeId, string>;
export const CORR = new Set<BoxTypeId>(["mailer", "shipping", "food", "die_cut"]);
export const PRINT: Record<PrintId, string> = { offset: "Offset", flexo: "Flexo", digital: "Digital", screen: "Screen print", uv: "UV print" };
export const PRINT_SUB: Record<PrintId, string> = { offset: "full colour", flexo: "1 to 2 colours", digital: "short runs", screen: "simple art", uv: "UV-cured inks" };
export const FIN: Record<FinishId, string> = { matte: "Matte lamination", gloss: "Gloss lamination", uv: "Spot UV", foil: "Foil stamping", emboss: "Emboss or deboss", varnish: "Varnish", soft: "Soft-touch lamination", window: "Window patch" };
const LAMINATIONS = new Set<FinishId>(["matte", "gloss", "soft"]);
export const DELIVERY = {
  koramangala: ["Koramangala", 12.9352, 77.6245], indiranagar: ["Indiranagar", 12.9784, 77.6408], hsr: ["HSR Layout", 12.9116, 77.6389],
  btm: ["BTM Layout", 12.9166, 77.6101], jayanagar: ["Jayanagar", 12.9308, 77.5838], jpnagar: ["JP Nagar", 12.9063, 77.5857],
  whitefield: ["Whitefield", 12.9698, 77.75], marathahalli: ["Marathahalli", 12.9591, 77.6974], ecity: ["Electronic City", 12.8452, 77.6602],
  malleshwaram: ["Malleshwaram", 13.0035, 77.5643], hebbal: ["Hebbal", 13.0358, 77.597], yelahanka: ["Yelahanka", 13.1007, 77.5963],
  rajajinagar: ["Rajajinagar", 12.9916, 77.552], peenya: ["Peenya", 13.0285, 77.5197],
} as const satisfies Record<string, readonly [string, number, number]>;

/** Where a stated figure came from. */
export function sourceLabel(src: string | null | undefined): string {
  if (!src) return "Stated";
  if (src === "snaplogo_quote") return "Quote to Snaplogo";
  if (src === "our_notes") return "Our call notes";
  if (src.startsWith("google_review")) return "A buyer review";
  if (/^https?:\/\//.test(src)) return "Their website";
  return "Stated";
}

/* ---------- raw records ---------- */
type RawQuote = { d: string; t: string };
type RawLabel = { name: string; quotes: RawQuote[] };
type RawMaker = (typeof data.makers)[number];

/* ---------- runtime model ---------- */
export type Figure = { v: number; lo: number; hi: number; stated: boolean; src?: string; basis?: string; text?: string };
export type Lead = { lo: number | null; hi: number | null; stated: boolean; src?: string; basis?: string; text?: string };
export type ReviewLabel = { name: string; quotes: RawQuote[] };
export type Photo = { url: string; shows: string; by: "site" | "maps"; author?: string };
export type Maker = {
  id: number; name: string; area: string; lat: number; lng: number; addr: string | null; summary: string; about: string | null;
  specialisation: string[]; trust: string[]; types: BoxTypeId[]; other: string[];
  moq: Partial<Record<BoxTypeId, Figure>>;
  print: PrintId[]; printStated: boolean; printBasis: string | null;
  fin: (FinishId | "lam")[]; finStated: boolean;
  ply: number[]; plyStated: boolean; plyBasis: string | null;
  machines: string[]; lead: Lead | null;
  pay: { text: string; stated: boolean; src?: string; basis?: string } | null;
  samples: string | null; design: string | null; delivery: string | null; certs: string[]; clients: string[];
  year: { v: number; stated: boolean; src?: string; basis?: string } | null;
  contact: string | null; phones: string[]; whatsapp: string | null; website: string | null; maps: string | null;
  photos: Photo[]; seen: string[]; rating: number; reviews: number; solicited: boolean;
  chips: ReviewLabel[]; warns: ReviewLabel[]; praise: string | null; complaints: string | null;
  chipNames: string[]; warnNames: string[]; prices: { item: string; t: BoxTypeId | null; qty: number | null; price: number; date: string }[];
  quoted: boolean; smallOrders: string | null; largeRuns: string | null; statedMoqMin: number; startup: "dark" | "outline" | null; startupTerms: string | null;
};

const isType = (t: string): t is BoxTypeId => t in TNAME;
const isPrint = (p: string): p is PrintId => p in PRINT;

function toMaker(r: RawMaker): Maker {
  const types = r.types.map(x => x.t).filter(isType);
  const moq: Partial<Record<BoxTypeId, Figure>> = {};
  const est = r.moqEst as Record<string, { v: number; lo: number; hi: number; conf: string; basis: string } | undefined>;
  const general = (r as { moqGeneral?: { v: number; text: string; src: string } }).moqGeneral;
  for (const x of r.types) {
    if (!isType(x.t)) continue;
    const s = (x as { moq?: { v: number; text: string; src: string } }).moq ?? general;
    const e = est[x.t];
    if (s) moq[x.t] = { v: s.v, lo: s.v, hi: s.v, stated: true, src: sourceLabel(s.src), text: s.text };
    else if (e) moq[x.t] = { v: e.v, lo: e.lo, hi: e.hi, stated: false, basis: e.basis };
  }
  const warns: ReviewLabel[] = r.warns as RawLabel[], chips: ReviewLabel[] = r.chips as RawLabel[];
  const chipNames = chips.map(c => c.name), warnNames = warns.map(w => w.name);
  const statedMoqMin = Math.min(...Object.values(moq).filter(f => f.stated).map(f => f.v), Infinity);
  const print = (r.print?.methods ?? r.printEst?.methods ?? []).filter(isPrint);
  const lead: Lead | null = r.lead
    ? { lo: r.lead.min, hi: r.lead.max ?? r.lead.min, stated: true, src: sourceLabel(r.lead.src), ...(r.lead.text ? { text: r.lead.text } : {}) }
    : r.leadEst ? { lo: r.leadEst.min, hi: r.leadEst.max, stated: false, basis: r.leadEst.basis } : null;
  /* Dark: a startup said so in a review. Outlined: their published terms suit startups (set by the build script, never with an advance complaint). */
  const startupTerms = (r as { startupTerms?: string | null }).startupTerms ?? null;
  const startup = chipNames.includes("Startup friendly") ? "dark" : startupTerms ? "outline" : null;
  return {
    id: r.id, name: r.name, area: r.area, lat: r.lat, lng: r.lng, addr: r.addr, about: r.summary,
    summary: r.specialisation.length ? r.specialisation.join(" · ") + "." : `Makes ${types.map(t => TPLURAL[t]).join(", ")}.`,
    specialisation: r.specialisation, trust: r.trust, types, other: r.other, moq,
    print, printStated: Boolean(r.print), printBasis: r.print ? null : r.printEst?.basis ?? null,
    fin: r.fin as (FinishId | "lam")[], finStated: r.fin.length > 0,
    ply: r.ply ?? r.plyEst?.ply ?? [], plyStated: Boolean(r.ply), plyBasis: r.ply ? null : r.plyEst?.basis ?? null,
    machines: r.machines, lead,
    pay: r.pay ? { text: r.pay.text, stated: true, src: sourceLabel(r.pay.src) } : r.payEst ? { text: r.payEst.text, stated: false, basis: r.payEst.basis } : null,
    samples: r.samples, design: r.design, delivery: r.delivery, certs: r.certs, clients: r.clients,
    year: r.founded ? { v: r.founded.y, stated: true, src: sourceLabel(r.founded.src) } : r.foundedEst ? { v: r.foundedEst.y, stated: false, basis: r.foundedEst.basis } : null,
    contact: r.contact, phones: r.phones, whatsapp: r.whatsapp[0] ?? null, website: r.website, maps: r.maps,
    photos: r.photos as Photo[], seen: r.seen, rating: r.rating, reviews: r.reviews, solicited: r.solicited,
    chips, warns, praise: r.praise, complaints: r.complaints, chipNames, warnNames, prices: r.prices.map(p => ({ ...p, t: p.t && isType(p.t) ? p.t : null })),
    quoted: r.quoted, smallOrders: r.smallOrders, largeRuns: r.largeRuns, statedMoqMin, startup, startupTerms,
  };
}

export const MAKERS: Maker[] = data.makers.map(toMaker);
export const TYPECOUNT = Object.fromEntries(TYPES.map(t => [t.id, MAKERS.filter(m => m.types.includes(t.id)).length])) as Record<BoxTypeId, number>;

/* ---------- search ---------- */
export type Toggles = { startup: boolean; nowarn: boolean; photos: boolean; design: boolean; rated: boolean; quoted: boolean; confirmed: boolean };
export type Filters = { box: BoxTypeId | ""; qty: string; area: AreaId | ""; print: PrintId | ""; fin: FinishId[]; ply: "" | "3" | "5" | "7"; tg: Toggles };
export const TOGGLE_LABELS: Record<keyof Toggles, string> = {
  startup: "Startup friendly", nowarn: "No review warnings", photos: "Has photos of their work", design: "Helps with dieline or design",
  rated: "Rated 4+ on Google, 10+ reviews", quoted: "Has quoted through Snaplogo", confirmed: "Confirmed fits only",
};
export const emptyFilters = (): Filters => ({ box: "", qty: "", area: "", print: "", fin: [], ply: "", tg: { startup: false, nowarn: false, photos: false, design: false, rated: false, quoted: false, confirmed: false } });
export const hasFit = (F: Filters) => Boolean(F.box || +F.qty || F.print || F.fin.length || F.ply);
/** Lowest known minimum across the maker's box types, preferring stated figures. */
export function bestMoq(m: Maker): Figure | null {
  const all = Object.values(m.moq);
  const stated = all.filter(f => f.stated);
  const pool = stated.length ? stated : all;
  return pool.length ? pool.reduce((p, c) => (c.v < p.v ? c : p)) : null;
}
export const moqFor = (m: Maker, box: BoxTypeId | "") => (box ? m.moq[box] ?? null : bestMoq(m));
export const areaName = (area: AreaId | "") => (area ? DELIVERY[area][0] : "");

export function km(m: Maker, area: AreaId | ""): number | null {
  if (!area) return null;
  const d = DELIVERY[area];
  const R = 6371, toR = (x: number) => (x * Math.PI) / 180;
  const dl = toR(m.lat - d[1]), dn = toR(m.lng - d[2]);
  const h = Math.sin(dl / 2) ** 2 + Math.cos(toR(d[1])) * Math.cos(toR(m.lat)) * Math.sin(dn / 2) ** 2;
  return Math.round(2 * R * Math.asin(Math.sqrt(h)) * 1.3 * 10) / 10; // road distance ~1.3x straight line, from the locality centre
}

export type Score = { rating: number; proof: number; quoted: number; complete: number; dist: number; ded: number; total: number; d: number | null };
/** Match score out of 100: rating 25, proof 20, quoted 15, complete profile 25, distance 15, minus review warnings (max 20). */
export function scoreOf(m: Maker, area: AreaId | ""): Score {
  const n = m.solicited ? Math.min(m.reviews, 10) : m.reviews; // solicited-looking reviews: only 10 count
  const adj = (n * m.rating + 15 * 4.2) / (n + 15);
  let rating = Math.max(0, Math.min(1, (adj - 3.5) / 1.5)) * 25;
  if (m.solicited) rating *= 0.7;
  const proof = Math.min(20, (m.photos.length >= 3 ? 5 : m.photos.length ? 2 : 0) + (m.machines.length ? 4 : 0) + (m.contact ? 3 : 0) + (m.clients.length ? 3 : 0) + (m.year ? (m.year.stated ? 2 : 1) : 0) + (m.chipNames.length ? 3 : 0));
  const quoted = m.quoted ? 15 : 0;
  const moqs = Object.values(m.moq);
  const part = (stated: boolean, estimated: boolean) => (stated ? 1 : estimated ? 0.25 : 0);
  const complete = 7 * part(moqs.some(f => f.stated), moqs.length > 0) + 6 * part(Boolean(m.lead?.stated), Boolean(m.lead)) + 6 * (m.pay?.stated ? 1 : 0) + 6 * part(m.printStated, m.print.length > 0);
  const d = km(m, area);
  const dist = d == null ? 7.5 : 15 * Math.max(0, 1 - d / 40);
  const ded = Math.min(20, m.warns.reduce((s, w) => s + (w.name === "Advance not honoured" ? 10 : 6), 0));
  return { rating, proof, quoted, complete, dist, ded, total: Math.max(0, Math.round(rating + proof + quoted + complete + dist - ded)), d };
}

export type Group = "confirmed" | "likely1" | "likely2" | "all";
export type Missing = { text: string; ok: boolean };
export type Result = { m: Maker; group: Group; missing: Missing[]; sc: Score; mo: Figure | null };
export type HideReason = "box" | "moq" | "ply" | `tg:${keyof Toggles}`;
const fmt = (n: number) => Number(n).toLocaleString("en-IN");
const list = (xs: string[]) => xs.join(", ").replace(/, ([^,]*)$/, " or $1");

/**
 * A maker is hidden only by what it states: it doesn't list your box type (or any corrugated box when you pick a ply),
 * or its stated minimum is above your quantity. Printing, finishes or ply it doesn't list make it a likely fit, never hide it.
 */
export function compute(F: Filters, makers: Maker[] = MAKERS) {
  const qty = +F.qty || 0, fit = hasFit(F), shown: Result[] = [], hidden: { m: Maker; why: HideReason }[] = [];
  for (const m of makers) {
    let why: HideReason | null = null;
    const mo = moqFor(m, F.box);
    if (F.box && !m.types.includes(F.box)) why = "box";
    else if (qty && mo?.stated && mo.v > qty) why = "moq";
    else if (F.ply && !m.types.some(t => CORR.has(t))) why = "ply";
    const t = F.tg;
    if (!why && t.startup && !m.startup) why = "tg:startup";
    if (!why && t.nowarn && m.warns.length) why = "tg:nowarn";
    if (!why && t.photos && !m.photos.length) why = "tg:photos";
    if (!why && t.design && !m.design) why = "tg:design";
    if (!why && t.rated && !(m.rating >= 4 && m.reviews >= 10)) why = "tg:rated";
    if (!why && t.quoted && !m.quoted) why = "tg:quoted";
    if (why) { hidden.push({ m, why }); continue; }
    const missing: Missing[] = [];
    if (qty && !mo) missing.push({ text: "minimum order not known", ok: false });
    else if (qty && mo && !mo.stated) missing.push({ text: `minimum likely ~${fmt(mo.v)} (estimate)`, ok: mo.v <= qty });
    if (F.print && !m.print.includes(F.print)) {
      if (m.printStated) missing.push({ text: `${PRINT[F.print].toLowerCase()} not listed (they list ${list(m.print.map(p => PRINT[p].toLowerCase()))})`, ok: false });
      else missing.push({ text: m.print.length ? `printing not stated, likely ${list(m.print.map(p => PRINT[p].toLowerCase()))}` : "printing not stated", ok: false });
    } else if (F.print && !m.printStated) missing.push({ text: `printing not stated, likely ${PRINT[F.print].toLowerCase()}`, ok: true });
    for (const f of F.fin) {
      if (m.fin.includes(f)) continue;
      if (LAMINATIONS.has(f) && m.fin.includes("lam")) missing.push({ text: `lamination listed, ${FIN[f].toLowerCase().replace(" lamination", "")} not specified`, ok: true });
      else missing.push({ text: `${FIN[f].toLowerCase()} ${m.finStated ? "not listed" : "not stated"}`, ok: false });
    }
    if (F.ply && !(m.plyStated && m.ply.includes(+F.ply))) {
      if (m.plyStated) missing.push({ text: `${F.ply} ply not listed (they list ${m.ply.join(", ")} ply)`, ok: false });
      else missing.push({ text: m.ply.length ? `${F.ply} ply not stated, likely ${m.ply.join(", ")} ply` : `${F.ply} ply not stated`, ok: m.ply.includes(+F.ply) });
    }
    let group: Group = "all";
    if (fit) group = !missing.length ? "confirmed" : missing.every(x => x.ok) ? "likely1" : "likely2";
    if (t.confirmed && fit && group !== "confirmed") { hidden.push({ m, why: "tg:confirmed" }); continue; }
    shown.push({ m, group, missing, sc: scoreOf(m, F.area), mo });
  }
  return { shown, hidden, fit };
}

export type SortKey = "best" | "near" | "rating" | "moq" | "lead";
export function sortList(list: Result[], sort: SortKey) {
  const g: Record<Group, number> = { confirmed: 0, likely1: 1, likely2: 2, all: 0 };
  const by: Record<SortKey, (a: Result, b: Result) => number> = {
    best: (a, b) => b.sc.total - a.sc.total,
    near: (a, b) => (a.sc.d ?? 999) - (b.sc.d ?? 999),
    rating: (a, b) => b.m.rating - a.m.rating || b.m.reviews - a.m.reviews,
    moq: (a, b) => (a.mo?.v ?? Infinity) - (b.mo?.v ?? Infinity),
    lead: (a, b) => (a.m.lead?.lo ?? a.m.lead?.hi ?? Infinity) - (b.m.lead?.lo ?? b.m.lead?.hi ?? Infinity) || Number(Boolean(b.m.lead?.stated)) - Number(Boolean(a.m.lead?.stated)),
  };
  return list.slice().sort((a, b) => (sort === "best" ? g[a.group] - g[b.group] : 0) || by[sort](a, b) || a.m.id - b.m.id);
}

/** Things worth asking a maker because they have not stated them. */
export function gapList(m: Maker, F: Filters) {
  const g: string[] = [], mo = moqFor(m, F.box);
  if (!mo?.stated) g.push("minimum order" + (mo ? " (we only estimate it)" : " (not stated)"));
  if (!m.lead?.stated) g.push("lead time" + (m.lead ? " (our estimate)" : " (not stated)"));
  if (!m.pay?.stated) g.push("payment terms (not stated)");
  if (!m.printStated) g.push("printing method (not stated)");
  return g;
}

export function waText(m: Maker, F: Filters) {
  const q = +F.qty;
  const need = F.box || q ? ` I'm looking for ${q ? fmt(q) + " " : ""}${F.box ? TPLURAL[F.box] : "custom boxes"}${F.area ? " delivered to " + areaName(F.area) : ""}.` : "";
  return `Hi, I found ${m.name} on Snaplogo.${need} Could you share your minimum order, lead time and payment terms?`;
}
export const waLink = (m: Maker, F: Filters) => (m.whatsapp ? `https://wa.me/91${m.whatsapp}?text=${encodeURIComponent(waText(m, F))}` : null);
export const telHref = (phone: string) => `tel:${phone.replace(/[^\d+]/g, "")}`;

/** Shared searches travel as allowlisted URL params only. */
export function filtersFromSearch(search: string): Filters {
  const F = emptyFilters();
  const q = new URLSearchParams(search);
  const box = q.get("box"), area = q.get("area"), print = q.get("print"), ply = q.get("ply");
  if (box && box in TNAME) F.box = box as BoxTypeId;
  const qty = Math.floor(+(q.get("qty") ?? ""));
  if (qty > 0 && qty < 10_000_000) F.qty = String(qty);
  if (area && area in DELIVERY) F.area = area as AreaId;
  if (print && print in PRINT) F.print = print as PrintId;
  F.fin = (q.get("fin") ?? "").split(",").filter((f): f is FinishId => f in FIN);
  if ((ply === "3" || ply === "5" || ply === "7") && (!F.box || CORR.has(F.box))) F.ply = ply;
  return F;
}
export function filtersToSearch(F: Filters) {
  const p = new URLSearchParams();
  if (F.box) p.set("box", F.box);
  if (+F.qty) p.set("qty", String(+F.qty));
  if (F.area) p.set("area", F.area);
  if (F.print) p.set("print", F.print);
  if (F.fin.length) p.set("fin", F.fin.join(","));
  if (F.ply) p.set("ply", F.ply);
  const s = p.toString().replace(/%2C/g, ",");
  return s ? `?${s}` : "";
}
export const plyLabel = (ply: number[]) => ply.join(", ").replace(/, (\d)$/, " & $1") + " ply";
