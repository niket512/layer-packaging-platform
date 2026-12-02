import { forwardRef, useEffect, useState, type Dispatch, type ReactNode, type SetStateAction } from "react";
import { FIT, HI, KRAFT_NOTE, LO, PRICE_FINISHES, PRICE_TYPES, defaultsFor, dieEstimate, familyOf, optionDelta, priceRange, realFor, sellerLabel, stockShopRange, type BoxTypeId, type PriceFinish, type PriceInput, type PrintOpt } from "./price-model";
import { RupeeIcon, fmt, inr, inrT, monthYear } from "./bits";

/** rev changes only when the box is replaced from outside the form, so typed values are never rewritten mid-edit. */
export type PriceState = { P: PriceInput; key: string; rev?: number };
export const priceInputFrom = (box: BoxTypeId, qty: number, print: PrintOpt = "none", fin: PriceFinish[] = []): PriceInput => ({ ...defaultsFor(box), qty, ply: 3, gsm: 300, print, fin });

type Unit = "in" | "cm";
const PER_IN: Record<Unit, number> = { in: 1, cm: 2.54 };
const round = (v: number) => Math.round(v * 10) / 10;
const half = (v: number) => Math.max(1, Math.round(v * 2) / 2);
const plus = (v: number) => (v >= 0.05 ? `+${inr(v)}` : "");
const QTYS = [250, 500, 1000, 2000, 5000];
const kLabel = (q: number) => (q >= 1000 ? `${q / 1000}k` : String(q));
/* Small, medium and large versions of each box type's typical size (inches). */
const SIZES = [["Small", 0.7], ["Medium", 1], ["Large", 1.4]] as const;
const sizeOf = (box: BoxTypeId, f: number) => { const d = defaultsFor(box); return { L: half(d.L * f), W: half(d.W * f), H: half(d.H * f) }; };
const sameSize = (a: { L: number; W: number; H: number }, b: { L: number; W: number; H: number }) => Math.abs(a.L - b.L) + Math.abs(a.W - b.W) + Math.abs(a.H - b.H) < 0.05;

const Step = ({ title, children }: { title: string; children: ReactNode }) => (
  <div className="pc-step"><div className="pc-step-h">{title}</div>{children}</div>
);
const SHORT: Record<BoxTypeId, string> = { mailer: "Mailer", shipping: "Shipping carton", mono: "Mono carton", food: "Food box", rigid: "Rigid box", die_cut: "Die-cut box" };

type Props = { open: boolean; onToggle: (open: boolean) => void; state: PriceState; setState: Dispatch<SetStateAction<PriceState>>; onPickQty: (q: number) => void };
/**
 * Fair-price check, kept quiet: the price on top, four rows of plain preset buttons (box, size, quantity, printing),
 * optional extras, a one-line quote check, and everything else in one fold.
 * On phones it folds to the price and one button that opens the picks.
 */
export const PriceCheck = forwardRef<HTMLDivElement, Props>(function PriceCheck({ open, onToggle, state, setState, onPickQty }, ref) {
  const P = state.P, qty = Math.max(50, P.qty);
  const [unit, setUnit] = useState<Unit>("in");
  const [qtyText, setQtyText] = useState("");
  const [custom, setCustom] = useState(false);
  const [quote, setQuote] = useState("");
  useEffect(() => setQtyText(QTYS.includes(qty) ? "" : String(qty)), [qty]);
  const replace = (next: PriceInput) => setState(s => ({ ...s, P: next, rev: (s.rev ?? 0) + 1 }));
  const patch = (p: Partial<PriceInput>) => setState(s => ({ ...s, P: { ...s.P, ...p } }));
  const dim = (v: string) => Math.max(0.2, (parseFloat(v) || 0) / PER_IN[unit]);
  const typeQty = (v: string) => { setQtyText(v); const q = Math.round(+v); if (q >= 50) onPickQty(q); };

  const fam = familyOf(P.box), corr = fam === "corr" || fam === "corr_diecut";
  const r = priceRange(P, qty), { lo, hi } = r;
  const mid = (p: Partial<PriceInput>, q = qty) => priceRange({ ...P, ...p }, q).best;
  const addPrint = (print: PrintOpt) => (print === "none" ? 0 : optionDelta({ ...P, print: "none" }, { print }, qty));
  const addPly = (ply: number) => (ply === 3 ? 0 : optionDelta({ ...P, ply: 3 }, { ply }, qty));
  const addFin = (f: PriceFinish) => Math.abs(optionDelta(P, { fin: P.fin.includes(f) ? P.fin.filter(x => x !== f) : [...P.fin, f] }, qty));
  const toggleFin = (f: PriceFinish) => patch({ fin: P.fin.includes(f) ? P.fin.filter(x => x !== f) : [...P.fin, f] });
  const finishes = PRICE_FINISHES.filter(f => !f.rigidOnly || P.box === "rigid");
  const sizePick = SIZES.find(([, f]) => sameSize(P, sizeOf(P.box, f)))?.[0] ?? null;
  const showCustom = custom || !sizePick;
  const extras = P.fin.length + (corr && P.ply !== 3 ? 1 : 0) + (fam === "carton" && P.gsm !== 300 ? 1 : 0);

  const q = parseFloat(quote.replace(/[^\d.]/g, ""));
  const verdict = !(q > 0) ? null : q < lo ? "lo" : q > hi ? "hi" : "ok";
  const qs = [...new Set([500, 1000, 2000, 5000, qty])].filter(x => x >= 100).sort((a, b) => a - b);
  const die = dieEstimate(P);
  const shop = stockShopRange(P);
  const real = realFor(P, qty);
  return (
    <div ref={ref} id="price" className={`bench pc${open ? "" : " folded"}`} style={{ scrollMarginTop: 72 }}>
      <section className="bench-head">
        <div className="pc-title"><RupeeIcon /><span>Price guide</span></div>
        <p className="pc-sub">What factories usually charge for this box. Not a quote: makers quote you directly on WhatsApp or a call.</p>
        <div className="pc-price" aria-live="polite"><span className="num">{inr(lo)} – {inr(hi)}</span><span className="per">per box</span></div>
        <p className="pc-total">{inrT(lo * qty)} – {inrT(hi * qty)} for {fmt(qty)} · before GST</p>
        <button type="button" className="btn bench-more" aria-expanded={open} aria-controls="bm-pc-box" onClick={() => onToggle(!open)}>{open ? "Done" : "Change box, size or quantity"}</button>
      </section>

      <section className="pc-form" id="bm-pc-box" key={`${state.rev ?? 0}-${unit}`}>
        <Step title="Box">
          <div className="pc-opts box">{PRICE_TYPES.map(t => (
            <button key={t.id} type="button" title={t.name} aria-pressed={P.box === t.id} onClick={() => { setCustom(false); replace({ ...P, ...defaultsFor(t.id) }); }}>{SHORT[t.id]}</button>
          ))}</div>
        </Step>
        <Step title={`Size · ${round(P.L)} × ${round(P.W)} × ${round(P.H)} in`}>
          <div className="pc-opts">
            {SIZES.map(([name, f]) => { const s = sizeOf(P.box, f); return (
              <button key={name} type="button" aria-pressed={!showCustom && sizePick === name} onClick={() => { setCustom(false); replace({ ...P, ...s }); }} title={`${s.L} × ${s.W} × ${s.H} in`}>{name}</button>
            ); })}
            <button type="button" aria-pressed={showCustom} onClick={() => setCustom(true)}>Custom</button>
          </div>
          {showCustom && (
            <div className="pc-dims" role="group" aria-label="Your size">
              {([["L", "Length"], ["W", "Width"], ["H", "Height"]] as const).map(([k, name], i) => (
                <label key={k} className="pc-dim">
                  {i > 0 && <span className="x" aria-hidden="true">×</span>}
                  <input type="number" inputMode="decimal" step="0.1" min="0.1" defaultValue={round(P[k] * PER_IN[unit])} aria-label={`${name} in ${unit}`} onChange={e => patch({ [k]: dim(e.target.value) })} />
                  <small>{name}</small>
                </label>
              ))}
              <div className="seg unit" role="group" aria-label="Unit">{(["in", "cm"] as const).map(u => <button key={u} type="button" aria-pressed={unit === u} onClick={() => setUnit(u)}>{u}</button>)}</div>
            </div>
          )}
        </Step>
        <Step title="Quantity">
          <div className="pc-opts q">
            {QTYS.map(x => <button key={x} type="button" aria-pressed={qty === x} onClick={() => onPickQty(x)}>{kLabel(x)}</button>)}
            <label className="pc-other"><input type="number" inputMode="numeric" min={50} step={50} placeholder="Other" value={qtyText} onChange={e => typeQty(e.target.value)} aria-label="Other quantity" /></label>
          </div>
        </Step>
        <Step title="Printing">
          <div className="pc-opts">
            {([["none", "Plain", "No print"], ["logo", "Logo", "1–2 colour logo"], ["full", "Full colour", "Full-colour design"]] as const).map(([v, name, tip]) => (
              <button key={v} type="button" title={`${tip}${plus(addPrint(v)) ? `, ${plus(addPrint(v))} per box` : ""}`} aria-pressed={P.print === v} onClick={() => patch({ print: v })}>{name}</button>
            ))}
          </div>
        </Step>
        <details className="pc-extras" open={extras > 0}>
          <summary>Extras <span>{extras ? `${extras} added` : "board, finishes"}</span></summary>
          <div className="pc-extras-body">
            {corr && <div className="pc-opts">{[3, 5, 7].map(v => <button key={v} type="button" title={v === 3 ? "Standard" : `${plus(addPly(v))} per box`} aria-pressed={P.ply === v} onClick={() => patch({ ply: v })}>{v} ply</button>)}</div>}
            {fam === "carton" && <div className="pc-opts">{[250, 300, 350, 400].map(v => <button key={v} type="button" aria-pressed={P.gsm === v} onClick={() => patch({ gsm: v })}>{v} GSM</button>)}</div>}
            <div className="pc-chips">{finishes.map(f => (
              <button key={f.id} type="button" className="chip" title={`${plus(addFin(f.id))} per box`} aria-pressed={P.fin.includes(f.id)} onClick={() => toggleFin(f.id)}>{f.name}</button>
            ))}</div>
          </div>
        </details>
      </section>

      <section className="pc-check">
        <label className="pc-quote"><span className="l">Got a quote?</span><span>₹</span><input type="text" inputMode="decimal" placeholder="per box" value={quote} onChange={e => setQuote(e.target.value)} aria-label="Quoted price per box" /></label>
        {verdict === "ok" && <p className="pc-verdict ok"><b>Fair</b> for this box.</p>}
        {verdict === "lo" && <p className="pc-verdict lo"><b>Low.</b> Check board, ply and print before paying an advance.</p>}
        {verdict === "hi" && <p className="pc-verdict hi"><b>High.</b> Ask what's included and get a second quote.</p>}
      </section>

      <details className="pc-more">
        <summary>More detail</summary>
        <div className="pc-more-body">
          <div className="sec-h"><span className="kicker">Price at other quantities</span><span className="note">Tap a row to use it</span></div>
          <div className="tiers">
            <div className="tr th" aria-hidden="true"><span>Qty</span><span>Per box</span><span>Order total</span></div>
            {qs.map(x => { const b = mid({}, x); return (
              <button key={x} type="button" className={`tr${x === qty ? " me" : ""}`} onClick={() => onPickQty(x)} aria-pressed={x === qty} aria-label={`Use ${fmt(x)} boxes`}>
                <span className="mono">{fmt(x)}</span><span className="mono">{inr(b * LO)} – {inr(b * HI)}</span><span className="mono">{inrT(b * LO * x)} – {inrT(b * HI * x)}</span>
              </button>); })}
          </div>
          {die > 0 && <p className="bench-note">A one-time cutting die adds about <span className="mono">{inrT(die * 0.7)} – {inrT(die * 1.4)}</span> to the first order.</p>}
          {shop && <p className="bench-note">Online box shops sell stock sizes like this at roughly <span className="mono">{inr(shop.lo)} – {inr(shop.hi)}</span> per box delivered, but only in fixed sizes.</p>}
          <div className="kicker" style={{ marginTop: 14 }}>Real prices for similar boxes</div>
          {real.length ? <div style={{ marginTop: 6 }}>{real.map((x, i) => (
            <div key={i} className="comp"><span>{x.size}{x.spec ? ` · ${x.spec}` : ""}{x.qty ? ` · ${fmt(x.qty)} pcs` : ""}<span className="s">{sellerLabel(x)}{x.date ? ` · ${monthYear(x.date)}` : ""}</span></span><b>{inr(x.price)}</b></div>
          ))}</div> : <p className="note" style={{ marginTop: 4 }}>No real prices for this box type yet.</p>}
          <p className="note" style={{ marginTop: 12 }}>Built the way box makers price a job: board, cutting and pasting, printing ({r.method}) and finishes, plus a 15% margin, checked against {r.basis} ({r.conf} confidence). {KRAFT_NOTE} Tested on {FIT.heldOut.n} factory prices left out of the fit: {FIT.heldOut.inside} fell inside the range, median error {Math.round(FIT.heldOut.medianError * 100)}%.</p>
        </div>
      </details>
    </div>
  );
});
