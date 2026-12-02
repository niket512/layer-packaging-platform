import { useState, type ReactNode } from "react";
import { type Figure, type Lead, type Maker, type Photo, type ReviewLabel } from "./makers";

export const fmt = (n: number) => Number(n).toLocaleString("en-IN");
export const inr = (n: number) => "₹" + (n >= 100 ? Math.round(n).toLocaleString("en-IN") : n.toFixed(n >= 10 ? 1 : 2));
export const inrT = (n: number) => "₹" + Math.round(n).toLocaleString("en-IN");
export const monthYear = (d: string) => { const t = new Date(d); return Number.isNaN(t.getTime()) ? d : t.toLocaleDateString("en-IN", { month: "short", year: "numeric" }); };
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/* ---------- icons (stroke, 24px grid) ---------- */
const I = ({ children, className = "ic" }: { children: ReactNode; className?: string }) => (
  <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{children}</svg>
);
export const BoxIcon = ({ dashed }: { dashed?: boolean }) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={dashed ? 1.6 : 2} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z" />
    <path d="m3.3 7 8.7 5 8.7-5" strokeDasharray={dashed ? "2 1" : undefined} /><path d="M12 22V12" strokeDasharray={dashed ? "2 1" : undefined} />
  </svg>
);
export const PinIcon = () => <I><path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z" /><circle cx="12" cy="10" r="3" /></I>;
export const ShareIcon = () => <I><path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8" /><polyline points="16 6 12 2 8 6" /><line x1="12" x2="12" y1="2" y2="15" /></I>;
export const MoonIcon = () => <I><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z" /></I>;
export const SunIcon = () => <I><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" /></I>;
export const CloseIcon = () => <I><path d="M18 6 6 18M6 6l12 12" /></I>;
export const InfoIcon = () => <I><circle cx="12" cy="12" r="10" /><path d="M12 16v-4M12 8h.01" /></I>;
export const CheckIcon = () => <I><polyline points="20 6 9 17 4 12" /></I>;
export const ChevronIcon = () => <I><path d="m9 18 6-6-6-6" /></I>;
export const SlidersIcon = () => <I><line x1="4" x2="20" y1="21" y2="21" /><line x1="4" x2="20" y1="14" y2="14" /><line x1="4" x2="20" y1="7" y2="7" /><circle cx="9" cy="7" r="2" /><circle cx="15" cy="14" r="2" /><circle cx="11" cy="21" r="2" /></I>;
export const RupeeIcon = () => <I><path d="M6 3h12M6 8h12M6 13l8.5 8M6 13h3a5 5 0 0 0 0-10" /></I>;
export const SearchIcon = () => <I><circle cx="11" cy="11" r="8" /><path d="m21 21-4.3-4.3" /></I>;
export const CopyIcon = () => <I><rect width="14" height="14" x="8" y="8" rx="2" /><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2" /></I>;
export const ArrowIcon = () => <I><path d="M7 17 17 7M7 7h10v10" /></I>;
export const PhoneIcon = () => <I><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z" /></I>;
export const WaIcon = () => <I><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" /></I>;
const Bubble = () => <svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M2 2h12a1 1 0 0 1 1 1v8a1 1 0 0 1-1 1H6l-3.5 3V12H2a1 1 0 0 1-1-1V3a1 1 0 0 1 1-1z" /></svg>;
const Warn = () => <svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M8 1l7.5 13h-15L8 1zm-.8 5v4h1.6V6H7.2zm0 5.2v1.6h1.6v-1.6H7.2z" /></svg>;

/** Our estimate: dotted underline and "est.", with the basis on hover, focus or tap. Never used for stated figures. */
export function Est({ children, tip }: { children: ReactNode; tip: string }) {
  return <button type="button" className="est">{children}<span className="e">est.</span><span className="tip" role="tooltip">{tip} Confirm with them.</span></button>;
}
export const NotStated = ({ title = "Not published. Ask when you call." }: { title?: string }) => <span className="na" title={title}>Not stated</span>;

export function moqValue(mo: Figure | null, pre = ""): ReactNode {
  if (!mo) return <NotStated />;
  if (mo.stated) return <>{pre}{fmt(mo.v)} <small>pcs</small></>;
  const range = mo.lo !== mo.hi ? `Likely ${fmt(mo.lo)} to ${fmt(mo.hi)} pieces. ` : "";
  return <Est tip={`Snaplogo estimate. ${range}Based on ${mo.basis ?? "what is typical for a plant like theirs"}.`}>{pre}~{fmt(mo.v)}</Est>;
}
const days = (l: Lead) => (l.lo != null && l.hi != null && l.lo !== l.hi ? `${l.lo}–${l.hi}` : String(l.lo ?? l.hi));
export function leadValue(l: Lead | null, full = false): ReactNode {
  if (!l) return <NotStated />;
  if (l.stated) {
    if (l.lo == null && l.hi == null) return full && l.text ? l.text : <NotStated title={l.text ?? "Not published"} />;
    return <>{days(l)}{full ? " days" : "d"}</>;
  }
  return <Est tip={`Snaplogo estimate: likely ${days(l)} working days. ${cap(l.basis ?? "typical for their box types")}.`}>~{days(l)}{full ? " days" : "d"}</Est>;
}
export function ratingValue(m: Maker): ReactNode {
  if (!m.rating) return <NotStated title="No Google reviews yet" />;
  return <span title={`${fmt(m.reviews)} Google reviews${m.reviews < 10 ? " (few)" : ""}`}><span className="star">★</span> {m.rating.toFixed(1)} <span className="rc">({fmt(m.reviews)})</span></span>;
}
export function Metric({ k, children, plain }: { k: string; children: ReactNode; plain?: boolean }) {
  return <div className="metric"><div className="k">{k}</div><div className={`v${plain ? " plain" : ""}`}>{children}</div></div>;
}

const PALETTES = [["#C9A26B", "#A98250", "#DDBB88"], ["#EDEBE6", "#CFCCC4", "#FAF9F6"], ["#5B4636", "#3F3026", "#77604D"], ["#D97706", "#B45309", "#F59E0B"]];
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
/** A photo hot-loaded from the maker's site or Google Maps; a drawn box if it fails. */
export function Ph({ p, seed }: { p: Photo; seed: number }) {
  const [failed, setFailed] = useState(false);
  return <div className="ph">{failed ? <BoxArt seed={seed} /> : <img src={p.url} alt={p.shows} loading="lazy" decoding="async" referrerPolicy="no-referrer" onError={() => setFailed(true)} />}</div>;
}
export function Blueprint({ area }: { area: string }) {
  return <div className="blueprint"><div className="bx"><BoxIcon dashed /></div><b>No photos of their work published yet</b><span>Packaging unit · {area}</span></div>;
}
/** Card header: up to three photos with a credit and count, or a blueprint placeholder. */
export function Media({ m }: { m: Maker }) {
  if (!m.photos.length) return <Blueprint area={m.area} />;
  const ps = m.photos.slice(0, 3);
  const authors = [...new Set(m.photos.filter(p => p.by === "maps").map(p => p.author).filter(Boolean))].slice(0, 2);
  const credit = authors.length ? `Photos: ${authors.join(", ")} on Google Maps` : m.photos.some(p => p.by === "maps") ? "Photos: contributors on Google Maps" : "Photos from their website";
  return (
    <div className="media">
      <div className={`shots n${ps.length}`}>{ps.map((p, i) => <Ph key={p.url} p={p} seed={m.id * 3 + i} />)}</div>
      <div className="shade" />
      <div className="cap"><span>{credit}</span><span className="n">{m.photos.length} photo{m.photos.length === 1 ? "" : "s"}</span></div>
    </div>
  );
}

const quoteTip = (l: ReviewLabel, verb: string) => `${verb} ${l.quotes.length} Google review${l.quotes.length === 1 ? "" : "s"}: ` + l.quotes.map(q => `“${q.t}” (${q.d.slice(0, 7)})`).join("  ");
export function ReviewChip({ l }: { l: ReviewLabel }) {
  return <button type="button" className={`rchip${l.name === "Startup friendly" ? " star" : ""}`}><Bubble />{l.name}<span className="tip" role="tooltip">{quoteTip(l, "Said in")}</span></button>;
}
export function WarnChip({ l }: { l: ReviewLabel }) {
  return <button type="button" className="rchip warn"><Warn />{l.name}<span className="tip" role="tooltip">{quoteTip(l, "Reported in")}</span></button>;
}
/** Outlined chip when their published terms (not reviews) suit startups. */
export function TermsChip({ m }: { m: Maker }) {
  if (m.startup !== "outline") return null;
  return <button type="button" className="rchip terms">Startup friendly<span className="tip" role="tooltip">Based on their terms, not reviews: {m.startupTerms ?? "a published minimum of 500 or less, plus help with box design"}.</span></button>;
}
/** Capability tags; claims the maker makes about itself are dashed and say so. */
export function Tags({ items }: { items: string[] }) {
  return <>{items.map(t => /\(claimed\)/i.test(t)
    ? <span key={t} className="tag claimed" title="Stated by the manufacturer; ask for proof before you order">{t}</span>
    : <span key={t} className="tag">{t}</span>)}</>;
}

export function Cta({ href }: { href: string }) {
  return (
    <div className="cta">
      <div><h3>Want quotes without the calls?</h3><p>Send us your box spec and we'll get comparable quotes from 3 of these manufacturers, usually within 6 hours. Free for brands.</p></div>
      <a href={href}>Get 3 quotes</a>
    </div>
  );
}
