import type { Dispatch, SetStateAction } from "react";
import { FIN, type FinishId } from "./makers";
import { HI, LO, PRICE_TYPES, defaultsFor, family, priceModel, priceRange, realFor, type BoxTypeId, type PriceInput, type PrintOpt } from "./price-model";
import { Get3, fmt, inr, inrT } from "./bits";

/** rev changes only when the box is replaced from outside the form, so typed values are never rewritten mid-edit. */
export type PriceState = { P: PriceInput; key: string; rev?: number };
export const priceInputFrom = (box: BoxTypeId, qty: number, print: PrintOpt = "none", fin: FinishId[] = []): PriceInput => ({ ...defaultsFor(box), qty, print, fin });

const monthYear = (d: string) => { const t = new Date(d); return Number.isNaN(t.getTime()) ? d : t.toLocaleDateString("en-IN", { month: "short", year: "numeric" }); };
const pct = (a: number, b: number) => `${a > b ? "+" : "−"}${Math.abs(Math.round((a / b - 1) * 100))}%`;

export function PriceCheck({ state, setState, quoteHref, onMatch }: { state: PriceState; setState: Dispatch<SetStateAction<PriceState>>; quoteHref: string; onMatch: (P: PriceInput) => void }) {
  const P = state.P;
  const replace = (next: PriceInput) => setState(s => ({ ...s, P: next, rev: (s.rev ?? 0) + 1 }));
  const patch = (p: Partial<PriceInput>) => setState(s => ({ ...s, P: { ...s.P, ...p } }));
  const num = (v: string, min: number) => Math.max(min, parseFloat(v) || min);
  const k = family(P.box).k;
  return (
    <>
      <div className="pagehead"><h1 id="bm-h1" tabIndex={-1}>What should your box cost?</h1><p>A fair factory price range per box before GST, built the way box makers work it out: board, converting, printing and finishes, plus a margin.</p></div>
      <div className="pcols">
        <div className="box pform" key={state.rev ?? 0}>
          <h2>Your box</h2>
          <div className="try" style={{ marginBottom: 2 }}><span>Try:</span>
            <button className="chip" type="button" onClick={() => replace(priceInputFrom("mailer", 5000))}>Plain 3 ply mailer, 5,000</button>
            <button className="chip" type="button" onClick={() => replace(priceInputFrom("agar", 5000, "full"))}>Agarbatti box, 5,000</button>
          </div>
          <div className="field"><label htmlFor="bm-p-box">Box type</label>
            <select id="bm-p-box" value={P.box} onChange={e => replace({ ...P, ...defaultsFor(e.target.value as BoxTypeId) })}>{PRICE_TYPES.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}</select>
          </div>
          <div className="field"><label>Outside size, inches</label>
            <div className="dims">
              <input type="number" step="0.1" min="0.5" defaultValue={P.L} aria-label="Length in inches" onChange={e => patch({ L: num(e.target.value, 0.5) })} />
              <input type="number" step="0.1" min="0.5" defaultValue={P.W} aria-label="Width in inches" onChange={e => patch({ W: num(e.target.value, 0.5) })} />
              <input type="number" step="0.1" min="0.5" defaultValue={P.H} aria-label="Height in inches" onChange={e => patch({ H: num(e.target.value, 0.5) })} />
            </div>
            <p className="hint">Length × width × height</p>
          </div>
          <div className="field"><label htmlFor="bm-p-qty">Quantity</label><input id="bm-p-qty" type="number" inputMode="numeric" step="50" min="50" defaultValue={P.qty} onChange={e => patch({ qty: Math.floor(num(e.target.value, 50)) })} /></div>
          {k === "corr" ? (
            <div className="field"><label htmlFor="bm-p-board">Board strength</label><select id="bm-p-board" value={P.ply} onChange={e => patch({ ply: +e.target.value })}>{[3, 5, 7].map(v => <option key={v} value={v}>{v} ply</option>)}</select></div>
          ) : k === "carton" ? (
            <div className="field"><label htmlFor="bm-p-board">Board weight</label><select id="bm-p-board" value={P.gsm} onChange={e => patch({ gsm: +e.target.value })}>{[250, 300, 350].map(v => <option key={v} value={v}>{v} GSM</option>)}</select></div>
          ) : (
            <div className="field"><label htmlFor="bm-p-board">Board thickness</label><select id="bm-p-board" value={P.mm} onChange={e => patch({ mm: +e.target.value })}>{[1.5, 2, 2.5].map(v => <option key={v} value={v}>{v} mm greyboard</option>)}</select></div>
          )}
          <div className="field"><label htmlFor="bm-p-print">Printing</label>
            <select id="bm-p-print" value={P.print} onChange={e => patch({ print: e.target.value as PrintOpt })}>{([["none", "No print"], ["1", "1 colour"], ["2", "2 colours"], ["full", "Full colour"]] as const).map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
          </div>
          <div className="field"><label>Finishes</label><div className="chips">
            {(Object.keys(FIN) as FinishId[]).map(f => <button key={f} type="button" className="chip" aria-pressed={P.fin.includes(f)} onClick={() => patch({ fin: P.fin.includes(f) ? P.fin.filter(x => x !== f) : [...P.fin, f] })}>{FIN[f]}</button>)}
          </div></div>
          <p className="hint">Box type, quantity and printing carry over from your search.</p>
        </div>
        <div><PriceResults P={P} quoteHref={quoteHref} onMatch={onMatch} /></div>
      </div>
    </>
  );
}

function PriceResults({ P, quoteHref, onMatch }: { P: PriceInput; quoteHref: string; onMatch: (P: PriceInput) => void }) {
  const qty = Math.max(50, P.qty), fam = family(P.box);
  const r = priceRange(P, qty), { best, lo, hi } = r;
  const per = (p: Partial<PriceInput>, q = qty) => priceModel({ ...P, ...p }, q).per;
  const diffs: string[] = [];
  if (P.print === "none") diffs.push(`Adding 1 colour print would add about ${inr(per({ print: "1" }) - best)} per box. Full colour would add about ${inr(per({ print: "full" }) - best)}.`);
  else diffs.push(`Printing (${r.method.toLowerCase()}) adds about ${inr(best - per({ print: "none" }))} per box over an unprinted box.`);
  if (P.fin.length) diffs.push(`Your finishes add about ${inr(best - per({ fin: [] }))} per box.`);
  else diffs.push(`Matte lamination would add about ${inr(per({ fin: ["matte"] }) - best)} per box.`);
  if (fam.k === "corr") { const alt = P.ply === 5 ? 3 : 5, a = per({ ply: alt }); diffs.push(`${alt} ply would cost ${inr(a)} per box, ${pct(a, best)}.`); }
  else if (fam.k === "carton") { const g = P.gsm === 350 ? 300 : 350, a = per({ gsm: g }); diffs.push(`${g} GSM board would cost ${inr(a)} per box, ${pct(a, best)}.`); }
  else { const g = P.mm === 2.5 ? 2 : 2.5, a = per({ mm: g }); diffs.push(`${g} mm board would cost ${inr(a)} per box, ${pct(a, best)}.`); }
  const q2 = per({}, qty * 2);
  diffs.push(`At ${fmt(qty * 2)} pieces the price drops to about ${inr(q2)} per box, ${Math.round((1 - q2 / best) * 100)}% less.`);
  const plain = fam.k === "corr" && P.print === "none" && !P.fin.length;
  const stock500 = plain ? per({}, 500) : 0;
  const real = realFor(P.box, qty);
  const pos = (x: number) => Math.max(0, Math.min(100, ((x - lo * 0.8) / (hi * 1.2 - lo * 0.8)) * 100));
  const noDie = fam.shape === "rsc" || fam.shape === "rigid" || fam.shape === "tray";
  return (
    <>
      <div className="range">
        <p className="note">Fair factory price per box, before GST</p>
        <div className="big">{inr(lo)} to {inr(hi)} <small>per box</small></div>
        <div className="rbar" aria-hidden="true"><div className="rail" /><div className="span" style={{ left: `${pos(lo)}%`, width: `${pos(hi) - pos(lo)}%` }} /><div className="best" style={{ left: `${pos(best)}%` }} /></div>
        <div className="rscale"><span>{inr(lo)}</span><span>Best estimate {inr(best)}</span><span>{inr(hi)}</span></div>
        <p style={{ marginTop: 12 }}><span className={`conf ${r.conf}`}>{r.conf === "medium" ? "Medium confidence" : "Low confidence"}</span> <span className="note">Based on {r.basis}.</span></p>
        <p style={{ marginTop: 12, fontSize: 16 }}><b>{inrT(best * qty)}</b> for {fmt(qty)} pieces at the best estimate{r.die ? <>, plus a one-time die cost of about <b>{inrT(r.die)}</b></> : null}.</p>
        <p className="note" style={{ marginTop: 6 }}>{noDie ? "This box type does not need a die." : "The die is made once and reused for repeat orders of the same size."} Printing method used: {r.method.toLowerCase()}.</p>
      </div>
      <div className="box" style={{ marginTop: 14 }}><h2>Price at other quantities</h2>
        <div className="tablewrap"><table><thead><tr><th>Pieces</th><th className="r">Range per box</th><th className="r">Best per box</th><th className="r">Best total</th></tr></thead>
          <tbody>{[500, 1000, 2000, 5000].map(q => { const b = per({}, q); return <tr key={q} style={q === qty ? { fontWeight: 600 } : undefined}><td className="num">{fmt(q)}</td><td className="r num">{inr(b * LO)} to {inr(b * HI)}</td><td className="r num">{inr(b)}</td><td className="r num">{inrT(b * q)}</td></tr>; })}</tbody>
        </table></div>
      </div>
      <div className="box" style={{ marginTop: 14 }}><h2>What changes the price</h2><ul style={{ margin: 0, paddingLeft: 18, display: "grid", gap: 7 }}>{diffs.map(d => <li key={d}>{d}</li>)}</ul></div>
      {plain && <div className="box" style={{ marginTop: 14 }}><h2>Online box shops</h2><p>Stock-size boxes near this size sell for about {inr(stock500 * 1.25)} to {inr(stock500 * 1.7)} per box at 50 to 100 pieces. That is a different market from custom boxes, and sizes are fixed.</p></div>}
      <div className="box" style={{ marginTop: 14 }}><h2>Real prices for similar boxes</h2>
        {real.length ? (
          <div className="tablewrap"><table><thead><tr><th>Box</th><th className="r">Qty</th><th className="r">Per box</th></tr></thead>
            <tbody>{real.map((x, i) => <tr key={i}><td>{x.spec}<span className="src">Bengaluru manufacturer, quote to a Snaplogo brand, {monthYear(x.date)}</span></td><td className="r num">{x.qty ? fmt(x.qty) : "—"}</td><td className="r num">{inr(x.price)}</td></tr>)}</tbody>
          </table></div>
        ) : <p className="note">No real quotes for this box type yet.</p>}
        <p className="note" style={{ marginTop: 8 }}>Before GST. Quotes never show the manufacturer's name. A dash means the quantity was not given.</p>
      </div>
      <p className="note" style={{ marginTop: 12 }}>How accurate is this? On 14 real prices we kept aside to test it, the typical error was 24%, and the range above contained 10 of the 14.</p>
      <div className="nextbar" style={{ marginTop: 14 }}><p><b>Next:</b> see which manufacturers can make this box, then contact them directly.</p><a className="btn btn-accent" href="#find" onClick={() => onMatch(P)}>See matching manufacturers</a></div>
      <Get3 href={quoteHref} />
    </>
  );
}
