/**
 * Refits the /lp/box-makers price model's per-family calibration factors from real prices and rebuilds its reference prices.
 *   npx tsx scripts/fit-box-price-model.ts snaplogo_quotes.jsonl price_points_usable.jsonl [--write]
 * Input rates (P), the 0.75x–1.30x band, shop ratios and evidence notes stay as they are in src/data/box-price-model.json.
 * Fit rows: factory-direct prices for 100+ pieces that are not delivered (freight-included) prices.
 * k = median(price ÷ (raw cost × 1.15)) per family; a family with no fit rows keeps 1.0. Prints a report; --write saves.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { famKey, familyOf, rawCost, type BoxTypeId, type CostSpec, type PriceFinish, type PrintOpt } from "../src/components/lp/box-makers/price-model";

type Row = {
  seller: string; seller_type: string; city?: string; box_type: string; style?: string | null; l: number | null; w: number | null; h: number | null; unit: string;
  ply: number | null; board?: string | null; gsm_text?: string | null; print: string; finish?: string | null; qty: number | null; price_per_box: number;
  gst?: string; freight?: string; source_kind: string; date?: string | null;
};
const [quotesPath, pointsPath] = process.argv.slice(2).filter(a => !a.startsWith("--"));
if (!quotesPath || !pointsPath) { console.error("Usage: npx tsx scripts/fit-box-price-model.ts snaplogo_quotes.jsonl price_points_usable.jsonl [--write]"); process.exit(1); }
const write = process.argv.includes("--write");
const read = (p: string) => fs.readFileSync(p, "utf8").split("\n").filter(l => l.trim()).map(l => JSON.parse(l) as Row);
const rowsIn = [...read(quotesPath), ...read(pointsPath)];
const modelPath = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../src/data/box-price-model.json");
const model = JSON.parse(fs.readFileSync(modelPath, "utf8"));
const MARGIN = 1 + model.P.margin;

const TYPE: Record<string, BoxTypeId> = { mailer: "mailer", shipping_carton: "shipping", mono_carton: "mono", food_box: "food", rigid_box: "rigid", die_cut_other: "die_cut" };
const PRINT: Record<string, PrintOpt> = { none: "none", "1-2 colour": "logo", "full colour": "full" };
const MM: Record<string, number> = { in: 25.4, cm: 10, mm: 1 };
const usable = (r: Row) => r.source_kind !== "marketplace_snippet" && r.qty && r.print in PRINT && r.l && r.w && r.h && r.box_type in TYPE && r.unit in MM;
const exGst = (r: Row) => (r.gst === "included" ? r.price_per_box / 1.05 : r.price_per_box);

function spec(r: Row): CostSpec {
  const u = MM[r.unit]!, t = TYPE[r.box_type]!;
  let L = Math.round(r.l! * u), W = Math.round(r.w! * u);
  const H = Math.round(r.h! * u);
  if (t !== "mono") [L, W] = [Math.max(L, W), Math.min(L, W)];
  const board = (r.board ?? "").toLowerCase(), finish = (r.finish ?? "").toLowerCase(), style = (r.style ?? "").toLowerCase();
  const gsm = /(\d{3})\s*gsm/.exec(`${r.gsm_text ?? ""} ${board}`);
  const fin = new Set<PriceFinish>();
  if (finish.includes("lamination") || /\b(matte|gloss)\b/.test(finish)) fin.add("lamination");
  if (finish.includes("foil")) fin.add("foil");
  if (finish.includes("spot uv")) fin.add("spotuv");
  if (`${board} ${finish} ${style}`.includes("magnet")) fin.add("magnetic");
  return {
    t, L, W, H, qty: r.qty!, ply: r.ply ?? 3, gsm: gsm && (t === "mono" || t === "food") ? +gsm[1]! : 300, print: PRINT[r.print]!, fin,
    whiteTop: board.includes("duplex") || (board.includes("white") && /top|outside|both/.test(board)),
  };
}
const median = (xs: number[]) => { const s = [...xs].sort((a, b) => a - b), m = s.length >> 1; return s.length % 2 ? s[m]! : (s[m - 1]! + s[m]!) / 2; };
const ratio = (r: Row) => exGst(r) / (rawCost(spec(r)).tot * MARGIN);
function fitK(rows: Row[]) {
  const by = new Map<string, number[]>();
  for (const r of rows) { const k = famKey(spec(r)); by.set(k, [...(by.get(k) ?? []), ratio(r)]); }
  return Object.fromEntries([...by].map(([k, v]) => [k, median(v)])) as Record<string, number>;
}
const KEYS = ["corr_diecut_plain", "corr_diecut_print", "carton", "rigid", "corr_plain", "corr_print"];
/** A family with no fit rows borrows its print/plain sibling, else 1.0. */
const kFor = (K: Record<string, number>, key: string) => K[key] ?? K[key.replace(/_(print|plain)$/, m => (m === "_print" ? "_plain" : "_print"))] ?? 1;
const predict = (r: Row, K: Record<string, number>) => rawCost(spec(r)).tot * MARGIN * kFor(K, famKey(spec(r)));

const rows = rowsIn.filter(usable);
const fitRows = rows.filter(r => r.seller_type === "factory_direct" && r.qty! >= 100 && r.freight !== "included");
const K = fitK(fitRows);
const k = Object.fromEntries(KEYS.map(key => [key, K[key] ?? 1]));
const [lo, hi] = [Math.exp(model.band[0]), Math.exp(model.band[1])];
const held = fitRows.map(r => { const m = predict(r, fitK(fitRows.filter(x => x.seller !== r.seller))); return { r, m, e: exGst(r) / m - 1 }; });
const inside = held.filter(h => exGst(h.r) / h.m >= lo && exGst(h.r) / h.m <= hi).length;
const medErr = median(held.map(h => Math.abs(h.e)));

const PRINT_LABEL: Record<string, string> = { none: "plain", "1-2 colour": "1-2 colour", "full colour": "full colour" };
const num = (v: number) => String(Math.round(v * 10) / 10);
const comparables = rows.map(r => {
  const s = spec(r), quote = r.source_kind === "snaplogo_quote";
  const finish = r.finish && !["none", "unknown"].includes(r.finish) ? r.finish : "";
  return {
    t: s.t, seller: quote ? `${r.city && r.city !== "unknown" ? r.city : "Indian"} manufacturer, quote to a Snaplogo brand` : r.seller,
    sellerType: r.seller_type, kind: r.source_kind, size: `${num(r.l!)}×${num(r.w!)}×${num(r.h!)} ${r.unit}`,
    spec: [r.ply ? `${r.ply} ply` : "", r.board ?? "", PRINT_LABEL[r.print] ?? r.print, finish].filter(Boolean).join(" · "),
    qty: r.qty, price: Math.round(exGst(r) * 100) / 100, L: s.L, W: s.W, H: s.H, print: r.print, date: r.date ?? "",
  };
});

const pct = (v: number) => `${v >= 0 ? "+" : ""}${Math.round(v * 100)}%`;
console.log(`Rows usable: ${rows.length} (fit rows: ${fitRows.length} factory-direct, 100+ pcs, not delivered prices)\n`);
console.log("Calibration factors (median of price ÷ cost with margin):");
for (const key of KEYS) console.log(`  ${key.padEnd(18)} ${k[key]!.toFixed(4)}  (was ${(model.k[key] ?? 1).toFixed(4)}; ${fitRows.filter(r => famKey(spec(r)) === key).length} prices)`);
console.log(`\nHeld-out test (leave one seller out): ${inside} of ${held.length} inside 0.75x–1.30x, median error ${Math.round(medErr * 100)}%`);
for (const h of held) console.log(`  ${h.r.seller.slice(0, 28).padEnd(28)} ${famKey(spec(h.r)).padEnd(18)} actual ₹${exGst(h.r).toFixed(2).padStart(7)}  model ₹${h.m.toFixed(2).padStart(7)}  ${pct(h.e)}`);
console.log(`\nReference prices: ${comparables.length} (marketplace snippets and rows without quantity, print or size left out)`);

if (write) {
  const out = { ...model, k, comparables, fit: { asOf: new Date().toISOString().slice(0, 10), rows: rows.length, fitRows: fitRows.length, heldOut: { n: held.length, inside, medianError: Math.round(medErr * 1000) / 1000 } } };
  fs.writeFileSync(modelPath, JSON.stringify(out, null, 1) + "\n");
  console.log(`\nWrote ${path.relative(process.cwd(), modelPath)}`);
} else console.log("\nDry run. Add --write to save.");
void familyOf;
