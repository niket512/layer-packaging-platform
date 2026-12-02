import { useState, type ReactNode } from "react";
import { type Figure, type Lead, type Maker, type Photo, type ReviewLabel } from "./makers";

export const fmt = (n: number) => Number(n).toLocaleString("en-IN");
export const inr = (n: number) => "₹" + (n >= 100 ? Math.round(n).toLocaleString("en-IN") : n.toFixed(n >= 10 ? 1 : 2));
export const inrT = (n: number) => "₹" + Math.round(n).toLocaleString("en-IN");
export const monthYear = (d: string) => { const t = new Date(d); return Number.isNaN(t.getTime()) ? d : t.toLocaleDateString("en-IN", { month: "short", year: "numeric" }); };
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** Our estimate: dotted underline and "est.", with the basis on hover, focus or tap. Never used for stated figures. */
export function Est({ children, tip }: { children: ReactNode; tip: string }) {
  return <button type="button" className="est">{children}<sup>est.</sup><span className="tip" role="tooltip">{tip} Confirm with them.</span></button>;
}
export const NotStated = ({ title = "Not published. Ask when you call." }: { title?: string }) => <span className="na" title={title}>Not stated</span>;

export function moqValue(mo: Figure | null, pre = ""): ReactNode {
  if (!mo) return <NotStated />;
  if (mo.stated) return <span className="num">{pre}{fmt(mo.v)} pcs</span>;
  const range = mo.lo !== mo.hi ? `Likely ${fmt(mo.lo)} to ${fmt(mo.hi)} pieces. ` : "";
  return <Est tip={`Snaplogo estimate. ${range}Based on ${mo.basis ?? "what is typical for a plant like theirs"}.`}><span className="num">{pre}~{fmt(mo.v)}</span></Est>;
}
const days = (l: Lead) => (l.lo != null && l.hi != null && l.lo !== l.hi ? `${l.lo}–${l.hi}` : String(l.lo ?? l.hi));
export function leadValue(l: Lead | null, full = false): ReactNode {
  if (!l) return <NotStated />;
  if (l.stated) {
    if (l.lo == null && l.hi == null) return full && l.text ? l.text : <NotStated title={l.text ?? "Not published"} />;
    return <span className="num">{days(l)} days</span>;
  }
  return <Est tip={`Snaplogo estimate: likely ${days(l)} working days. ${cap(l.basis ?? "typical for their box types")}.`}><span className="num">~{days(l)} days</span></Est>;
}
export function ratingValue(m: Maker): ReactNode {
  if (!m.rating) return <NotStated title="No Google reviews yet" />;
  return <span title={`${fmt(m.reviews)} Google reviews${m.reviews < 10 ? " (few)" : ""}`}><span className="star">★</span> {m.rating.toFixed(1)} <span className="na">({fmt(m.reviews)})</span></span>;
}
export function Fact({ k, children, s }: { k: string; children: ReactNode; s?: string | undefined }) {
  return <div className="fact"><span className="k">{k}</span><span className="v">{children}</span>{s && <span className="s">{s}</span>}</div>;
}

const PALETTES = [["#C9A26B", "#A98250", "#DDBB88"], ["#EDEBE6", "#CFCCC4", "#FAF9F6"], ["#5B4636", "#3F3026", "#77604D"], ["#C98B4F", "#9A5B2A", "#DDA874"]];
/** Drawn box shown when a photo fails to load. */
export function BoxArt({ seed }: { seed: number }) {
  const P = PALETTES[seed % PALETTES.length]!;
  const w = 26 + ((seed * 5) % 11), d = 20 + ((seed * 3) % 11), h = 16 + ((seed * 7) % 15), cy = 16 + h;
  const iso = (x: number, y: number, z: number) => (60 + (x - y) * 0.866 - ((w - d) * 0.866) / 2).toFixed(1) + "," + (cy + (x + y) * 0.5 - z).toFixed(1);
  return (
    <svg viewBox="0 0 120 90" preserveAspectRatio="xMidYMid meet" aria-hidden="true">
      <polygon points={[iso(0, d, 0), iso(w, d, 0), iso(w, d, h), iso(0, d, h)].join(" ")} fill={P[0]} />
      <polygon points={[iso(w, 0, 0), iso(w, d, 0), iso(w, d, h), iso(w, 0, h)].join(" ")} fill={P[1]} />
      <polygon points={[iso(0, 0, h), iso(w, 0, h), iso(w, d, h), iso(0, d, h)].join(" ")} fill={P[2]} />
    </svg>
  );
}
export const BoxIcon = () => <svg viewBox="0 0 64 64" fill="none" stroke="currentColor" strokeWidth="3" aria-hidden="true"><path d="M10 22h44v32H10z" /><path d="M10 22l8-10h28l8 10" /><path d="M26 22v10h12V22" /></svg>;
export const WaIcon = () => <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2zm0 18.2c-1.5 0-3-.4-4.2-1.2l-.3-.2-3 .8.8-2.9-.2-.3A8.2 8.2 0 1 1 12 20.2zm4.5-6.1c-.2-.1-1.5-.7-1.7-.8-.2-.1-.4-.1-.6.1l-.8 1c-.1.2-.3.2-.5.1a6.7 6.7 0 0 1-3.3-2.9c-.2-.4.3-.4.8-1.3.1-.2 0-.3 0-.5l-.8-1.8c-.2-.5-.4-.4-.6-.4h-.5a1 1 0 0 0-.7.3 2.9 2.9 0 0 0-.9 2.2 5 5 0 0 0 1.1 2.7 11.5 11.5 0 0 0 4.4 3.9c1.6.7 2.3.8 3.1.6.5-.1 1.5-.6 1.7-1.2.2-.6.2-1.1.2-1.2-.1-.1-.3-.2-.5-.3z" /></svg>;
export const PhoneIcon = () => <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.5.6 3.6.1.3 0 .7-.2 1z" /></svg>;
const Bubble = () => <svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M2 2h12a1 1 0 0 1 1 1v8a1 1 0 0 1-1 1H6l-3.5 3V12H2a1 1 0 0 1-1-1V3a1 1 0 0 1 1-1z" /></svg>;
const Warn = () => <svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M8 1l7.5 13h-15L8 1zm-.8 5v4h1.6V6H7.2zm0 5.2v1.6h1.6v-1.6H7.2z" /></svg>;

/** A photo hot-loaded from the maker's site or Google Maps; a drawn box if it fails. */
export function Ph({ p, seed }: { p: Photo; seed: number }) {
  const [failed, setFailed] = useState(false);
  return <div className="ph">{failed ? <BoxArt seed={seed} /> : <img src={p.url} alt={p.shows} loading="lazy" decoding="async" referrerPolicy="no-referrer" onError={() => setFailed(true)} />}</div>;
}
export function Photos({ m }: { m: Maker }) {
  if (!m.photos.length) return <div className="nophoto"><BoxIcon /><span>No photos published yet</span></div>;
  const ps = m.photos.slice(0, 3);
  const authors = [...new Set(ps.filter(p => p.by === "maps").map(p => p.author).filter(Boolean))].slice(0, 2);
  return (
    <div className="photowrap">
      <div className={`photos n${ps.length}`}>{ps.map((p, i) => <Ph key={p.url} p={p} seed={m.id * 3 + i} />)}</div>
      {ps.some(p => p.by === "maps") && <div className="credit">Photos: {authors.join(", ") || "contributors"} on Google Maps</div>}
    </div>
  );
}

const quoteTip = (l: ReviewLabel, verb: string) => `${verb} ${l.quotes.length} Google review${l.quotes.length === 1 ? "" : "s"}: ` + l.quotes.map(q => `“${q.t}” (${q.d.slice(0, 7)})`).join("  ");
export function ReviewChip({ l }: { l: ReviewLabel }) {
  return <button type="button" className={`rmarker${l.name === "Startup friendly" ? " star" : ""}`}><Bubble />{l.name}<span className="tip" role="tooltip">{quoteTip(l, "Said in")}</span></button>;
}
export function WarnChip({ l }: { l: ReviewLabel }) {
  return <button type="button" className="rmarker warn"><Warn />{l.name}<span className="tip" role="tooltip">{quoteTip(l, "Reported in")}</span></button>;
}
/** Outlined chip when only their stated terms (not reviews) suit startups. */
export function TermsChip({ m }: { m: Maker }) {
  if (m.startup !== "outline") return null;
  return <button type="button" className="rmarker terms">Startup friendly<span className="tip" role="tooltip">Based on their terms, not reviews: {m.startupTerms ?? "a published minimum of 500 or less, plus help with box design"}.</span></button>;
}

export function Cta({ href }: { href: string }) {
  return (
    <div className="cta">
      <div><h3>Want quotes without the calls?</h3><p>Send us your box spec and we'll get comparable quotes from 3 of these manufacturers, usually within 6 hours. Free for brands.</p></div>
      <a href={href}>Get 3 quotes</a>
    </div>
  );
}
