import { useState, type ReactNode } from "react";
import type { Figure, Lead, Maker, Photo } from "./makers";

export const fmt = (n: number) => Number(n).toLocaleString("en-IN");
export const inr = (n: number) => "₹" + (n >= 100 ? Math.round(n).toLocaleString("en-IN") : n.toFixed(1));
export const inrT = (n: number) => "₹" + Math.round(n).toLocaleString("en-IN");

/** Our estimate: dotted underline, "est.", and the basis on hover, focus or tap. Never used for stated figures. */
export function Est({ children, tip }: { children: ReactNode; tip: string }) {
  return <button type="button" className="est">{children} <i>est.</i><span className="tip" role="tooltip">{tip}</span></button>;
}
const NotStated = () => <span className="unit">Not stated</span>;
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

export type FactValue = { v: ReactNode; s: string };
export function moqFact(mo: Figure | null, pre = ""): FactValue {
  if (!mo) return { v: <NotStated />, s: "Ask them" };
  if (mo.stated) return { v: <><b className="num">{pre}{fmt(mo.v)}</b> <span className="unit">pcs</span></>, s: mo.src ?? "Stated" };
  const range = mo.lo !== mo.hi ? `Likely ${fmt(mo.lo)} to ${fmt(mo.hi)} pieces. ` : "";
  return { v: <Est tip={`${range}Based on ${mo.basis ?? "what is typical for a plant like theirs"}.`}><span className="num">{pre}~{fmt(mo.v)}</span> <span className="unit">pcs</span></Est>, s: "Our estimate" };
}
const days = (l: Lead) => (l.lo != null && l.hi != null && l.lo !== l.hi ? `${l.lo}–${l.hi}` : String(l.lo ?? l.hi));
export function leadFact(l: Lead | null): FactValue {
  if (!l) return { v: <NotStated />, s: "Ask them" };
  if (l.stated) {
    if (l.lo == null && l.hi == null) return { v: <span className="unit">{l.text}</span>, s: l.src ?? "Stated" };
    return { v: <><b className="num">{days(l)}</b> <span className="unit">days</span></>, s: l.src ?? "Stated" };
  }
  return { v: <Est tip={`Likely ${days(l)} working days. ${cap(l.basis ?? "typical for their box types")}.`}><span className="num">~{days(l)}</span> <span className="unit">days</span></Est>, s: "Our estimate" };
}
export const ratingFact = (m: Maker): FactValue => ({ v: <><b className="num">{m.rating.toFixed(1)}</b> <span className="unit">★ ({m.reviews})</span></>, s: "Google Maps" });
export function Fact({ k, f }: { k: string; f: FactValue }) {
  return <div className="fact"><div className="k">{k}</div><div className="v">{f.v}</div><div className="s">{f.s}</div></div>;
}

const PALETTES = [["#C9A26B", "#A98250", "#DDBB88"], ["#EDEBE6", "#CFCCC4", "#FAF9F6"], ["#232838", "#161A26", "#34405A"], ["#D9506F", "#B53C58", "#EE7B93"], ["#2F6FBD", "#21548F", "#4C8AD6"], ["#3F926C", "#2E7152", "#5AAD87"]];
/** Drawn box shown when a photo is missing or fails to load. */
export function BoxArt({ seed }: { seed: number }) {
  const P = PALETTES[seed % 6]!;
  const w = 26 + ((seed * 5) % 11), d = 20 + ((seed * 3) % 11), h = 16 + ((seed * 7) % 15), cy = 16 + h;
  const iso = (x: number, y: number, z: number) => (60 + (x - y) * 0.866 - ((w - d) * 0.866) / 2).toFixed(1) + "," + (cy + (x + y) * 0.5 - z).toFixed(1);
  return (
    <svg viewBox="0 0 120 90" preserveAspectRatio="xMidYMid meet" aria-hidden="true">
      <polygon points={[iso(0, d, 0), iso(w, d, 0), iso(w, d, h), iso(0, d, h)].join(" ")} fill={P[0]} />
      <polygon points={[iso(w, 0, 0), iso(w, d, 0), iso(w, d, h), iso(w, 0, h)].join(" ")} fill={P[1]} />
      <polygon points={[iso(0, 0, h), iso(w, 0, h), iso(w, d, h), iso(0, d, h)].join(" ")} fill={P[2]} />
      <polyline points={[iso(w / 2, 0, h), iso(w / 2, d, h)].join(" ")} fill="none" stroke={P[1]} strokeWidth=".8" strokeDasharray="2 2" />
    </svg>
  );
}
/** A maker's photo, hot-loaded from their website or Google Maps, credited on the image. */
export function Ph({ p, seed, credit }: { p: Photo; seed: number; credit?: boolean }) {
  const [failed, setFailed] = useState(false);
  return (
    <div className="ph">
      {failed ? <BoxArt seed={seed} /> : <img src={p.url} alt={p.shows} loading="lazy" decoding="async" referrerPolicy="no-referrer" onError={() => setFailed(true)} />}
      {credit !== false && p.by === "maps" && <span className="cr">Google Maps{p.author ? ` · ${p.author}` : ""}</span>}
    </div>
  );
}
export function Photos({ m }: { m: Maker }) {
  if (!m.photos.length) return <div className="photos"><div className="ph empty">No photos of their work yet</div></div>;
  return <div className="photos">{m.photos.slice(0, 3).map((p, i) => <Ph key={p.url} p={p} seed={m.id * 3 + i} />)}</div>;
}

export function StartupTag({ m }: { m: Maker }) {
  if (m.startup === "dark") return <span className="tag startup-dark" title="A startup said so in a review">Startup friendly</span>;
  if (m.startup === "outline") return <span className="tag startup-outline" title="Their stated terms suit startups">Startup friendly</span>;
  return null;
}
/** Short capability tags from the maker's own profile (claims are marked "(claimed)" at source). */
export const profileChips = (m: Maker) => m.trust.slice(0, 4);

export function Get3({ href }: { href: string }) {
  return (
    <div className="get3">
      <div><h3>Not sure who to pick? Get 3 comparable quotes.</h3><p>Send one brief to Snaplogo. You get 3 quotes you can compare side by side, usually within 6 hours. Free for brands.</p></div>
      <a className="btn btn-accent" href={href}>Get 3 quotes</a>
    </div>
  );
}
