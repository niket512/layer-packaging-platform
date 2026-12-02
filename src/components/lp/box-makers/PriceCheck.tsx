import { forwardRef, useState, type Dispatch, type SetStateAction } from "react";
import { FIT, HI, KRAFT_NOTE, LO, PRICE_FINISHES, PRICE_TYPES, defaultsFor, dieEstimate, familyOf, optionDelta, priceRange, realFor, sellerLabel, stockShopRange, type BoxTypeId, type PriceFinish, type PriceInput, type PrintOpt } from "./price-model";
import { RupeeIcon, fmt, inr, inrT, monthYear } from "./bits";

/** rev changes only when the box is replaced from outside the form, so typed values are never rewritten mid-edit. */
export type PriceState = { P: PriceInput; key: string; rev?: number };
export const priceInputFrom = (box: BoxTypeId, qty: number, print: PrintOpt = "none", fin: PriceFinish[] = []): PriceInput => ({ ...defaultsFor(box), qty, ply: 3, gsm: 300, print, fin });

type Unit = "in" | "cm" | "mm";
const PER_IN: Record<Unit, number> = { in: 1, cm: 2.54, mm: 25.4 };
const round = (v: number) => Math.round(v * 10) / 10;
const shortName = (box: BoxTypeId) => (PRICE_TYPES.find(t => t.id === box)?.name ?? "Box").replace(/\s*\(.*\)$/, "");
const PRINT_LABEL: Record<PrintOpt, string> = { none: "plain", logo: "logo print", full: "full colour" };

type Mod = { id: string; name: string; detail: string; on: boolean; toggle: Partial<PriceInput> };

type Props = { open: boolean; onToggle: (open: boolean) => void; state: PriceState; setState: Dispatch<SetStateAction<PriceState>>; onPickQty: (q: number) => void };
/** Fair-price benchmark for the box in the search: order total, per-box range, volume breaks and what moves the price. */
export const PriceCheck = forwardRef<HTMLDivElement, Props>(function PriceCheck({ open, onToggle, state, setState, onPickQty }, ref) {
  const P = state.P, qty = Math.max(50, P.qty);
  const [unit, setUnit] = useState<Unit>("in");
  const replace = (next: PriceInput) => setState(s => ({ ...s, P: next, rev: (s.rev ?? 0) + 1 }));
  const patch = (p: Partial<PriceInput>) => setState(s => ({ ...s, P: { ...s.P, ...p } }));
  const dim = (v: string) => Math.max(0.2, (parseFloat(v) || 0) / PER_IN[unit]);
  const fam = familyOf(P.box), corr = fam === "corr" || fam === "corr_diecut";
  const r = priceRange(P, qty), { best, lo, hi } = r;
  const mid = (p: Partial<PriceInput>, q = qty) => priceRange({ ...P, ...p }, q).best;
  const pos = (x: number) => Math.max(2, Math.min(98, ((x - lo * 0.7) / (hi * 1.25 - lo * 0.7)) * 100));
  const size = `${round(P.L)} × ${round(P.W)} × ${round(P.H)} in`;
  const board = corr ? `${P.ply} ply` : fam === "carton" ? `${P.gsm} GSM` : "greyboard";

  const hasFin = (f: PriceFinish) => P.fin.includes(f);
  const withFin = (f: PriceFinish, on: boolean) => ({ fin: on ? P.fin.filter(x => x !== f) : [...P.fin, f] });
  const mods: Mod[] = [
    { id: "logo", name: "1–2 colour logo print", detail: corr ? "Flexo plate, one or two ink passes" : "Offset, two colours", on: P.print === "logo", toggle: { print: P.print === "logo" ? "none" : "logo" } },
    { id: "full", name: "Full-colour design", detail: corr ? "Offset-printed top liner, laminated to board" : "Four-colour offset", on: P.print === "full", toggle: { print: P.print === "full" ? "none" : "full" } },
    ...(corr ? [{ id: "ply5", name: "Heavier 5 ply board", detail: "More strength for courier and stacking", on: P.ply === 5, toggle: { ply: P.ply === 5 ? 3 : 5 } }] : []),
    ...PRICE_FINISHES.filter(f => !f.rigidOnly || P.box === "rigid").map(f => ({ id: f.id, name: f.name, detail: f.id === "lamination" ? "Matte, gloss or soft-touch film" : f.id === "foil" ? "Hot foil stamp, one block" : f.id === "spotuv" ? "Selective gloss on the print" : "Magnet set in lid and flap", on: hasFin(f.id), toggle: withFin(f.id, hasFin(f.id)) })),
  ];
  /* Each option's own production cost per box (positive), whether it is on or off. */
  const delta = (m: Mod) => (m.id === "logo" || m.id === "full"
    ? optionDelta({ ...P, print: "none" }, { print: m.id === "logo" ? "logo" : "full" }, qty)
    : Math.abs(optionDelta(P, m.toggle, qty)));

  const qs = [...new Set([500, 1000, 2000, 5000, qty])].filter(q => q >= 100).sort((a, b) => a - b);
  const die = dieEstimate(P);
  const shop = stockShopRange(P);
  const real = realFor(P, qty);
  const half = Math.max(100, Math.round(qty / 2));
  return (
    <div ref={ref} id="price" className={`bench${open ? "" : " folded"}`} style={{ scrollMarginTop: 72 }}>
      <section className="bench-head">
        <div className="bench-title">
          <span className="t"><RupeeIcon />Fair-price benchmark</span>
          <span className="specbadge" title={`${shortName(P.box)}, ${size}`}>{shortName(P.box)}</span>
        </div>
        <div className="bench-for">For <b className="num">{fmt(qty)}</b> boxes <span>(before 5% GST and freight)</span></div>
        <div className="bench-total" aria-live="polite">{inrT(lo * qty)} – {inrT(hi * qty)}</div>
        <div className="bench-unit"><span className="u">{inr(lo)} – {inr(hi)} / box</span><span className="muted">best {inr(best)} · <span className={`conf ${r.conf}`}>{r.conf}</span></span></div>
        <div className="gauge" aria-hidden="true">
          <div className="gauge-l"><span>Low: check the spec</span><span className="z">Fair range</span><span>High: ask why</span></div>
          <div className="gauge-t"><div className="gauge-z" style={{ left: `${pos(lo)}%`, right: `${100 - pos(hi)}%` }} /><div className="gauge-m" style={{ left: `${pos(best)}%` }} /></div>
          <div className="gauge-s"><span>{inr(lo)}</span><span>{inr(hi)}</span></div>
        </div>
        <details className="spec">
          <summary><span><b>{size}</b> · {board} · {PRINT_LABEL[P.print]}</span><span className="e">Edit box</span></summary>
          <div className="specform" key={`${state.rev ?? 0}-${unit}`}>
            <div className="full"><label className="kicker" htmlFor="bm-p-box">Box type</label>
              <select id="bm-p-box" className="sel" value={P.box} onChange={e => replace({ ...P, ...defaultsFor(e.target.value as BoxTypeId) })}>{PRICE_TYPES.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}</select>
            </div>
            <div className="full"><span className="kicker" id="bm-p-size">Outside size (L × W × H)</span>
              <div className="dims" role="group" aria-labelledby="bm-p-size">
                <input type="number" step="0.1" min="0.1" defaultValue={round(P.L * PER_IN[unit])} aria-label={`Length in ${unit}`} onChange={e => patch({ L: dim(e.target.value) })} />
                <input type="number" step="0.1" min="0.1" defaultValue={round(P.W * PER_IN[unit])} aria-label={`Width in ${unit}`} onChange={e => patch({ W: dim(e.target.value) })} />
                <input type="number" step="0.1" min="0.1" defaultValue={round(P.H * PER_IN[unit])} aria-label={`Height in ${unit}`} onChange={e => patch({ H: dim(e.target.value) })} />
                <select className="sel" value={unit} aria-label="Unit" onChange={e => setUnit(e.target.value as Unit)}><option value="in">in</option><option value="cm">cm</option><option value="mm">mm</option></select>
              </div>
            </div>
            {corr && <div><label className="kicker" htmlFor="bm-p-board">Board</label><select id="bm-p-board" className="sel" value={P.ply} onChange={e => patch({ ply: +e.target.value })}>{[3, 5, 7].map(v => <option key={v} value={v}>{v} ply</option>)}</select></div>}
            {fam === "carton" && <div><label className="kicker" htmlFor="bm-p-board">Board weight</label><select id="bm-p-board" className="sel" value={P.gsm} onChange={e => patch({ gsm: +e.target.value })}>{[250, 280, 300, 350, 400].map(v => <option key={v} value={v}>{v} GSM</option>)}</select></div>}
            <div className={corr || fam === "carton" ? undefined : "full"}><label className="kicker" htmlFor="bm-p-print">Printing</label>
              <select id="bm-p-print" className="sel" value={P.print} onChange={e => patch({ print: e.target.value as PrintOpt })}><option value="none">No print</option><option value="logo">Logo, 1–2 colours</option><option value="full">Full colour</option></select>
            </div>
            <p className="note full">Box type, quantity, printing and finishes follow your search.</p>
          </div>
        </details>
        <button type="button" className="btn sm bench-more" aria-expanded={open} onClick={() => onToggle(!open)}>{open ? "Hide price breakdown" : "Show price breakdown"}</button>
      </section>

      <section>
        <div className="sec-h"><span className="kicker">Volume price breaks</span><span className="note">Tap a row to use it</span></div>
        <div className="tiers">
          <div className="tr th" aria-hidden="true"><span>Qty</span><span>Per box</span><span>Order total</span></div>
          {qs.map(q => { const b = mid({}, q); return (
            <button key={q} type="button" className={`tr${q === qty ? " me" : ""}`} onClick={() => onPickQty(q)} aria-pressed={q === qty} aria-label={`Use ${fmt(q)} boxes`}>
              <span className="mono">{fmt(q)}</span><span className="mono">{inr(b * LO)} – {inr(b * HI)}</span><span className="mono">{inrT(b * LO * q)} – {inrT(b * HI * q)}</span>
            </button>); })}
        </div>
        <div className="callout">{die
          ? <><b>One-time cutting die:</b> <span className="mono">{inrT(die * 0.7)} – {inrT(die * 1.4)}</span>{r.route === "offset" && P.print !== "none" ? " plus printing plates" : ""}, usually charged on the first order and not again on repeats.</>
          : <><b>No cutting die:</b> a plain shipping carton is slotted, not die-cut.</>} Print route: {r.method}.</div>
      </section>

      <section>
        <div className="sec-h"><span className="kicker">What moves the price</span><span className="note" style={{ color: "var(--accent)", fontWeight: 500 }}>Toggle to add or remove</span></div>
        <div className="mods">{mods.map(m => (
          <label key={m.id} className={`mod${m.on ? " on" : ""}`}>
            <span className="l"><input type="checkbox" checked={m.on} onChange={() => patch(m.toggle)} /><span><span className="n">{m.name}</span><br /><span className="d">{m.detail}</span></span></span>
            <span className="v">+{inr(delta(m))}/box</span>
          </label>
        ))}</div>
        <p className="bench-note">Ordering <span className="mono">{fmt(qty * 2)}</span> would bring it to about <span className="mono">{inr(mid({}, qty * 2))}</span> per box; <span className="mono">{fmt(half)}</span> would be about <span className="mono">{inr(mid({}, half))}</span>.</p>
        {shop && <p className="bench-note">Online box shops sell stock sizes like this at roughly <span className="mono">{inr(shop.lo)} – {inr(shop.hi)}</span> per box delivered, but only in fixed sizes.</p>}
      </section>

      <section className="bench-foot">
        <div>
          <div className="kicker">Real prices for similar boxes</div>
          {real.length ? <div style={{ marginTop: 6 }}>{real.map((x, i) => (
            <div key={i} className="comp"><span>{x.size}{x.spec ? ` · ${x.spec}` : ""}{x.qty ? ` · ${fmt(x.qty)} pcs` : ""}<span className="s">{sellerLabel(x)}{x.date ? ` · ${monthYear(x.date)}` : ""}</span></span><b>{inr(x.price)}</b></div>
          ))}</div> : <p className="note" style={{ marginTop: 4 }}>No real prices for this box type yet.</p>}
        </div>
        <div className="rule"><b>Buyer rule of thumb:</b> a quote inside this range is fair. Well above it, ask what's included (die, lamination, freight). Well below it, check the board, ply and print before you pay an advance.</div>
        <p className="note">Based on {r.basis}, input costs and the way box makers build a price: board, converting, printing and finishes, plus a 15% margin. {KRAFT_NOTE} Tested on {FIT.heldOut.n} factory prices left out of the fit: {FIT.heldOut.inside} fell inside the range, median error {Math.round(FIT.heldOut.medianError * 100)}%.</p>
      </section>
    </div>
  );
});
