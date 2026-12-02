import { forwardRef, useState, type Dispatch, type SetStateAction } from "react";
import { FIT, HI, KRAFT_NOTE, LO, PRICE_FINISHES, PRICE_TYPES, defaultsFor, dieEstimate, familyOf, priceRange, realFor, sellerLabel, stockShopRange, type BoxTypeId, type PriceFinish, type PriceInput, type PrintOpt } from "./price-model";
import { fmt, inr, inrT, monthYear } from "./bits";

/** rev changes only when the box is replaced from outside the form, so typed values are never rewritten mid-edit. */
export type PriceState = { P: PriceInput; key: string; rev?: number };
export const priceInputFrom = (box: BoxTypeId, qty: number, print: PrintOpt = "none", fin: PriceFinish[] = []): PriceInput => ({ ...defaultsFor(box), qty, ply: 3, gsm: 300, print, fin });

type Unit = "in" | "cm" | "mm";
const PER_IN: Record<Unit, number> = { in: 1, cm: 2.54, mm: 25.4 };
const round = (v: number) => Math.round(v * 10) / 10;
const pct = (a: number, b: number) => `${Math.abs(Math.round((a / b - 1) * 100))}% ${a > b ? "more" : "less"}`;

type Props = { open: boolean; onToggle: (open: boolean) => void; state: PriceState; setState: Dispatch<SetStateAction<PriceState>> };
export const PriceCheck = forwardRef<HTMLDetailsElement, Props>(function PriceCheck({ open, onToggle, state, setState }, ref) {
  const P = state.P;
  const [unit, setUnit] = useState<Unit>("in");
  const replace = (next: PriceInput) => setState(s => ({ ...s, P: next, rev: (s.rev ?? 0) + 1 }));
  const patch = (p: Partial<PriceInput>) => setState(s => ({ ...s, P: { ...s.P, ...p } }));
  const dim = (v: string) => Math.max(0.2, (parseFloat(v) || 0) / PER_IN[unit]);
  const fam = familyOf(P.box);
  const r = priceRange(P);
  const plural = PRICE_TYPES.find(t => t.id === P.box)?.plural ?? "boxes";
  return (
    <details ref={ref} className="pc" id="price" open={open} onToggle={e => onToggle(e.currentTarget.open)}>
      <summary>
        <div>
          <h2>Estimate your price</h2>
          <p><span className="live">{inr(r.lo)} – {inr(r.hi)} per box</span> for {fmt(P.qty)} {plural}, {round(P.L)} × {round(P.W)} × {round(P.H)} in. What a Bengaluru factory should charge, before GST.</p>
        </div>
        <span className="tog"><span className="opened">Hide</span><span className="closed">Open</span></span>
      </summary>
      <div className="pcbody">
        <div className="pcform" key={`${state.rev ?? 0}-${unit}`}>
          <div className="full"><label htmlFor="bm-p-box">Box type</label>
            <select id="bm-p-box" value={P.box} onChange={e => replace({ ...P, ...defaultsFor(e.target.value as BoxTypeId) })}>{PRICE_TYPES.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}</select>
          </div>
          <div className="full"><span className="lab" id="bm-p-size">Outside size (L × W × H)</span>
            <div className="dims" role="group" aria-labelledby="bm-p-size">
              <input type="number" step="0.1" min="0.1" defaultValue={round(P.L * PER_IN[unit])} aria-label={`Length in ${unit}`} onChange={e => patch({ L: dim(e.target.value) })} />
              <input type="number" step="0.1" min="0.1" defaultValue={round(P.W * PER_IN[unit])} aria-label={`Width in ${unit}`} onChange={e => patch({ W: dim(e.target.value) })} />
              <input type="number" step="0.1" min="0.1" defaultValue={round(P.H * PER_IN[unit])} aria-label={`Height in ${unit}`} onChange={e => patch({ H: dim(e.target.value) })} />
              <select value={unit} aria-label="Unit" onChange={e => setUnit(e.target.value as Unit)}><option value="in">in</option><option value="cm">cm</option><option value="mm">mm</option></select>
            </div>
          </div>
          <div className={fam === "rigid" ? "full" : undefined}><label htmlFor="bm-p-qty">Quantity</label><input id="bm-p-qty" type="number" inputMode="numeric" step="50" min="50" defaultValue={P.qty} onChange={e => patch({ qty: Math.max(50, Math.floor(parseFloat(e.target.value) || 50)) })} /></div>
          {(fam === "corr" || fam === "corr_diecut") && (
            <div><label htmlFor="bm-p-board">Board</label><select id="bm-p-board" value={P.ply} onChange={e => patch({ ply: +e.target.value })}>{[3, 5, 7].map(v => <option key={v} value={v}>{v} ply</option>)}</select></div>
          )}
          {fam === "carton" && (
            <div><label htmlFor="bm-p-board">Board weight</label><select id="bm-p-board" value={P.gsm} onChange={e => patch({ gsm: +e.target.value })}>{[250, 280, 300, 350, 400].map(v => <option key={v} value={v}>{v} GSM</option>)}</select></div>
          )}
          <div className="full"><label htmlFor="bm-p-print">Printing</label>
            <select id="bm-p-print" value={P.print} onChange={e => patch({ print: e.target.value as PrintOpt })}>
              <option value="none">No print (plain)</option><option value="logo">Logo / 1–2 colours</option><option value="full">Full colour design</option>
            </select>
          </div>
          <div className="full"><span className="lab">Finishes</span><div className="chips">
            {PRICE_FINISHES.filter(f => !f.rigidOnly || P.box === "rigid").map(f => <button key={f.id} type="button" className="chip" aria-pressed={P.fin.includes(f.id)} onClick={() => patch({ fin: P.fin.includes(f.id) ? P.fin.filter(x => x !== f.id) : [...P.fin, f.id] })}>{f.name}</button>)}
          </div></div>
          <p className="hint full">Box type, quantity, printing and finishes follow your search.</p>
        </div>
        <PriceResults P={P} />
      </div>
    </details>
  );
});

function PriceResults({ P }: { P: PriceInput }) {
  const qty = Math.max(50, P.qty), fam = familyOf(P.box);
  const r = priceRange(P, qty), { best, lo, hi } = r;
  const mid = (p: Partial<PriceInput>, q = qty) => priceRange({ ...P, ...p }, q).best;
  const drivers: string[] = [];
  if (P.print !== "none" || P.fin.length) drivers.push(`Printing and finishes add about ${inr(best - mid({ print: "none", fin: [] }))} per box at this quantity${r.route === "digital" ? " (a run this short is usually printed digitally, with no plates)" : ""}.`);
  else drivers.push(`A logo print would add about ${inr(mid({ print: "logo" }) - best)} per box; a full-colour design about ${inr(mid({ print: "full" }) - best)}.`);
  if ((fam === "corr" || fam === "corr_diecut") && P.ply !== 5) drivers.push(`5 ply would cost about ${pct(mid({ ply: 5 }), best)}.`);
  if (fam === "carton") { const g = P.gsm >= 350 ? 300 : 350; drivers.push(`${g} GSM board would cost about ${pct(mid({ gsm: g }), best)}.`); }
  const half = Math.max(100, Math.round(qty / 2));
  drivers.push(`Ordering ${fmt(qty * 2)} instead would bring it to about ${inr(mid({}, qty * 2))} per box; ${fmt(half)} would be about ${inr(mid({}, half))}.`);
  const shop = stockShopRange(P);
  if (shop) drivers.push(`Online box shops sell stock sizes like this at roughly ${inr(shop.lo)} – ${inr(shop.hi)} per box, delivered, but only in fixed sizes.`);
  const qs = [...new Set([500, 1000, 2000, 5000, qty])].filter(q => q >= 100).sort((a, b) => a - b);
  const die = dieEstimate(P);
  const real = realFor(P, qty);
  const pos = (x: number) => Math.max(0, Math.min(100, ((x - lo * 0.8) / (hi * 1.2 - lo * 0.8)) * 100));
  return (
    <div className="pcres" aria-live="polite">
      <div className="note">Fair factory price per box, before GST <span className={`conf ${r.conf}`}>{r.conf} confidence</span></div>
      <div className="big num">{inr(lo)} – {inr(hi)} <small>best estimate {inr(best)}</small></div>
      <div className="rbar" aria-hidden="true"><div className="rail" /><div className="span" style={{ left: `${pos(lo)}%`, width: `${pos(hi) - pos(lo)}%` }} /><div className="best" style={{ left: `${pos(best)}%` }} /></div>
      <div className="sub">For {fmt(qty)} boxes: <b className="num">{inrT(lo * qty)} – {inrT(hi * qty)}</b> + 5% GST + freight</div>
      <table className="qtab"><thead><tr><th>Quantity</th><th>Per box</th><th>Order total</th></tr></thead>
        <tbody>{qs.map(q => { const b = mid({}, q); return <tr key={q} className={q === qty ? "me" : undefined}><td className="num">{fmt(q)}</td><td className="num">{inr(b * LO)} – {inr(b * HI)}</td><td className="num">{inrT(b * LO * q)} – {inrT(b * HI * q)}</td></tr>; })}</tbody>
      </table>
      <div className="sub">{die ? <>Plus a one-time cutting die of about <b className="num">{inrT(die * 0.7)} – {inrT(die * 1.4)}</b>{r.route === "offset" && P.print !== "none" ? " and printing plates" : ""}, usually charged separately and not again on repeat orders.</> : "A plain shipping carton needs no cutting die."} Print route: {r.method}.</div>
      <h4>What moves the price</h4><ul>{drivers.map(d => <li key={d}>{d}</li>)}</ul>
      <h4>Real prices for similar boxes</h4>
      {real.length ? real.map((x, i) => (
        <div key={i} className="comp"><span>{x.size}{x.spec ? ` · ${x.spec}` : ""}{x.qty ? ` · ${fmt(x.qty)} pcs` : ""}<br /><span className="note">{sellerLabel(x)}{x.date ? ` · ${monthYear(x.date)}` : ""}</span></span><b className="num">{inr(x.price)}</b></div>
      )) : <p className="note">No real prices for this box type yet.</p>}
      <p className="verdict">A quote inside this range is fair. Well above it, ask what's included. Well below it, check the board, ply and print before you pay an advance.</p>
      <p className="note" style={{ marginTop: 8 }}>Based on {r.basis}, input costs and the cost structure box makers use: board, converting, printing and finishes, plus a 15% margin. {KRAFT_NOTE} Tested on {FIT.heldOut.n} factory prices left out of the fit: {FIT.heldOut.inside} fell inside the range, with a median error of {Math.round(FIT.heldOut.medianError * 100)}%.</p>
    </div>
  );
}
