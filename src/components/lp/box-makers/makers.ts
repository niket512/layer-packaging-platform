/**
 * Bengaluru box-maker directory model for /lp/box-makers.
 * Sample makers stand in for the real records until they are imported; every
 * figure carries whether the maker stated it or it is our estimate.
 */

export type BoxTypeId = "mailer" | "ship" | "mono" | "rigid" | "gift" | "display" | "food" | "sleeve" | "tray" | "agar";
export type PrintId = "flexo" | "offset" | "digital" | "screen";
export type FinishId = "matte" | "gloss" | "uv" | "foil" | "emboss" | "varnish";
export type AreaId = keyof typeof DELIVERY;

export const TYPES: { id: BoxTypeId; name: string }[] = [
  { id: "mailer", name: "Mailer box" }, { id: "ship", name: "Shipping carton" }, { id: "mono", name: "Mono carton" },
  { id: "rigid", name: "Rigid box" }, { id: "gift", name: "Gift box" }, { id: "display", name: "Display box" },
  { id: "food", name: "Food box" }, { id: "sleeve", name: "Sleeve box" }, { id: "tray", name: "Tray and lid box" }, { id: "agar", name: "Agarbatti box" },
];
export const TNAME = Object.fromEntries(TYPES.map(t => [t.id, t.name])) as Record<BoxTypeId, string>;
export const CORR = new Set<BoxTypeId>(["mailer", "ship", "display", "food"]);
export const PRINT: Record<PrintId, string> = { flexo: "Flexo", offset: "Offset", digital: "Digital", screen: "Screen print" };
export const PRINT_SUB: Record<PrintId, string> = { flexo: "1 to 2 colours", offset: "full colour", digital: "short runs", screen: "simple art" };
export const FIN: Record<FinishId, string> = { matte: "Matte lamination", gloss: "Gloss lamination", uv: "Spot UV", foil: "Foil stamping", emboss: "Emboss or deboss", varnish: "Varnish" };
export const DELIVERY = {
  koramangala: ["Koramangala", 12.9352, 77.6245], indiranagar: ["Indiranagar", 12.9784, 77.6408], hsr: ["HSR Layout", 12.9116, 77.6389],
  btm: ["BTM Layout", 12.9166, 77.6101], jayanagar: ["Jayanagar", 12.9308, 77.5838], jpnagar: ["JP Nagar", 12.9063, 77.5857],
  whitefield: ["Whitefield", 12.9698, 77.75], marathahalli: ["Marathahalli", 12.9591, 77.6974], ecity: ["Electronic City", 12.8452, 77.6602],
  malleshwaram: ["Malleshwaram", 13.0035, 77.5643], hebbal: ["Hebbal", 13.0358, 77.597], yelahanka: ["Yelahanka", 13.1007, 77.5963],
  rajajinagar: ["Rajajinagar", 12.9916, 77.552], peenya: ["Peenya", 13.0285, 77.5197],
} as const satisfies Record<string, readonly [string, number, number]>;
const MAREA: Record<string, [number, number]> = {
  Peenya: [13.0285, 77.5197], Yeshwanthpur: [13.0235, 77.551], Bommasandra: [12.8167, 77.6783], "Hosur Road": [12.8996, 77.629],
  Jigani: [12.786, 77.641], Rajajinagar: [12.9916, 77.552], "Mysore Road": [12.9466, 77.512], Kumbalgodu: [12.897, 77.43],
  Bidadi: [12.797, 77.388], Nelamangala: [13.099, 77.394], Dobbaspet: [13.233, 77.345], Hoskote: [13.071, 77.798],
  "KR Puram": [13.007, 77.696], Whitefield: [12.9698, 77.75], Anekal: [12.711, 77.695], "Kudlu Gate": [12.883, 77.649],
};
const AREA_SEQ = ["Peenya", "Yeshwanthpur", "Peenya", "Bommasandra", "Hosur Road", "Jigani", "Rajajinagar", "Mysore Road", "Kumbalgodu", "Bidadi", "Nelamangala", "Peenya", "Dobbaspet", "Hoskote", "KR Puram", "Whitefield", "Anekal", "Kudlu Gate", "Bommasandra", "Hosur Road"];
const CHIPS = ["Startup friendly", "Takes small orders", "Helps with design", "On-time delivery", "Quick to respond", "Great print quality", "Sturdy boxes", "Fair pricing", "Owner involved", "Samples before bulk"];
const CHIPQ: Record<string, string[]> = {
  "Startup friendly": ["They took our first order of 200 pieces without any fuss.", "Good for a small brand just starting out."],
  "Takes small orders": ["Happy to do a small run for us.", "They did not insist on a big minimum."],
  "Helps with design": ["They fixed our dieline before printing.", "Sent a corrected artwork file and a sample."],
  "On-time delivery": ["Delivered on the day they promised.", "Order arrived a day early."],
  "Quick to respond": ["Replied on WhatsApp within the hour.", "Always picks up and answers quickly."],
  "Great print quality": ["Colours matched our proof closely.", "Printing was sharp and clean."],
  "Sturdy boxes": ["Boxes survived courier handling well.", "Strong board, no crushed corners."],
  "Fair pricing": ["Price was lower than two other quotes.", "No surprises on the final bill."],
  "Owner involved": ["The owner checked our order himself.", "Owner picked up our calls and fixed an issue."],
  "Samples before bulk": ["They sent a sample before the full run.", "Made a white sample first, which saved us."],
};
const WARNQ: Record<string, string[]> = {
  "Advance not honoured": ["Paid the advance and the order never came.", "Took advance, then stopped answering."],
  "Delivery delays": ["Two weeks late with no update.", "Delivery slipped twice."],
  "Hard to reach": ["Never picks up the phone.", "Took days to get a reply."],
  "Quality complaints": ["Flaps did not fold properly.", "Print colour was off on the whole batch."],
  "Not for small orders": ["Refused our order of 300 pieces.", "They said the minimum was far above what we need."],
  "Rude service": ["Spoke rudely when we asked for changes.", "Dismissive when we raised a problem."],
};
export const TIER: Record<number, string> = {
  1: "a marketplace listing by the same maker for this box type",
  2: "order sizes buyers say were accepted or turned down",
  3: "their own minimum for a similar box on the same kind of machine",
  4: "what is typical for a plant of this size",
};
const SRC = { web: "Their website", call: "Our call notes", quote: "Quote to Snaplogo", review: "A buyer review" } as const;
type SrcKey = keyof typeof SRC;

export type Figure = { v: number; lo: number; hi: number; stated: boolean; src?: string; tier?: number };
export type Lead = Figure & { slow?: BoxTypeId };
export type ReviewLabel = { name: string; quotes: string[] };
export type Photo = { seed: number; maps: boolean; cap: string; by: string };
export type Maker = {
  id: number; arch: Arch; name: string; types: BoxTypeId[]; size: number; area: string;
  print: PrintId[]; fin: FinishId[]; printStated: boolean; ply: number[]; plyStated: boolean;
  moq: Partial<Record<BoxTypeId, Figure>>; lead: Lead; pay: { text: string; src: string } | null;
  rating: number; reviews: number; solicited: boolean; year: { v: number; stated: boolean } | null;
  design: boolean; clients: string[]; owner: string | null; cert: string | null; samples: boolean; machines: string[];
  photos: Photo[]; quoted: boolean; prices: { item: string; qty: number; print: string; price: number; when: string }[];
  chips: ReviewLabel[]; warns: ReviewLabel[]; complaint: string | null; chipNames: string[]; warnNames: string[];
  statedMoqMin: number; startup: "dark" | "outline" | null; addr: string; phone: string; web: string; summary: string;
};

/* ---------- deterministic sample makers ---------- */
function prng(seed: number) {
  let a = seed >>> 0;
  return () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
function pick<T>(r: () => number, arr: readonly T[], n: number): T[] {
  const a = arr.slice();
  for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [a[i], a[j]] = [a[j]!, a[i]!]; }
  return a.slice(0, n);
}
const NICE = [50, 100, 150, 200, 250, 300, 400, 500, 750, 1000, 1500, 2000, 3000, 5000];
const nice = (v: number) => NICE.reduce((p, c) => (Math.abs(c - v) < Math.abs(p - v) ? c : p));
const BASE: Record<BoxTypeId, number> = { mailer: 200, ship: 200, display: 300, food: 500, mono: 1000, sleeve: 1000, agar: 1000, rigid: 100, gift: 100, tray: 200 };
const LEADB: Record<BoxTypeId, number> = { mailer: 7, ship: 6, display: 10, food: 8, mono: 12, sleeve: 12, agar: 12, rigid: 18, gift: 16, tray: 16 };
type Arch = "A" | "B" | "C" | "D";
const ARCH: Arch[] = ["A", "B", "A", "C", "D", "B", "A", "C", "D", "B"];
const POOL: Record<Arch, BoxTypeId[]> = { A: ["mailer", "ship", "display", "food"], B: ["mono", "sleeve", "agar", "tray", "gift"], C: ["rigid", "gift", "tray", "sleeve"], D: ["mailer", "mono", "gift", "ship", "display", "rigid"] };
const FINPOOL: Record<Arch, FinishId[]> = { A: ["varnish", "gloss", "matte"], B: ["matte", "gloss", "uv", "foil", "emboss", "varnish"], C: ["foil", "emboss", "matte", "uv"], D: ["matte", "gloss", "uv", "foil", "varnish"] };
const MACH: Record<Arch, string[]> = { A: ["Flexo printer-slotter", "Rotary die-cutter", "Corrugation line"], B: ["Offset press", "Lamination line", "Pasting machine"], C: ["Digital press", "Foil stamping press", "Hand-wrap line"], D: ["Offset press", "Flexo unit", "Die-cutting press"] };
const ST_MOQ: Record<number, SrcKey> = { 2: "web", 5: "quote", 8: "web", 11: "call", 13: "web", 17: "call", 20: "web", 23: "review", 26: "quote", 29: "web", 33: "call", 36: "web", 40: "quote", 44: "web", 47: "review" };
const ST_LEAD: Record<number, SrcKey> = { 2: "web", 5: "quote", 13: "web", 20: "web", 26: "quote", 33: "call", 40: "quote", 47: "review" };
const ST_PAY: Record<number, string> = { 2: "50% advance, balance before dispatch", 5: "50% advance, balance on delivery", 13: "50% advance, balance in 15 days", 20: "100% advance for a first order", 33: "50% advance, balance before dispatch", 40: "50% advance, balance on delivery" };
const QUOTED = [5, 13, 20, 26, 40];
const CHIP_IDS = [3, 5, 9, 13, 16, 20, 24, 27, 33, 38, 41, 45];
const WARN_IDS: Record<number, string[]> = { 7: ["Delivery delays", "Hard to reach"], 18: ["Advance not honoured", "Quality complaints"], 29: ["Delivery delays", "Hard to reach"], 42: ["Not for small orders"] };
const STARTUP_DARK = [5, 13, 20, 33];
const COMPLAINTS: Record<number, string> = { 12: "Colour was slightly off on the first batch, fixed on the next.", 21: "Delivery came a few days after the date we were told.", 35: "Quote changed after we confirmed the size." };
const PHOTOCAP: Record<Arch, string[]> = { A: ["Die-cut mailers on the shop floor", "Stacked shipping cartons", "Flexo printing line", "Finished corrugated boxes"], B: ["Printed mono cartons", "Offset press running", "Lamination line", "Foil stamped cartons"], C: ["Rigid boxes with magnetic lid", "Hand wrapping line", "Foil stamped lid", "Gift box set"], D: ["Mixed box run", "Die-cutting press", "Printed mailers", "Packed orders"] };
const typeOrder = (t: BoxTypeId) => TYPES.findIndex(x => x.id === t);
const plyLabel = (ply: number[]) => ply.join(", ").replace(/, (\d)$/, " & $1") + " ply";

function buildMakers(): Maker[] {
  const out: Maker[] = [];
  for (let i = 1; i <= 50; i++) {
    const r = prng(1000 + i * 7919), a = ARCH[i % 10]!;
    const k = 1 + Math.floor(r() * 3) + (r() < 0.2 ? 1 : 0);
    const types = pick(r, POOL[a], Math.min(k, POOL[a].length)).sort((x, y) => typeOrder(x) - typeOrder(y));
    const size = [0.5, 1, 2.5][Math.floor(r() * 3)]!;
    const area = AREA_SEQ[(i * 7) % AREA_SEQ.length]!;
    const hasCorr = types.some(t => CORR.has(t));
    const print: PrintId[] = a === "A" ? ["flexo"] : a === "B" ? ["offset"] : a === "C" ? ["digital", "screen"] : ["flexo", "offset"];
    if (a !== "B" && r() < 0.3 && !print.includes("digital")) print.push("digital");
    if (a === "B" && r() < 0.4) print.push("digital");
    if (a === "C" && r() < 0.3) print.push("offset");
    const fin = pick(r, FINPOOL[a], 2 + Math.floor(r() * 3));
    const printStated = (i * 11) % 50 < 27;
    const ply = hasCorr ? (a === "A" ? pick(r, [3, 5, 7], 2 + (r() < 0.5 ? 1 : 0)) : pick(r, [3, 5], 1 + (r() < 0.5 ? 1 : 0))).sort() : [];
    const moq: Partial<Record<BoxTypeId, Figure>> = {};
    const stSrc = ST_MOQ[i];
    let stN = stSrc ? 1 + (i % 2) : 0;
    for (const t of types) {
      if (stSrc && stN > 0) { stN--; const v = nice(BASE[t] * size * (0.6 + r() * 0.8)); moq[t] = { v, lo: v, hi: v, stated: true, src: SRC[stSrc] }; }
      else {
        const q = r(), tier = q < 0.12 ? 1 : q < 0.2 ? 2 : q < 0.38 ? 3 : 4, v = nice(BASE[t] * size * (0.8 + r() * 0.5));
        moq[t] = { v, lo: nice(v * (tier === 4 ? 0.5 : 0.7)), hi: nice(v * (tier === 4 ? 2 : 1.4)), stated: false, tier };
      }
    }
    const slow = types.reduce((p, t) => (LEADB[t] > LEADB[p] ? t : p), types[0]!);
    const eb = LEADB[slow] + (size > 1 ? 2 : 0);
    const leadSrc = ST_LEAD[i];
    let lead: Lead;
    if (leadSrc) { const v = Math.max(3, Math.round(eb * (0.7 + r() * 0.5))); lead = { v, lo: v, hi: v, stated: true, src: SRC[leadSrc] }; }
    else lead = { v: eb, lo: Math.max(3, Math.round(eb * 0.7)), hi: Math.round(eb * 1.4), stated: false, slow };
    const payText = ST_PAY[i];
    const pay = payText ? { text: payText, src: leadSrc ? SRC[leadSrc] : "Our call notes" } : null;
    const warnIds = WARN_IDS[i];
    let rating = Math.round((warnIds ? 3.8 + r() * 0.5 : 4.0 + r() * 0.9) * 10) / 10;
    if (rating > 4.9) rating = 4.9;
    const reviews = Math.round(4 + Math.pow(r(), 2) * 260);
    const solicited = (i * 37) % 50 < 15;
    const yr = (i * 17) % 50;
    let year = yr < 32 ? { v: 1996 + Math.floor(r() * 26), stated: true } : yr < 41 ? { v: 2002 + Math.floor(r() * 22), stated: false } : null;
    if (year && 2026 - year.v < 3) year = null;
    const design = (i * 19) % 50 < 23;
    const clients = (i * 23) % 50 < 20 ? ["Sample Brand A", "Sample Brand B", "Sample Brand C"].slice(0, 1 + Math.floor(r() * 3)) : [];
    const owner = (i * 29) % 50 < 28 ? "Named contact (sample)" : null;
    const cert = r() < 0.3 ? "ISO 9001 (claimed)" : null;
    const samples = r() < 0.5;
    const machines = MACH[a].slice(0, 2 + (r() < 0.5 ? 1 : 0));
    const pv = (i * 31) % 50, pc = pv < 2 ? 0 : pv < 13 ? 1 + Math.floor(r() * 2) : 3 + Math.floor(r() * 6);
    const photos: Photo[] = [];
    for (let p = 0; p < pc; p++) photos.push({ seed: i * 3 + p, maps: i % 2 === 0 && p >= 1 && pc < 6 && p % 2 === 1, cap: PHOTOCAP[a][p % 4]!, by: "Contributor " + String.fromCharCode(65 + ((i + p) % 26)) });
    const quoted = QUOTED.includes(i);
    const first = types[0]!, last = types[types.length - 1]!;
    const prices = quoted ? [
      { item: TNAME[first] + (CORR.has(first) ? ", 3 ply" : ""), qty: [1000, 2000, 5000][i % 3]!, print: i % 2 ? "Unprinted" : "1 colour", price: Math.round((8 + r() * 10) * 10) / 10, when: "Nov 2026" },
      { item: TNAME[last], qty: [500, 1000, 2000][i % 3]!, print: "Unprinted", price: Math.round((9 + r() * 14) * 10) / 10, when: "Nov 2026" },
    ] : [];
    let chips: ReviewLabel[] = [];
    const ci = CHIP_IDS.indexOf(i);
    if (ci >= 0) {
      let list = pick(r, CHIPS.filter(c => c !== "Startup friendly"), ci === 0 ? 3 : 2);
      if (STARTUP_DARK.includes(i)) { list = ["Startup friendly", list[0]!, ...(ci === 0 ? [list[1]!] : [])]; }
      chips = [...new Set(list)].map(c => ({ name: c, quotes: CHIPQ[c]! }));
    }
    const warns = warnIds ? warnIds.map(w => ({ name: w, quotes: WARNQ[w]! })) : [];
    const chipNames = chips.map(c => c.name), warnNames = warns.map(w => w.name);
    const statedMoqMin = Math.min(...types.filter(t => moq[t]!.stated).map(t => moq[t]!.v), Infinity);
    const startup = chipNames.includes("Startup friendly") ? "dark" : statedMoqMin <= 500 && design && !warnNames.includes("Advance not honoured") ? "outline" : null;
    const pad = String(i).padStart(2, "0");
    out.push({
      id: i, arch: a, name: "Sample Maker " + pad, types, size, area, print, fin, printStated, ply, plyStated: false, moq, lead, pay,
      rating, reviews, solicited, year, design, clients, owner, cert, samples, machines, photos, quoted, prices,
      chips, warns, complaint: COMPLAINTS[i] ?? null, chipNames, warnNames, statedMoqMin, startup,
      addr: `Plot ${10 + i * 3}, ${area} industrial area, Bengaluru`, phone: "+91 90000 000" + pad, web: `sample-maker-${pad}.example`, summary: "",
    });
  }
  /* ply stated: 16 of the ply-capable makers */
  out.filter(m => m.ply.length).sort((x, y) => ((x.id * 13) % 50) - ((y.id * 13) % 50)).slice(0, 16).forEach(m => { m.plyStated = true; });
  for (const m of out) {
    const parts: string[] = [];
    const m0 = m.machines[0]!;
    if (m0.includes("Offset")) parts.push("own offset press"); else if (m0.includes("Flexo")) parts.push("own flexo printing"); else if (m0.includes("Digital")) parts.push("own digital press");
    if (m.ply.length) parts.push(plyLabel(m.ply));
    const made = m.types.map(t => TNAME[t].toLowerCase()).map(n => (n.endsWith("box") ? n + "es" : n + "s")).join(", ");
    const extra = parts.length ? " " + parts[0]!.charAt(0).toUpperCase() + parts[0]!.slice(1) + (parts[1] ? ", " + parts[1] : "") + "." : "";
    m.summary = `Makes ${made}.${extra}`;
  }
  return out;
}

export const MAKERS: Maker[] = buildMakers();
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
export const bestMoq = (m: Maker) => m.types.map(t => m.moq[t]!).reduce((p, c) => (c.v < p.v ? c : p));
export const areaName = (area: AreaId | "") => (area ? DELIVERY[area][0] : "");

export function km(m: Maker, area: AreaId | ""): number | null {
  if (!area) return null;
  const d = DELIVERY[area], a = MAREA[m.area]!;
  const R = 6371, toR = (x: number) => (x * Math.PI) / 180;
  const dl = toR(a[0] - d[1]), dn = toR(a[1] - d[2]);
  const h = Math.sin(dl / 2) ** 2 + Math.cos(toR(d[1])) * Math.cos(toR(a[0])) * Math.sin(dn / 2) ** 2;
  return Math.round(2 * R * Math.asin(Math.sqrt(h)) * 1.3 * 10) / 10; // road distance ~1.3x straight line
}

export type Score = { rating: number; proof: number; quoted: number; complete: number; dist: number; ded: number; total: number; d: number | null };
/** Match score out of 100: rating 25, proof 20, quoted 15, complete profile 25, distance 15, minus review warnings (max 20). */
export function scoreOf(m: Maker, area: AreaId | ""): Score {
  const adj = (m.reviews * m.rating + 15 * 4.2) / (m.reviews + 15);
  let rating = Math.max(0, Math.min(1, (adj - 3.5) / 1.5)) * 25;
  if (m.solicited) rating *= 0.7;
  const proof = Math.min(20, (m.photos.length >= 3 ? 5 : m.photos.length ? 2 : 0) + (m.machines.length ? 4 : 0) + (m.owner ? 3 : 0) + (m.clients.length ? 3 : 0) + (m.year ? (m.year.stated ? 2 : 1) : 0) + (m.chipNames.length ? 3 : 0));
  const quoted = m.quoted ? 15 : 0;
  const complete = (m.types.some(t => m.moq[t]!.stated) ? 7 : 1.5) + (m.lead.stated ? 6 : 1.5) + (m.pay ? 6 : 0) + (m.printStated ? 6 : 1.5);
  const d = km(m, area);
  const dist = d == null ? 7.5 : 15 * Math.max(0, 1 - d / 40);
  const ded = Math.min(20, m.warns.reduce((s, w) => s + (w.name === "Advance not honoured" ? 10 : 6), 0));
  return { rating, proof, quoted, complete, dist, ded, total: Math.max(0, Math.round(rating + proof + quoted + complete + dist - ded)), d };
}

export type Group = "confirmed" | "likely1" | "likely2" | "all";
export type Missing = { text: string; ok: boolean };
export type Result = { m: Maker; group: Group; missing: Missing[]; sc: Score; mo: Figure };
export type HideReason = "box" | "moq" | "print" | "fin" | "ply" | `tg:${keyof Toggles}`;
const fmt = (n: number) => Number(n).toLocaleString("en-IN");

/** A maker is hidden only by something it has stated (or a "show only" toggle); an estimate never hides it. */
export function compute(F: Filters, makers: Maker[] = MAKERS) {
  const qty = +F.qty || 0, fit = hasFit(F), shown: Result[] = [], hidden: { m: Maker; why: HideReason }[] = [];
  for (const m of makers) {
    let why: HideReason | null = null;
    const mo = F.box && m.moq[F.box] ? m.moq[F.box]! : bestMoq(m);
    if (F.box && !m.types.includes(F.box)) why = "box";
    else if (qty && mo.stated && mo.v > qty) why = "moq";
    else if (F.print && m.printStated && !m.print.includes(F.print)) why = "print";
    else if (F.fin.some(f => m.printStated && !m.fin.includes(f))) why = "fin";
    else if (F.ply && (m.ply.length === 0 || (m.plyStated && !m.ply.includes(+F.ply)))) why = "ply";
    const t = F.tg;
    if (!why && t.startup && !m.startup) why = "tg:startup";
    if (!why && t.nowarn && m.warns.length) why = "tg:nowarn";
    if (!why && t.photos && !m.photos.length) why = "tg:photos";
    if (!why && t.design && !m.design) why = "tg:design";
    if (!why && t.rated && !(m.rating >= 4 && m.reviews >= 10)) why = "tg:rated";
    if (!why && t.quoted && !m.quoted) why = "tg:quoted";
    if (why) { hidden.push({ m, why }); continue; }
    const missing: Missing[] = [];
    if (qty && !mo.stated) missing.push({ text: `minimum likely ~${fmt(mo.v)} (estimate)`, ok: mo.v <= qty });
    if (F.print && !m.printStated) missing.push({ text: `printing not stated, likely ${m.print.map(p => PRINT[p].toLowerCase()).join(" or ")}`, ok: m.print.includes(F.print) });
    for (const f of F.fin) if (!m.printStated) missing.push({ text: `${FIN[f].toLowerCase()} not stated`, ok: m.fin.includes(f) });
    if (F.ply && !m.plyStated) missing.push({ text: `${F.ply} ply not stated, likely ${m.ply.join(", ")} ply`, ok: m.ply.includes(+F.ply) });
    let group: Group = "all";
    if (fit) group = !missing.length ? "confirmed" : missing.every(x => x.ok) ? "likely1" : "likely2";
    if (t.confirmed && fit && group !== "confirmed") { hidden.push({ m, why: "tg:confirmed" }); continue; }
    shown.push({ m, group, missing, sc: scoreOf(m, F.area), mo });
  }
  return { shown, hidden, fit };
}

export type SortKey = "best" | "near" | "rating" | "moq";
export function sortList(list: Result[], sort: SortKey) {
  const g: Record<Group, number> = { confirmed: 0, likely1: 1, likely2: 2, all: 0 };
  const by: Record<SortKey, (a: Result, b: Result) => number> = {
    best: (a, b) => b.sc.total - a.sc.total,
    near: (a, b) => (a.sc.d ?? 999) - (b.sc.d ?? 999),
    rating: (a, b) => b.m.rating - a.m.rating || b.m.reviews - a.m.reviews,
    moq: (a, b) => a.mo.v - b.mo.v,
  };
  return list.slice().sort((a, b) => (sort === "best" ? g[a.group] - g[b.group] : 0) || by[sort](a, b) || a.m.id - b.m.id);
}

/** Things worth asking a maker because we only estimate them. */
export function gapList(m: Maker, F: Filters) {
  const g: string[] = [], t = F.box && m.moq[F.box] ? m.moq[F.box]! : bestMoq(m);
  if (!t.stated) g.push("minimum order (we only estimate it" + (F.box ? "" : " per box type") + ")");
  if (!m.lead.stated) g.push("lead time (our estimate)");
  if (!m.pay) g.push("payment terms (not stated)");
  if (!m.printStated) g.push("printing and finishes (our estimate)");
  return g;
}

export function waText(m: Maker, F: Filters) {
  const q = +F.qty;
  const need = F.box || q ? ` I'm looking for ${q ? fmt(q) + " " : ""}${F.box ? TNAME[F.box].toLowerCase() + (q ? "es" : "") : "boxes"}${F.area ? " to " + areaName(F.area) : ""}.` : "";
  return `Hi, I found ${m.name} on Snaplogo.${need} Could you share your minimum order, lead time and payment terms?`;
}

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
export { plyLabel };
