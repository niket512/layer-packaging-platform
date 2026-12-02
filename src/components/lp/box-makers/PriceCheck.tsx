import { forwardRef, useEffect, useState, type Dispatch, type ReactNode, type SetStateAction } from "react";
import { FIT, HI, KRAFT_NOTE, LO, PRICE_FINISHES, PRICE_TYPES, defaultsFor, dieEstimate, familyOf, optionDelta, priceRange, realFor, sellerLabel, stockShopRange, type BoxTypeId, type PriceFinish, type PriceInput, type PrintOpt } from "./price-model";
import { RupeeIcon, fmt, inr, inrT, monthYear } from "./bits";

/** rev changes only when the box is replaced from outside the form, so typed values are never rewritten mid-edit. */
export type PriceState = { P: PriceInput; key: string; rev?: number };
export const priceInputFrom = (box: BoxTypeId, qty: number, print: PrintOpt = "none", fin: PriceFinish[] = []): PriceInput => ({ ...defaultsFor(box), qty, ply: 3, gsm: 300, print, fin });

type Unit = "in" | "cm";
const PER_IN: Record<Unit, number> = { in: 1, cm: 2.54 };
const round = (v: number) => Math.round(v * 10) / 10;
const plus = (v: number) => (v >= 0.05 ? `+${inr(v)}` : "no extra");

/** A row of tap buttons for one choice; each can show what it adds per box. */
function Seg<T extends string | number>({ label, value, options, onPick }: { label: string; value: T; options: { v: T; name: string; add?: string }[]; onPick: (v: T) => void }) {
  return (
    <div className="pc-field">
      <span className="pc-lab">{label}</span>
      <div className="seg" role="group" aria-label={label}>
        {options.map(o => (
          <button key={String(o.v)} type="button" aria-pressed={value === o.v} onClick={() => onPick(o.v)}>
            {o.name}{o.add && <small>{o.add}</small>}
          </button>
        ))}
      </div>
    </div>
  );
}
const Field = ({ label, htmlFor, children, hint }: { label: string; htmlFor?: string; children: ReactNode; hint?: ReactNode }) => (
  <div className="pc-field">{htmlFor ? <label className="pc-lab" htmlFor={htmlFor}>{label}</label> : <span className="pc-lab">{label}</span>}{children}{hint && <span className="pc-hint">{hint}</span>}</div>
);

type Props = { open: boolean; onToggle: (open: boolean) => void; state: PriceState; setState: Dispatch<SetStateAction<PriceState>>; onPickQty: (q: number) => void };
/**
 * Fair-price check, in three parts: the answer (price per box, order total, what a quote above or below means),
 * "Your box" inputs as plain fields and tap buttons that show what each option adds, and a fold with volume breaks,
 * real prices and the method. On phones the inputs open from one clear button.
 */
export const PriceCheck = forwardRef<HTMLDivElement, Props>(function PriceCheck({ open, onToggle, state, setState, onPickQty }, ref) {
  const P = state.P, qty = Math.max(50, P.qty);
  const [unit, setUnit] = useState<Unit>("in");
  const [qtyText, setQtyText] = useState(String(qty));
  useEffect(() => setQtyText(String(qty)), [qty]);
  const replace = (next: PriceInput) => setState(s => ({ ...s, P: next, rev: (s.rev ?? 0) + 1 }));
  const patch = (p: Partial<PriceInput>) => setState(s => ({ ...s, P: { ...s.P, ...p } }));
  const dim = (v: string) => Math.max(0.2, (parseFloat(v) || 0) / PER_IN[unit]);
  const setQty = (v: string) => { setQtyText(v); const q = Math.round(+v); if (q >= 50) onPickQty(q); };
  const step = (dir: 1 | -1) => { const q = Math.max(50, qty + dir * (qty >= 1000 ? 500 : 100)); setQty(String(q)); };

  const fam = familyOf(P.box), corr = fam === "corr" || fam === "corr_diecut";
  const r = priceRange(P, qty), { lo, hi } = r;
  const mid = (p: Partial<PriceInput>, q = qty) => priceRange({ ...P, ...p }, q).best;
  /* What an option adds per box on its own, against the plain or lightest choice. */
  const addPrint = (print: PrintOpt) => (print === "none" ? 0 : optionDelta({ ...P, print: "none" }, { print }, qty));
  const addPly = (ply: number) => (ply === 3 ? 0 : optionDelta({ ...P, ply: 3 }, { ply }, qty));
  const addFin = (f: PriceFinish) => Math.abs(optionDelta(P, { fin: P.fin.includes(f) ? P.fin.filter(x => x !== f) : [...P.fin, f] }, qty));
  const toggleFin = (f: PriceFinish) => patch({ fin: P.fin.includes(f) ? P.fin.filter(x => x !== f) : [...P.fin, f] });
  const finishes = PRICE_FINISHES.filter(f => !f.rigidOnly || P.box === "rigid");

  const qs = [...new Set([500, 1000, 2000, 5000, qty])].filter(q => q >= 100).sort((a, b) => a - b);
  const die = dieEstimate(P);
  const shop = stockShopRange(P);
  const real = realFor(P, qty);
  const confText = { high: "High confidence", medium: "Medium confidence", low: "Rough guide" }[r.conf as "high" | "medium" | "low"] ?? "Rough guide";
  return (
    <div ref={ref} id="price" className={`bench pc${open ? "" : " folded"}`} style={{ scrollMarginTop: 72 }}>
      <section className="bench-head">
        <div className="pc-title"><RupeeIcon /><span>What should your box cost?</span></div>
        <p className="pc-sub">Fair factory price for <b>{fmt(qty)} {PRICE_TYPES.find(t => t.id === P.box)?.plural ?? "boxes"}</b>, {round(P.L)} × {round(P.W)} × {round(P.H)} in</p>
        <div className="pc-price" aria-live="polite"><span className="num">{inr(lo)} – {inr(hi)}</span><span className="per">per box</span></div>
        <div className="pc-total">{inrT(lo * qty)} – {inrT(hi * qty)} for the order · before 5% GST and delivery <span className={`conf ${r.conf}`} title={`Based on ${r.basis}.`}>{confText}</span></div>
        <ul className="pc-guide" aria-label="How to read a quote">
          <li className="lo"><b>Below {inr(lo)}</b><span>Check the board, ply and print before you pay an advance.</span></li>
          <li className="ok"><b>{inr(lo)} – {inr(hi)}</b><span>A fair price.</span></li>
          <li className="hi"><b>Above {inr(hi)}</b><span>Ask what's included: die, lamination, delivery.</span></li>
        </ul>
        {die > 0 && <p className="pc-die">Plus a one-time cutting die of about <b>{inrT(die * 0.7)} – {inrT(die * 1.4)}</b>, charged on the first order only.</p>}
        <button type="button" className="btn bench-more" aria-expanded={open} aria-controls="bm-pc-box" onClick={() => onToggle(!open)}>{open ? "Hide box details" : "Enter your box details"}</button>
      </section>

      <section className="pc-form" id="bm-pc-box" key={`${state.rev ?? 0}-${unit}`}>
        <div className="pc-h">Your box <span>Change anything and the price updates</span></div>
        <Field label="Box type" htmlFor="bm-p-box">
          <select id="bm-p-box" className="sel" value={P.box} onChange={e => replace({ ...P, ...defaultsFor(e.target.value as BoxTypeId) })}>{PRICE_TYPES.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}</select>
        </Field>
        <div className="pc-field">
          <span className="pc-lab" id="bm-p-size">Outside size</span>
          <div className="pc-dims" role="group" aria-labelledby="bm-p-size">
            {([["L", "Length"], ["W", "Width"], ["H", "Height"]] as const).map(([k, name], i) => (
              <label key={k} className="pc-dim">
                {i > 0 && <span className="x" aria-hidden="true">×</span>}
                <input type="number" inputMode="decimal" step="0.1" min="0.1" defaultValue={round(P[k] * PER_IN[unit])} aria-label={`${name} in ${unit}`} onChange={e => patch({ [k]: dim(e.target.value) })} />
                <small>{name}</small>
              </label>
            ))}
            <div className="seg unit" role="group" aria-label="Unit">{(["in", "cm"] as const).map(u => <button key={u} type="button" aria-pressed={unit === u} onClick={() => setUnit(u)}>{u}</button>)}</div>
          </div>
        </div>
        <Field label="How many boxes" htmlFor="bm-p-qty" hint="Also hides makers whose stated minimum is higher.">
          <div className="pc-qty">
            <button type="button" aria-label="Fewer boxes" onClick={() => step(-1)}>−</button>
            <input id="bm-p-qty" type="number" inputMode="numeric" min={50} step={50} value={qtyText} onChange={e => setQty(e.target.value)} />
            <span>pcs</span>
            <button type="button" aria-label="More boxes" onClick={() => step(1)}>+</button>
          </div>
        </Field>
        {corr && <Seg label="Board strength" value={P.ply} onPick={v => patch({ ply: v })} options={[3, 5, 7].map(v => ({ v, name: `${v} ply`, add: plus(addPly(v)) }))} />}
        {fam === "carton" && <Seg label="Board weight" value={P.gsm} onPick={v => patch({ gsm: v })} options={[250, 300, 350, 400].map(v => ({ v, name: `${v} GSM` }))} />}
        <Seg label="Printing" value={P.print} onPick={v => patch({ print: v })} options={[
          { v: "none" as PrintOpt, name: "Plain", add: "no print" },
          { v: "logo" as PrintOpt, name: "Logo, 1–2 colours", add: plus(addPrint("logo")) },
          { v: "full" as PrintOpt, name: "Full colour", add: plus(addPrint("full")) },
        ]} />
        <div className="pc-field">
          <span className="pc-lab">Finishes <em>tap to add</em></span>
          <div className="pc-chips">{finishes.map(f => (
            <button key={f.id} type="button" className="chip" aria-pressed={P.fin.includes(f.id)} onClick={() => toggleFin(f.id)}>{f.name}<small>{plus(addFin(f.id))}</small></button>
          ))}</div>
        </div>
        <p className="note">Box type, quantity, printing and finishes also follow your search above.</p>
      </section>

      <details className="pc-more">
        <summary>Volume discounts, real prices and how we work this out</summary>
        <div className="pc-more-body">
          <div className="sec-h"><span className="kicker">Price at other quantities</span><span className="note">Tap a row to use it</span></div>
          <div className="tiers">
            <div className="tr th" aria-hidden="true"><span>Qty</span><span>Per box</span><span>Order total</span></div>
            {qs.map(q => { const b = mid({}, q); return (
              <button key={q} type="button" className={`tr${q === qty ? " me" : ""}`} onClick={() => onPickQty(q)} aria-pressed={q === qty} aria-label={`Use ${fmt(q)} boxes`}>
                <span className="mono">{fmt(q)}</span><span className="mono">{inr(b * LO)} – {inr(b * HI)}</span><span className="mono">{inrT(b * LO * q)} – {inrT(b * HI * q)}</span>
              </button>); })}
          </div>
          {shop && <p className="bench-note">Online box shops sell stock sizes like this at roughly <span className="mono">{inr(shop.lo)} – {inr(shop.hi)}</span> per box delivered, but only in fixed sizes.</p>}
          <div className="kicker" style={{ marginTop: 14 }}>Real prices for similar boxes</div>
          {real.length ? <div style={{ marginTop: 6 }}>{real.map((x, i) => (
            <div key={i} className="comp"><span>{x.size}{x.spec ? ` · ${x.spec}` : ""}{x.qty ? ` · ${fmt(x.qty)} pcs` : ""}<span className="s">{sellerLabel(x)}{x.date ? ` · ${monthYear(x.date)}` : ""}</span></span><b>{inr(x.price)}</b></div>
          ))}</div> : <p className="note" style={{ marginTop: 4 }}>No real prices for this box type yet.</p>}
          <p className="note" style={{ marginTop: 12 }}>Built the way box makers price a job: board, cutting and pasting, printing ({r.method}) and finishes, plus a 15% margin, checked against {r.basis}. {KRAFT_NOTE} Tested on {FIT.heldOut.n} factory prices left out of the fit: {FIT.heldOut.inside} fell inside the range, median error {Math.round(FIT.heldOut.medianError * 100)}%.</p>
        </div>
      </details>
    </div>
  );
});
