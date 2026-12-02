import { FIN, type Filters } from "./makers";
import { PRICE_TYPES, dieEstimate, familyOf, priceRange, type PriceInput } from "./price-model";
import { fmt, inr, inrT } from "./bits";

const PRINT_WORDS = { none: "plain", logo: "with a 1–2 colour logo", full: "printed in full colour" } as const;

/**
 * One short statement above the list once a priced box type is chosen: what Bengaluru factories usually charge
 * for that box at the searched quantity, print and finishes. Read-only, so nobody mistakes it for an order form.
 */
export function PriceSummary({ F, P }: { F: Filters; P: PriceInput }) {
  if (!F.box || !PRICE_TYPES.some(t => t.id === F.box)) return null;
  const qty = Math.max(50, P.qty), r = priceRange(P, qty), die = dieEstimate(P);
  const plural = PRICE_TYPES.find(t => t.id === P.box)?.plural ?? "boxes";
  const fam = familyOf(P.box);
  const spec = [
    `typical size ${P.L} × ${P.W} × ${P.H} in`,
    F.ply && (fam === "corr" || fam === "corr_diecut") ? `${P.ply} ply` : "",
    PRINT_WORDS[P.print],
    ...F.fin.map(f => FIN[f].toLowerCase()),
  ].filter(Boolean).join(", ");
  return (
    <div className="psum" key={JSON.stringify([F.box, F.qty, F.print, F.fin, F.ply])} aria-live="polite">
      <div className="psum-h"><Spark /><span>Price guide</span><em>our estimate, not a quote</em></div>
      <p>
        For <b>{fmt(qty)} {plural}</b>{+F.qty ? "" : " (a typical order)"}, {spec}, Bengaluru factories usually charge{" "}
        <b className="hl">{inr(r.lo)} – {inr(r.hi)} per box</b>, about {inrT(r.lo * qty)} – {inrT(r.hi * qty)} for the order before GST.
        {die > 0 && <> Expect a one-time cutting die of {inrT(die * 0.7)} – {inrT(die * 1.4)} on the first order.</>}
      </p>
      <p className="psum-tip">Got a quote well above {inr(r.hi)}? Ask what's included. Well below {inr(r.lo)}? Check the board and print before paying an advance.</p>
    </div>
  );
}

const Spark = () => (
  <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2l1.8 5.6L19.5 9.5l-5.7 1.9L12 17l-1.8-5.6L4.5 9.5l5.7-1.9L12 2zM19 14l.9 2.6 2.6.9-2.6.9L19 21l-.9-2.6-2.6-.9 2.6-.9L19 14z" /></svg>
);
