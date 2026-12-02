import model from "@/data/box-price-model.json";
import type { BoxTypeId as DirType, FinishId } from "./makers";

/**
 * Fair factory price per box, before GST, built the way box makers cost a job: board from paper weights and
 * flute take-up, converting, a print route (flexo, offset or digital, whichever is cheaper for the run) and
 * finishes, plus a 15% margin, times a per-family factor fitted to real quotes. The range is 0.75x to 1.30x.
 * Input rates live in src/data/box-price-model.json with the evidence for each.
 */
export type BoxTypeId = "mailer" | "shipping" | "mono" | "food" | "rigid" | "die_cut";
export type PrintOpt = "none" | "logo" | "full";
export type PriceFinish = "lamination" | "foil" | "spotuv" | "magnetic";
export type Confidence = "medium" | "low";
export type PriceInput = { box: BoxTypeId; L: number; W: number; H: number; qty: number; ply: number; gsm: number; print: PrintOpt; fin: PriceFinish[] };

export const PRICE_TYPES: { id: BoxTypeId; name: string; plural: string }[] = [
  { id: "mailer", name: "Mailer box (e-commerce, tuck front)", plural: "mailer boxes" },
  { id: "shipping", name: "Shipping carton (plain brown box)", plural: "shipping cartons" },
  { id: "mono", name: "Mono carton (product box, paperboard)", plural: "mono cartons" },
  { id: "food", name: "Food or cake box", plural: "food boxes" },
  { id: "rigid", name: "Rigid box (gift box, lid and base)", plural: "rigid boxes" },
  { id: "die_cut", name: "Die-cut or display box (corrugated)", plural: "die-cut boxes" },
];
export const PRICE_FINISHES: { id: PriceFinish; name: string; rigidOnly?: boolean }[] = [
  { id: "lamination", name: "Lamination" }, { id: "foil", name: "Foil" }, { id: "spotuv", name: "Spot UV" }, { id: "magnetic", name: "Magnetic closure", rigidOnly: true },
];

const P = model.P;
type Family = "corr" | "corr_diecut" | "carton" | "rigid";
export const familyOf = (box: BoxTypeId) => model.family[box] as Family;
const MARGIN_RATE = P.margin;
export const MARGIN = 1 + MARGIN_RATE;
export const LO = Math.exp(model.band[0]!), HI = Math.exp(model.band[1]!);
export const KRAFT_NOTE = model.kraftNote;
/** Leave-one-seller-out test from the last refit (scripts/fit-box-price-model.ts). */
export const FIT = model.fit;

const DIMS: Record<BoxTypeId, [number, number, number]> = { mailer: [7, 4, 3.5], shipping: [12, 10, 8], mono: [3, 2, 6], food: [10, 10, 2], rigid: [8, 6, 2.5], die_cut: [10, 8, 4] };
export const defaultsFor = (box: BoxTypeId) => { const d = DIMS[box]; return { box, L: d[0], W: d[1], H: d[2] }; };

const DIR_TO_PRICE: Partial<Record<DirType, BoxTypeId>> = { mailer: "mailer", shipping: "shipping", mono: "mono", food: "food", rigid: "rigid", die_cut: "die_cut" };
/** The price-check box for a directory box type, if the cost model covers it. */
export const priceTypeFor = (t: DirType | "") => (t ? DIR_TO_PRICE[t] ?? null : null);
export const dirTypeFor = (t: BoxTypeId): DirType => t;
/** Directory finishes the price model costs. */
export function priceFinishesFor(fin: FinishId[]): PriceFinish[] {
  const out = new Set<PriceFinish>();
  for (const f of fin) {
    if (f === "matte" || f === "gloss" || f === "soft") out.add("lamination");
    else if (f === "foil") out.add("foil");
    else if (f === "uv") out.add("spotuv");
  }
  return [...out];
}

/** Flat blank area in m² for an outside size in mm. */
function blankM2(t: BoxTypeId, L: number, W: number, H: number) {
  switch (t) {
    case "shipping": return ((2 * L + 2 * W + 40) * (H + W + 10)) / 1e6;
    case "mailer": case "die_cut": return ((L + 4 * H + 40) * (2 * W + 3 * H + 40)) / 1e6;
    case "mono": return ((2 * L + 2 * W + 20) * (H + 2 * W + 20)) / 1e6;
    case "food": return ((L + 2 * H + 40) * (2 * W + 3 * H + 40)) / 1e6;
    case "rigid": return (2 * L * W + 2 * (L + W) * H + 2 * (L + W) * 0.35 * H) / 1e6;
  }
}
const corrGsm = (ply: number) => Math.floor((ply + 1) / 2) * P.liner_gsm + Math.floor(ply / 2) * (P.medium_gsm * P.takeup + P.starch_gsm);
/** A box in factory terms: outside size in mm; whiteTop is a white duplex outer liner on corrugated board. */
export type CostSpec = { t: BoxTypeId; L: number; W: number; H: number; qty: number; ply: number; gsm: number; print: PrintOpt; fin: Set<PriceFinish>; whiteTop?: boolean; stock?: boolean };
type Spec = CostSpec;
type Route = "offset" | "digital";

function components(sp: Spec, route: Route) {
  const fam = familyOf(sp.t), A = blankM2(sp.t, sp.L, sp.W, sp.H), printed = sp.print !== "none";
  let fixed = 0, run = 0;
  if (fam === "corr" || fam === "corr_diecut") {
    const ply = sp.ply || 3;
    let mat = (A * corrGsm(ply)) / 1000 * P.kraft_kg;
    if (sp.print === "full" || sp.whiteTop) mat += (A * (P.white_top_gsm * P.duplex_kg - P.liner_gsm * P.kraft_kg)) / 1000; // white top liner for full colour
    run += mat * (1 + P.waste) + ((P.conv_run as Record<string, number>)[String(ply)] ?? 2);
    if (fam === "corr_diecut") { fixed += P.setup_diecut; run += P.diecut_run; } else fixed += P.setup_rsc;
    if (printed && route === "digital") { fixed += P.digital_setup; run += A * P.digital_m2; }
    else if (sp.print === "logo") { fixed += P.flexo_fixed; run += P.flexo_run; }
    else if (sp.print === "full") {
      const ups = A < P.offset_sheet_m2 ? Math.max(1, Math.floor(P.offset_sheet_m2 / A)) : 1 / Math.ceil(A / P.offset_sheet_m2);
      fixed += 4 * P.offset_fixed_per_colour; run += P.offset_sheet_run / ups + A * P.litholam_run_m2;
    }
  } else if (fam === "carton") {
    const gsm = sp.gsm || 300;
    run += (A * gsm) / 1000 * P.duplex_kg * (1 + P.waste);
    const ups = Math.max(1, Math.floor((P.offset_sheet_m2 * 0.85) / A));
    fixed += P.carton_diecut_fixed; run += P.carton_diecut_sheet / ups + P.carton_paste_run;
    if (printed && route === "digital") { fixed += P.digital_setup; run += A * P.digital_m2; }
    else if (printed) { const cols = sp.print === "full" ? 4 : 2; fixed += cols * P.offset_fixed_per_colour; run += (P.offset_sheet_run * cols) / 4 / ups; }
  } else {
    const board = (A * P.rigid_board_gsm) / 1000 * P.greyboard_kg, wrap = (A * 1.6 * P.rigid_wrap_gsm) / 1000 * P.artpaper_kg;
    run += (board + wrap) * (1 + P.waste) + P.rigid_labour + (sp.fin.has("magnetic") ? P.magnet_run : 0);
    fixed += P.rigid_setup;
    if (printed) { fixed += (sp.print === "full" ? 4 : 2) * P.offset_fixed_per_colour; run += A * 1.6 * 3; }
  }
  if (sp.fin.has("lamination")) run += A * P.lam_m2;
  if (sp.fin.has("foil")) { fixed += P.foil_fixed; run += P.foil_run; }
  if (sp.fin.has("spotuv")) { fixed += P.spotuv_fixed; run += A * P.spotuv_m2; }
  if (sp.stock) fixed = 0; // standard stock size: no job setup or tooling
  return { run, fixed, A };
}
export const famKey = (sp: Spec) => { const f = familyOf(sp.t); return f === "corr" || f === "corr_diecut" ? `${f}_${sp.print !== "none" ? "print" : "plain"}` : f; };
const CONF: Record<string, [Confidence, string]> = {
  corr_diecut_plain: ["medium", "4 factory quotes for plain mailers from Bengaluru and Hosur"], corr_diecut_print: ["medium", "2 printed mailer quotes from Bengaluru"],
  carton: ["medium", "3 quotes for printed mono cartons (2 from Bengaluru, 1 from Rajkot)"], rigid: ["low", "5 public rigid-box prices from Indian makers"],
  corr_plain: ["low", "the cost model (paper weight × kraft rate), no custom quotes yet"], corr_print: ["low", "the cost model, no custom quotes yet"],
};
const toSpec = (p: PriceInput, qty = p.qty): Spec => {
  let L = p.L * 25.4, W = p.W * 25.4;
  if (p.box !== "mono") [L, W] = [Math.max(L, W), Math.min(L, W)];
  return { t: p.box, L, W, H: p.H * 25.4, qty: Math.max(50, qty), ply: p.ply, gsm: p.gsm, print: p.print, fin: new Set(p.box === "rigid" ? p.fin : p.fin.filter(f => f !== "magnetic")) };
};

/** Factory cost per box before margin and calibration, on the cheaper print route for the run. */
export function rawCost(sp: CostSpec) {
  const q = Math.max(50, sp.qty);
  const routes: Route[] = ["offset", ...(sp.print !== "none" && familyOf(sp.t) !== "rigid" ? (["digital"] as const) : [])];
  let best: (ReturnType<typeof components> & { tot: number; route: Route }) | null = null;
  for (const r of routes) { const c = components(sp, r); const tot = c.run + c.fixed / q; if (!best || tot < best.tot) best = { ...c, tot, route: r }; }
  return best!;
}

/** Best estimate per box (mid), its range, the cheaper print route and the confidence behind it. */
export function priceRange(p: PriceInput, qty = p.qty) {
  const sp = toSpec(p, qty), best = rawCost(sp);
  const k = (model.k as Record<string, number>)[famKey(sp)] ?? 1;
  const mid = best!.tot * MARGIN * k;
  const fam = familyOf(sp.t);
  const method = sp.print === "none" ? "no print" : best!.route === "digital" ? "digital" : sp.print === "logo" && fam !== "carton" && fam !== "rigid" ? "flexo" : "offset";
  const [conf, basis] = CONF[famKey(sp)] ?? ["low", "the cost model"];
  return { best: mid, lo: mid * LO, hi: mid * HI, route: best!.route, method, conf, basis, area: best!.A };
}
/**
 * What one option (print, ply, a finish) adds per box: its production cost difference at the current family's
 * calibration factor. Switching between plain and printed calibration families would otherwise make an added
 * option look cheaper, because the fitted factors differ between those families.
 */
export function optionDelta(p: PriceInput, change: Partial<PriceInput>, qty = p.qty) {
  const cur = toSpec(p, qty), next = toSpec({ ...p, ...change }, qty);
  const k = (model.k as Record<string, number>)[famKey(cur)] ?? 1;
  return (rawCost(next).tot - rawCost(cur).tot) * MARGIN * k;
}

/** One-time cutting die (zero for plain RSC shipping cartons); shown as a 0.7x–1.4x range. */
export function dieEstimate(p: PriceInput) {
  if (familyOf(p.box) === "corr") return 0;
  const sp = toSpec(p), side = (Math.sqrt(blankM2(sp.t, sp.L, sp.W, sp.H)) * 1000) / 25.4;
  return Math.round((4 * side * 2.2 * P.die_per_inch) / 100) * 100;
}
/** Online box shops' stock sizes, as multiples of the best estimate (low, typical, high), for plain corrugated boxes. */
export function stockShopRange(p: PriceInput) {
  const f = familyOf(p.box);
  if (!(f === "corr" || f === "corr_diecut") || p.print !== "none") return null;
  const mid = priceRange(p).best, s = model.shop.stock_shop;
  return { lo: mid * s[0]!, hi: mid * s[2]! };
}

export type Comparable = (typeof model.comparables)[number];
/** Up to 4 real prices closest in box type, size, print and quantity; Snaplogo quotes are anonymised at source. */
export function realFor(p: PriceInput, qty = p.qty) {
  const sp = toSpec(p, qty), area = blankM2(sp.t, sp.L, sp.W, sp.H);
  return model.comparables.filter(c => c.t === sp.t)
    .map(c => ({ ...c, d: Math.abs(Math.log(blankM2(sp.t, c.L, c.W, c.H) / area)) + ((c.print === "none") === (sp.print === "none") ? 0 : 0.5) + (c.qty ? Math.abs(Math.log(c.qty / sp.qty)) * 0.3 : 0.4) + (c.kind === "snaplogo_quote" ? -0.2 : 0) }))
    .sort((a, b) => a.d - b.d).slice(0, 4);
}
export const sellerLabel = (c: Comparable) => c.seller + (c.sellerType === "online_box_shop" ? " (online shop, stock size)" : c.sellerType === "print_platform" ? " (online print platform)" : "");
