import { forwardRef, useState, type Dispatch, type SetStateAction } from "react";
import { FIN, type FinishId } from "./makers";
import { HI, LO, PRICE_TYPES, defaultsFor, family, priceModel, priceRange, realFor, type BoxTypeId, type PriceInput, type PrintOpt } from "./price-model";
import { fmt, inr, inrT, monthYear } from "./bits";

/** rev changes only when the box is replaced from outside the form, so typed values are never rewritten mid-edit. */
export type PriceState = { P: PriceInput; key: string; rev?: number };
export const priceInputFrom = (box: BoxTypeId, qty: number, print: PrintOpt = "none", fin: FinishId[] = []): PriceInput => ({ ...defaultsFor(box), qty, print, fin });

type Unit = "in" | "cm" | "mm";
const PER_IN: Record<Unit, number> = { in: 1, cm: 2.54, mm: 25.4 };
const pct = (a: number, b: number) => `${a > b ? "+" : "−"}${Math.abs(Math.round((a / b - 1) * 100))}%`;
const round = (v: number) => Math.round(v * 10) / 10;

type Props = { open: boolean; onToggle: (open: boolean) => void; state: PriceState; setState: Dispatch<SetStateAction<PriceState>> };
export const PriceCheck = forwardRef<HTMLDetailsElement, Props>(function PriceCheck({ open, onToggle, state, setState }, ref) {
  const P = state.P;
  const [unit, setUnit] = useState<Unit>("in");
  const replace = (next: PriceInput) => setState(s => ({ ...s, P: next, rev: (s.rev ?? 0) + 1 }));
  const patch = (p: Partial<PriceInput>) => setState(s => ({ ...s, P: { ...s.P, ...p } }));
  const dim = (v: string) => Math.max(0.5, (parseFloat(v) || 0) / PER_IN[unit]);
  const k = family(P.box).k;
  const r = priceRange(P);
  const name = PRICE_TYPES.find(t => t.id === P.box)?.name.toLowerCase() ?? "box";
  const boxName = name.endsWith("box") ? name + "es" : name + "s";
  return (
    <details ref={ref} className="pc" id="price" open={open} onToggle={e => onToggle(e.currentTarget.open)}>
      <summary>
        <div>
          <h2>Estimate your price</h2>
          <p><span className="live">{inr(r.lo)} – {inr(r.hi)} per box</span> for {fmt(P.qty)} {boxName}, {round(P.L)} × {round(P.W)} × {round(P.H)} in. What a Bengaluru factory should charge, before GST.</p>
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
          <div><label htmlFor="bm-p-qty">Quantity</label><input id="bm-p-qty" type="number" inputMode="numeric" step="50" min="50" defaultValue={P.qty} onChange={e => patch({ qty: Math.max(50, Math.floor(parseFloat(e.target.value) || 50)) })} /></div>
          {k === "corr" ? (
            <div><label htmlFor="bm-p-board">Board</label><select id="bm-p-board" value={P.ply} onChange={e => patch({ ply: +e.target.value })}>{[3, 5, 7].map(v => <option key={v} value={v}>{v} ply</option>)}</select></div>
          ) : k === "carton" ? (
            <div><label htmlFor="bm-p-board">Board weight</label><select id="bm-p-board" value={P.gsm} onChange={e => patch({ gsm: +e.target.value })}>{[250, 300, 350].map(v => <option key={v} value={v}>{v} GSM</option>)}</select></div>
          ) : (
            <div><label htmlFor="bm-p-board">Board</label><select id="bm-p-board" value={P.mm} onChange={e => patch({ mm: +e.target.value })}>{[1.5, 2, 2.5].map(v => <option key={v} value={v}>{v} mm greyboard</option>)}</select></div>
          )}
          <div className="full"><label htmlFor="bm-p-print">Printing</label>
            <select id="bm-p-print" value={P.print} onChange={e => patch({ print: e.target.value as PrintOpt })}>{([["none", "No print (plain)"], ["1", "Logo / 1 colour"], ["2", "2 colours"], ["full", "Full colour design"]] as const).map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
          </div>
          <div className="full"><span className="lab">Finishes</span><div className="chips">
            {(Object.keys(FIN) as FinishId[]).map(f => <button key={f} type="button" className="chip" aria-pressed={P.fin.includes(f)} onClick={() => patch({ fin: P.fin.includes(f) ? P.fin.filter(x => x !== f) : [...P.fin, f] })}>{FIN[f]}</button>)}
          </div></div>
          <p className="hint full">Box type, quantity, printing and finishes follow your search.</p>
        </div>
        <PriceResults P={P} />
      </div>
    </details>
  );
});

function PriceResults({ P }: { P: PriceInput }) {
  const qty = Math.max(50, P.qty), fam = family(P.box);
  const r = priceRange(P, qty), { best, lo, hi } = r;
  const per = (p: Partial<PriceInput>, q = qty) => priceModel({ ...P, ...p }, q).per;
  const drivers: string[] = [];
  if (P.print === "none") drivers.push(`A 1-colour logo would add about ${inr(per({ print: "1" }) - best)} per box; full colour about ${inr(per({ print: "full" }) - best)}.`);
  else drivers.push(`Printing (${r.method.toLowerCase()}) adds about ${inr(best - per({ print: "none" }))} per box over a plain box.`);
  if (P.fin.length) drivers.push(`Your finishes add about ${inr(best - per({ fin: [] }))} per box.`);
  if (fam.k === "corr") { const alt = P.ply === 5 ? 3 : 5, a = per({ ply: alt }); drivers.push(`${alt} ply would cost ${inr(a)} per box (${pct(a, best)}).`); }
  else if (fam.k === "carton") { const g = P.gsm === 350 ? 300 : 350, a = per({ gsm: g }); drivers.push(`${g} GSM board would cost ${inr(a)} per box (${pct(a, best)}).`); }
  else { const g = P.mm === 2.5 ? 2 : 2.5, a = per({ mm: g }); drivers.push(`${g} mm board would cost ${inr(a)} per box (${pct(a, best)}).`); }
  const half = Math.max(50, Math.round(qty / 2));
  drivers.push(`Ordering ${fmt(qty * 2)} instead would bring it to about ${inr(per({}, qty * 2))} per box; ${fmt(half)} would be about ${inr(per({}, half))}.`);
  if (fam.k === "corr" && P.print === "none" && !P.fin.length) { const b = per({}, 500); drivers.push(`Online box shops sell stock sizes near this at roughly ${inr(b * 1.25)} – ${inr(b * 1.7)} per box in small packs, but sizes are fixed.`); }
  const qs = [...new Set([500, 1000, 2000, 5000, qty])].sort((a, b) => a - b);
  const real = realFor(P.box, qty);
  const pos = (x: number) => Math.max(0, Math.min(100, ((x - lo * 0.8) / (hi * 1.2 - lo * 0.8)) * 100));
  const noDie = fam.shape === "rsc" || fam.shape === "rigid" || fam.shape === "tray";
  return (
    <div className="pcres" aria-live="polite">
      <div className="note">Fair factory price per box, before GST <span className={`conf ${r.conf}`}>{r.conf} confidence</span></div>
      <div className="big num">{inr(lo)} – {inr(hi)} <small>best estimate {inr(best)}</small></div>
      <div className="rbar" aria-hidden="true"><div className="rail" /><div className="span" style={{ left: `${pos(lo)}%`, width: `${pos(hi) - pos(lo)}%` }} /><div className="best" style={{ left: `${pos(best)}%` }} /></div>
      <div className="sub">For {fmt(qty)} boxes: <b className="num">{inrT(lo * qty)} – {inrT(hi * qty)}</b> + GST + freight</div>
      <table className="qtab"><thead><tr><th>Quantity</th><th>Per box</th><th>Order total</th></tr></thead>
        <tbody>{qs.map(q => { const b = per({}, q); return <tr key={q} className={q === qty ? "me" : undefined}><td className="num">{fmt(q)}</td><td className="num">{inr(b * LO)} – {inr(b * HI)}</td><td className="num">{inrT(b * LO * q)} – {inrT(b * HI * q)}</td></tr>; })}</tbody>
      </table>
      <div className="sub">{r.die && !noDie ? <>Plus a one-time cutting die of about <b className="num">{inrT(r.die * 0.7)} – {inrT(r.die * 1.4)}</b>, usually charged separately and not again on repeat orders.</> : "This box type usually needs no cutting die."} Printing method used: {r.method.toLowerCase()}.</div>
      <h4>What moves the price</h4><ul>{drivers.map(d => <li key={d}>{d}</li>)}</ul>
      <h4>Real prices for similar boxes</h4>
      {real.length ? real.map((x, i) => <div key={i} className="comp"><span>{x.spec}{x.qty ? ` · ${fmt(x.qty)} pcs` : ""}<br /><span className="note">Bengaluru manufacturer, quote to a Snaplogo brand · {monthYear(x.date)}</span></span><b className="num">{inr(x.price)}</b></div>)
        : <p className="note">No real quotes for this box type yet.</p>}
      <p className="verdict">A quote inside this range is fair. Well above it, ask what's included. Well below it, check the board, ply and print before you pay an advance.</p>
      <p className="note" style={{ marginTop: 8 }}>Based on {r.basis}, input costs and the way box makers build a price: board, converting, printing and finishes, plus a 15% margin. On 14 real prices we kept aside, the typical error was 24%, and the range held 10 of the 14.</p>
    </div>
  );
}
