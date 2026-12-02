/**
 * Refits the /lp/box-makers price model from real prices: a port of the pipeline's tools/price_model.py fit,
 * using the page's own cost function (src/components/lp/box-makers/price-model.ts, which mirrors cost()).
 *   npx tsx scripts/fit-box-price-model.ts snaplogo_quotes.jsonl price_points_usable.jsonl [--write]
 * - Rows: drop marketplace snippets and rows without box type, size, price or a known print; GST-inclusive ÷ 1.05.
 * - Factory rows (fit): factory-direct, not a stock-size seller, and 100+ pieces or a Snaplogo quote.
 * - k per family = exp(median(log(price ÷ cost with margin))); missing families borrow (corr_* plain/print 1.0).
 * - Held-out test: leave one seller out; band 0.75x–1.30x; median error = exp(median |log error|) − 1.
 * - Shop ratios: stock-size or online sellers with 100+ pieces, price ÷ (cost with setup, × k), Python quartiles.
 * Input rates (P) and evidence notes stay as they are in src/data/box-price-model.json. --write saves.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { famKey, rawCost, type BoxTypeId, type CostSpec, type PriceFinish, type PrintOpt } from "../src/components/lp/box-makers/price-model";

type Row = {
  seller: string; seller_type: string; city?: string; box_type: string; style?: string | null; l: number | null; w: number | null; h: number | null; unit: string | null;
  ply: number | null; board?: string | null; gsm_text?: string | null; print: string | null; finish?: string | null; qty: number | null; price_per_box: number | null;
  gst?: string; source_kind: string; date?: string | null; notes?: string | null;
};
const [quotesPath, pointsPath] = process.argv.slice(2).filter(a => !a.startsWith("--"));
if (!quotesPath || !pointsPath) { console.error("Usage: npx tsx scripts/fit-box-price-model.ts snaplogo_quotes.jsonl price_points_usable.jsonl [--write]"); process.exit(1); }
const write = process.argv.includes("--write");
const read = (p: string) => fs.readFileSync(p, "utf8").split("\n").filter(l => l.trim()).map(l => JSON.parse(l) as Row);
const modelPath = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../src/data/box-price-model.json");
const model = JSON.parse(fs.readFileSync(modelPath, "utf8"));
const MARGIN = 1 + model.P.margin;

const TYPE: Record<string, BoxTypeId> = { mailer: "mailer", shipping_carton: "shipping", mono_carton: "mono", food_box: "food", rigid_box: "rigid", die_cut_other: "die_cut" };
const MM: Record<string, number> = { in: 25.4, cm: 10, mm: 1 };
/* Sellers whose listed prices are for standard stock sizes (no custom setup or die). */
const STOCK_SELLERS = new Set(["Parul", "Pacfo", "Shiprocket", "Schmancy", "The", "Amazon.in"]);
const KEYS = ["corr_plain", "corr_print", "corr_diecut_plain", "corr_diecut_print", "carton", "rigid"];
const FALLBACK: Record<string, string> = { corr_diecut_print: "corr_diecut_plain", corr_print: "corr_plain", corr_diecut_plain: "corr_plain", carton: "corr_plain", rigid: "carton" };

function normPrint(r: Row): string {
  const p = (r.print ?? "unknown").toLowerCase();
  return /full|multi|cmyk/.test(p) ? "full colour" : p.includes("1") || p.includes("colour") ? "1-2 colour" : p === "none" || p === "plain" ? "none" : "unknown";
}
const PRINT_OPT: Record<string, PrintOpt> = { none: "none", "1-2 colour": "logo", "full colour": "full" };

/** to_spec(): sizes in mm, L ≥ W; cartons written L × W × H with H tallest; gsm only for cartons and food boxes. */
function toSpec(r: Row): CostSpec | null {
  const t = TYPE[r.box_type];
  if (!t || !r.l || !r.w || !r.h || !r.unit || !(r.unit in MM)) return null;
  const u = MM[r.unit]!;
  let [L, W] = [r.l * u, r.w * u].sort((a, b) => b - a) as [number, number];
  let H = r.h * u;
  if (t === "mono" && H < Math.max(L, W)) [W, L, H] = [r.l * u, r.w * u, r.h * u].sort((a, b) => a - b) as [number, number, number];
  const fin = (r.finish ?? "").toLowerCase(), board = `${(r.board ?? "").toLowerCase()} ${(r.gsm_text ?? "").toLowerCase()}`;
  let gsm: number | null = null;
  for (const g of [250, 280, 300, 350, 400]) if (board.includes(String(g)) && (t === "mono" || t === "food")) gsm = g;
  const f = new Set<PriceFinish>();
  if (fin.includes("lamination")) f.add("lamination");
  if (fin.includes("foil")) f.add("foil");
  if (fin.includes("spot uv")) f.add("spotuv");
  if ((r.style ?? "").toLowerCase().includes("magnet")) f.add("magnetic");
  return {
    t, L, W, H, qty: r.qty ?? 1000, ply: r.ply || 3, gsm: gsm ?? 300, print: PRINT_OPT[normPrint(r)] ?? "none", fin: f,
    whiteTop: board.includes("white") || board.includes("duplex"),
    stock: STOCK_SELLERS.has(r.seller.split(" ")[0]!) || (r.notes ?? "").toLowerCase().includes("stock"),
  };
}
const exGst = (r: Row) => (r.gst === "included" ? r.price_per_box! / 1.05 : r.price_per_box!);
/** cost(): price per box before GST with margin, scaled by k. */
const cost = (s: CostSpec, k = 1) => rawCost(s).tot * MARGIN * k;

type D = { r: Row; s: CostSpec; p: number };
const data: D[] = [];
for (const r of [...read(quotesPath), ...read(pointsPath)]) {
  const s = toSpec(r);
  if (!s || !r.price_per_box || normPrint(r) === "unknown" || r.source_kind === "marketplace_snippet") continue;
  data.push({ r, s, p: exGst(r) });
}
const median = (xs: number[]) => { const a = [...xs].sort((x, y) => x - y), m = a.length >> 1; return a.length % 2 ? a[m]! : (a[m - 1]! + a[m]!) / 2; };
/** Python statistics.quantiles(n=4), method "exclusive". */
function quartiles(xs: number[]): [number, number, number] {
  const d = [...xs].sort((a, b) => a - b), ld = d.length, m = ld + 1, n = 4, out: number[] = [];
  for (let i = 1; i < n; i++) {
    let j = Math.floor((i * m) / n);
    j = j < 1 ? 1 : j > ld - 1 ? ld - 1 : j;
    const delta = i * m - j * n;
    out.push((d[j - 1]! * (n - delta) + d[j]! * delta) / n);
  }
  return out as [number, number, number];
}
function fit(rows: D[]) {
  const by = new Map<string, number[]>();
  for (const { s, p } of rows) { const k = famKey(s); by.set(k, [...(by.get(k) ?? []), Math.log(p / cost(s))]); }
  return { k: Object.fromEntries([...by].map(([k, v]) => [k, Math.exp(median(v))])) as Record<string, number>, n: Object.fromEntries([...by].map(([k, v]) => [k, v.length])) as Record<string, number> };
}

const factory = data.filter(x => x.r.seller_type === "factory_direct" && !x.s.stock && ((x.r.qty ?? 0) >= 100 || x.r.source_kind === "snaplogo_quote"));
const retail = data.filter(x => (x.s.stock || ["online_box_shop", "print_platform"].includes(x.r.seller_type)) && (x.r.qty ?? 0) >= 100);
const { k: kFit, n: nFit } = fit(factory);
const k: Record<string, number> = { ...kFit };
for (const f of KEYS) if (!(f in k)) k[f] = f === "corr_plain" || f === "corr_print" ? 1 : k[FALLBACK[f]!] ?? 1;

const band = [Math.log(0.75), Math.log(1.3)] as const;
const errs: { seller: string; fam: string; p: number; m: number; e: number }[] = [];
for (const seller of new Set(factory.map(x => x.r.seller))) {
  const { k: kk } = fit(factory.filter(x => x.r.seller !== seller));
  for (const { r, s, p } of factory.filter(x => x.r.seller === seller)) {
    const kv = kk[famKey(s)] ?? kk[FALLBACK[famKey(s)] ?? ""];
    if (kv) errs.push({ seller: r.seller, fam: famKey(s), p, m: cost(s, kv), e: Math.log(p / cost(s, kv)) });
  }
}
const inside = errs.filter(e => e.e >= band[0] && e.e <= band[1]).length;
const medErr = Math.exp(median(errs.map(e => Math.abs(e.e)))) - 1;

const ratios: Record<string, number[]> = {};
for (const { s, p } of retail) {
  const kv = k[famKey(s)];
  if (kv) (ratios[s.stock ? "stock_shop" : "print_platform"] ??= []).push(p / cost({ ...s, stock: false }, kv));
}
const shop = Object.fromEntries(Object.entries(ratios).map(([t, v]) => [t, v.length >= 4 ? quartiles(v) : [Math.min(...v), median(v), Math.max(...v)]]));

const label = (r: Row) => { const p = normPrint(r); return p === "none" ? "plain" : p; };
const comparables = data.map(({ r, s, p }) => {
  const quote = r.source_kind === "snaplogo_quote";
  return {
    t: s.t, seller: quote ? `${r.city && r.city !== "unknown" ? r.city : "Indian"} manufacturer, quote to a Snaplogo brand` : r.seller,
    sellerType: r.seller_type, kind: r.source_kind, size: `${r.l}×${r.w}×${r.h} ${r.unit}`,
    spec: [r.ply ? `${r.ply} ply` : "", r.board ?? "", label(r), r.finish && !["none", "unknown"].includes(r.finish) ? r.finish : ""].filter(Boolean).join(" · "),
    qty: r.qty, price: Math.round(p * 100) / 100, L: Math.round(s.L), W: Math.round(s.W), H: Math.round(s.H), print: normPrint(r), date: r.date ?? "",
  };
});

const fx = (v: number) => v.toFixed(2);
console.log(`Rows used: ${data.length} (${factory.length} factory-direct with qty ≥ 100, ${retail.length} online shops / print platforms).\n`);
console.log("Scale factors by family (actual ÷ raw cost, median):");
for (const f of [...KEYS].sort()) console.log(`  ${f.padEnd(18)} ${fx(k[f]!)}${nFit[f] ? ` (from ${nFit[f]} prices)` : " (borrowed)"}  was ${fx(model.k[f] ?? 1)}`);
console.log(`\nHeld-out test (leave one seller out, ${errs.length} prices): ${inside} of ${errs.length} inside 0.75x–1.30x. Median absolute error ${Math.round(medErr * 100)}%.`);
for (const e of [...errs].sort((a, b) => a.seller.localeCompare(b.seller))) console.log(`  ${e.seller.slice(0, 30).padEnd(30)} ${e.fam.padEnd(18)} ${fx(e.p).padStart(7)} ${fx(e.m).padStart(7)} ${(Math.exp(e.e) - 1 >= 0 ? "+" : "") + Math.round((Math.exp(e.e) - 1) * 100)}%`);
console.log("\nOnline shops vs factory price (25th / median / 75th):");
for (const [t, v] of Object.entries(shop)) console.log(`  ${t}: ${v.map(fx).join(" / ")} (n=${ratios[t]!.length})  was ${(model.shop[t] ?? []).map(fx).join(" / ")}`);

if (write) {
  const out = { ...model, k, shop, comparables, fit: { asOf: new Date().toISOString().slice(0, 10), rows: data.length, fitRows: factory.length, heldOut: { n: errs.length, inside, medianError: Math.round(medErr * 1000) / 1000 } } };
  fs.writeFileSync(modelPath, JSON.stringify(out, null, 1) + "\n");
  console.log(`\nWrote ${path.relative(process.cwd(), modelPath)}`);
} else console.log("\nDry run. Add --write to save.");
