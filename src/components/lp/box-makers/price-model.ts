import type { BoxTypeId, FinishId } from "./makers";

/**
 * Fair factory price per box, before GST: board + converting + printing + finishes,
 * setups spread over the run, plus a 15% margin. The range is 0.75x to 1.30x the best estimate.
 */
type Kind = "corr" | "carton" | "rigid";
type Shape = "mailer" | "rsc" | "tuck" | "sleeve" | "rigid" | "tray" | "display" | "food";
export type Confidence = "medium" | "low";
type Family = { k: Kind; shape: Shape; die: 0 | 1; cal: number; conf: Confidence; basis: string };

const FAM_BASE: Record<BoxTypeId, Family> = {
  mailer: { k: "corr", shape: "mailer", die: 1, cal: 1, conf: "medium", basis: "8 quotes" },
  ship: { k: "corr", shape: "rsc", die: 0, cal: 1, conf: "low", basis: "the cost model alone, no custom quotes yet" },
  mono: { k: "carton", shape: "tuck", die: 1, cal: 1, conf: "medium", basis: "3 quotes" },
  agar: { k: "carton", shape: "tuck", die: 1, cal: 1, conf: "medium", basis: "3 mono carton quotes" },
  rigid: { k: "rigid", shape: "rigid", die: 0, cal: 1, conf: "low", basis: "5 public prices" },
  gift: { k: "rigid", shape: "rigid", die: 0, cal: 1, conf: "low", basis: "5 public prices" },
  display: { k: "corr", shape: "display", die: 1, cal: 1, conf: "low", basis: "the cost model alone" },
  food: { k: "corr", shape: "food", die: 1, cal: 1, conf: "low", basis: "the cost model alone" },
  sleeve: { k: "carton", shape: "sleeve", die: 1, cal: 1, conf: "low", basis: "the cost model alone" },
  tray: { k: "rigid", shape: "tray", die: 0, cal: 1, conf: "low", basis: "the cost model alone" },
};
const DIMS: Record<BoxTypeId, [number, number, number]> = { mailer: [7, 4, 3.5], ship: [12, 10, 8], mono: [3, 2, 6], rigid: [8, 6, 2.5], gift: [9, 7, 3], display: [10, 8, 12], food: [10, 10, 1.8], sleeve: [8, 2, 6], tray: [8, 6, 3], agar: [9, 1.6, 1.6] };
const PLYG: Record<number, number> = { 3: 430, 5: 780, 7: 1150 };
const MMG: Record<number, number> = { 1.5: 900, 2: 1200, 2.5: 1500 };
export const LO = 0.75, HI = 1.3, MARGIN = 1.15;

export type PrintOpt = "none" | "1" | "2" | "full";
export type PriceInput = { box: BoxTypeId; L: number; W: number; H: number; ply: number; gsm: number; mm: number; qty: number; print: PrintOpt; fin: FinishId[] };

function sheetArea(sh: Shape, L: number, W: number, H: number) {
  switch (sh) {
    case "mailer": return (L + 2 * H + 1) * (W + 2 * H + 1);
    case "rsc": return (2 * (L + W) + 1.5) * (W + H);
    case "tuck": return (2 * (L + W) + 0.75) * (H + 2 * W);
    case "sleeve": return (2 * (L + W) + 0.75) * (H + 0.5);
    case "rigid": return (L + 2 * H + 2) * (W + 2 * H + 2) * 1.7;
    case "tray": return (L + 2 * H + 2) * (W + 2 * H + 2) * 1.3;
    case "display": return (L + 2 * H + 2) * (W + 2 * H + 2) * 1.4;
    default: return (L + 2 * H + 1.5) * (W + 2 * H + 1.5);
  }
}
const volF = (q: number) => Math.max(0.97, 1 + 0.5 * (1 - Math.log(q) / Math.log(5000)));
function printCost(opt: PrintOpt, k: Kind, ai: number, qty: number) {
  if (opt === "none") return { setup: 0, per: 0, method: "No print" };
  const c = opt === "full" ? 4 : +opt, cands: { method: string; setup: number; per: number }[] = [];
  if (k === "corr" && opt !== "full") cands.push({ method: "Flexo", setup: 1500 * c, per: 0.45 * c + 0.004 * ai });
  if (opt === "full") cands.push({ method: "Offset", setup: 4200, per: k === "corr" ? 1.6 + 0.009 * ai : 0.9 + 0.006 * ai });
  if (opt !== "full" && k !== "corr") cands.push({ method: "Offset", setup: 1100 * c + 800, per: 0.35 * c + 0.004 * ai });
  cands.push({ method: "Digital", setup: 0, per: (k === "corr" ? 2.2 : 2.8) + 0.028 * ai * (opt === "full" ? 1 : 0.6) });
  return cands.reduce((p, x) => (x.setup / qty + x.per < p.setup / qty + p.per ? x : p));
}
function finCost(f: FinishId, am: number, ai: number, k: Kind) {
  const lam = k === "corr" ? 1.6 : 1;
  switch (f) {
    case "matte": return { setup: 0, per: am * 14 * lam + 0.1 };
    case "gloss": return { setup: 0, per: am * 12 * lam + 0.1 };
    case "uv": return { setup: 1200, per: 0.6 + 0.004 * ai };
    case "foil": return { setup: 2500, per: 1.1 + 0.002 * ai };
    case "emboss": return { setup: 3000, per: 0.8 };
    default: return { setup: 0, per: am * 5 + 0.05 };
  }
}
function rawModel(P: PriceInput, qty: number, cal: number) {
  const fam = FAM_BASE[P.box], k = fam.k, ai = sheetArea(fam.shape, P.L, P.W, P.H), am = ai * 0.00064516;
  let mat: number, conv: number, over: number;
  if (k === "corr") { const g = PLYG[P.ply] ?? 430; mat = am * (g / 1000) * 38 * (({ mailer: 1.3, rsc: 1.1, display: 1.35, food: 1.3 } as Partial<Record<Shape, number>>)[fam.shape] ?? 1.2); conv = fam.shape === "rsc" ? 0.6 + 0.0015 * ai : 3.2 + 0.012 * ai; over = 1200; }
  else if (k === "carton") { const g = +P.gsm || 300; mat = am * (g / 1000) * 62 * 1.25; conv = 0.5 + 0.004 * ai; over = 2000; }
  else { const g = MMG[P.mm] ?? 1200; mat = am * (g / 1000) * 32 * 1.15 + am * 0.13 * 90 * 1.2; conv = fam.shape === "tray" ? 30 : 38; over = 1000; }
  const pr = printCost(P.print, k, ai, qty);
  const fins = P.fin.map(f => finCost(f, am, ai, k));
  const perVar = (mat + conv + pr.per + fins.reduce((s, x) => s + x.per, 0)) * volF(qty);
  const setups = over + pr.setup + fins.reduce((s, x) => s + x.setup, 0);
  const per = (perVar + setups / qty) * MARGIN * cal;
  const die = fam.die ? Math.round((k === "corr" ? 3000 + 9 * ai : 3500 + 7 * ai) / 100) * 100 : 0;
  return { per, die, method: pr.method, ai };
}
/* Calibrate: a plain 3-ply 7x4x3.5 in mailer at 5,000 and a full-colour agarbatti box at 5,000 land where real quotes do. */
const CAL: Partial<Record<BoxTypeId, number>> = {};
{
  const base = { gsm: 300, mm: 2, qty: 5000, fin: [] as FinishId[] };
  CAL.mailer = 13.6 / rawModel({ ...base, box: "mailer", L: 7, W: 4, H: 3.5, ply: 3, print: "none" }, 5000, 1).per;
  CAL.mono = CAL.agar = 6.3 / rawModel({ ...base, box: "agar", L: 9, W: 1.6, H: 1.6, ply: 3, print: "full" }, 5000, 1).per;
}

export const family = (box: BoxTypeId) => FAM_BASE[box];
export const priceModel = (P: PriceInput, qty: number) => rawModel(P, qty, CAL[P.box] ?? 1);
export function priceRange(P: PriceInput, qty = P.qty) {
  const r = priceModel(P, qty);
  return { ...r, best: r.per, lo: r.per * LO, hi: r.per * HI, conf: FAM_BASE[P.box].conf, basis: FAM_BASE[P.box].basis };
}
export function defaultsFor(box: BoxTypeId): Pick<PriceInput, "box" | "L" | "W" | "H" | "ply" | "gsm" | "mm"> {
  const d = DIMS[box];
  return { box, L: d[0], W: d[1], H: d[2], ply: 3, gsm: 300, mm: 2 };
}

type Real = { f: BoxTypeId; s: string; q: number; p: string; v: number; src: "q" | "p" };
const REAL: Real[] = [
  { f: "mailer", s: "7 × 4 × 3.5 in, 3 ply", q: 5000, p: "Unprinted", v: 9.8, src: "q" }, { f: "mailer", s: "7 × 4 × 3.5 in, 3 ply", q: 5000, p: "Unprinted", v: 12.6, src: "q" },
  { f: "mailer", s: "7 × 4 × 3.5 in, 3 ply", q: 5000, p: "Unprinted", v: 15.2, src: "q" }, { f: "mailer", s: "7 × 4 × 3.5 in, 3 ply", q: 5000, p: "Unprinted", v: 19, src: "q" },
  { f: "mailer", s: "9 × 6 × 3 in, 3 ply", q: 1000, p: "1 colour", v: 21.4, src: "q" }, { f: "mailer", s: "8 × 5 × 3 in, 3 ply", q: 2000, p: "1 colour", v: 17.2, src: "q" },
  { f: "mono", s: "4 × 2 × 6 in, 300 GSM", q: 5000, p: "Full colour", v: 5.7, src: "q" }, { f: "mono", s: "4 × 2 × 6 in, 300 GSM", q: 5000, p: "Full colour", v: 7.2, src: "q" },
  { f: "mono", s: "3 × 3 × 5 in, 300 GSM", q: 2000, p: "Full colour", v: 8.9, src: "q" }, { f: "mono", s: "3 × 3 × 5 in, 300 GSM", q: 10000, p: "Full colour", v: 4.6, src: "q" },
  { f: "rigid", s: "8 × 6 × 2.5 in, 2 mm", q: 500, p: "Printed wrap", v: 96, src: "p" }, { f: "rigid", s: "8 × 6 × 2.5 in, 2 mm", q: 1000, p: "Printed wrap", v: 82, src: "p" },
  { f: "rigid", s: "9 × 7 × 3 in, 2 mm", q: 300, p: "Printed wrap", v: 128, src: "p" }, { f: "rigid", s: "6 × 6 × 2 in, 1.5 mm", q: 500, p: "Printed wrap", v: 74, src: "p" }, { f: "rigid", s: "10 × 8 × 3 in, 2.5 mm", q: 250, p: "Foil on lid", v: 165, src: "p" },
  { f: "gift", s: "9 × 7 × 3 in, 2 mm", q: 500, p: "Printed wrap", v: 104, src: "p" }, { f: "gift", s: "7 × 5 × 2 in, 1.5 mm", q: 1000, p: "Printed wrap", v: 68, src: "p" },
  { f: "ship", s: "12 × 10 × 8 in, 5 ply", q: 1000, p: "Unprinted", v: 38, src: "p" }, { f: "ship", s: "12 × 10 × 8 in, 3 ply", q: 1000, p: "Unprinted", v: 21, src: "p" }, { f: "ship", s: "16 × 12 × 10 in, 5 ply", q: 500, p: "Unprinted", v: 58, src: "p" },
  { f: "display", s: "10 × 8 × 12 in, 3 ply", q: 500, p: "Full colour", v: 46, src: "p" }, { f: "food", s: "10 × 10 × 1.8 in, 3 ply", q: 2000, p: "1 colour", v: 14, src: "p" },
  { f: "sleeve", s: "8 × 2 × 6 in, 300 GSM", q: 2000, p: "Full colour", v: 6.4, src: "p" }, { f: "tray", s: "8 × 6 × 3 in, 2 mm", q: 500, p: "Printed wrap", v: 88, src: "p" },
  { f: "agar", s: "9 × 1.6 × 1.6 in, 300 GSM", q: 5000, p: "Full colour", v: 5.9, src: "q" }, { f: "agar", s: "9 × 1.6 × 1.6 in, 300 GSM", q: 5000, p: "Full colour", v: 7.2, src: "q" },
  { f: "agar", s: "9 × 1.6 × 1.6 in, 300 GSM", q: 2000, p: "Full colour", v: 8.4, src: "q" }, { f: "agar", s: "8 × 1.5 × 1.5 in, 300 GSM", q: 5000, p: "Full colour", v: 5.7, src: "q" },
];
const REAL_GROUP: Record<BoxTypeId, BoxTypeId[]> = { mailer: ["mailer"], ship: ["ship"], mono: ["mono", "agar"], agar: ["agar", "mono"], rigid: ["rigid", "gift", "tray"], gift: ["gift", "rigid"], display: ["display"], food: ["food"], sleeve: ["sleeve", "mono"], tray: ["tray", "rigid"] };
/** Up to 4 reference prices closest in box family and quantity. */
export function realFor(box: BoxTypeId, qty: number) {
  const grp = REAL_GROUP[box];
  return REAL.filter(x => grp.includes(x.f)).map(x => ({ ...x, d: Math.abs(Math.log(x.q / qty)) + (x.f === box ? 0 : 0.5) })).sort((a, b) => a.d - b.d).slice(0, 4);
}
