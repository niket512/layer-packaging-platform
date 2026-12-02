import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { lpQuery } from "@/lib/lp-tracking";
import {
  CORR, DELIVERY, FIN, MAKERS, PRINT, PRINT_SUB, TNAME, TOGGLE_LABELS, TYPECOUNT, TYPES, areaName, compute, emptyFilters, filtersFromSearch,
  filtersToSearch, gapList, hasFit, sortList, telHref, waLink, waText, type AreaId, type BoxTypeId, type FinishId, type Filters, type HideReason, type Maker,
  type PrintId, type Result, type SortKey, type Toggles,
} from "./makers";
import { Fact, Get3, Photos, StartupTag, fmt, leadFact, moqFact, profileChips, ratingFact } from "./bits";
import { MakerProfile } from "./MakerProfile";
import { PriceCheck, priceInputFrom, type PriceState } from "./PriceCheck";
import { defaultsFor, dirTypeFor, priceTypeFor } from "./price-model";
import { HowWeRank } from "./HowWeRank";

type View = { name: "find" | "price" | "rank" } | { name: "profile"; id: number };
type Modal = { kind: "wa" | "call"; m: Maker } | { kind: "share"; link: string } | null;

function viewFromHash(hash: string): View {
  const h = hash.replace(/^#/, "") || "find";
  if (h === "price" || h === "rank") return { name: h };
  const m = /^maker-(\d+)$/.exec(h);
  if (m) { const id = +m[1]!; if (MAKERS.some(x => x.id === id)) return { name: "profile", id }; }
  return { name: "find" };
}

const EXAMPLES: Record<string, Partial<Filters>> = {
  "Mailers, 1,000 pcs, Koramangala": { box: "mailer", qty: "1000", area: "koramangala" },
  "Mono cartons, 5,000 pcs, offset print": { box: "mono", qty: "5000", area: "indiranagar", print: "offset" },
  "Rigid gift boxes, 500 pcs, foil": { box: "rigid", qty: "500", area: "hsr", fin: ["foil"] },
};

export function BoxMakersPage() {
  const [view, setView] = useState<View>({ name: "find" });
  const [F, setF] = useState<Filters>(emptyFilters);
  const [sort, setSort] = useState<SortKey>("best");
  const [fopen, setFopen] = useState(false);
  const [price, setPrice] = useState<PriceState>(() => ({ P: priceInputFrom("mailer", 1000), key: "" }));
  const [modal, setModal] = useState<Modal>(null);
  const [toast, setToast] = useState("");
  const [quoteHref, setQuoteHref] = useState("/lp/a");
  const findScroll = useRef<number | null>(null);
  const viewRef = useRef(view);
  const resultsRef = useRef<HTMLElement>(null);

  /* Browser-only state (shared search, hash view, ad params) is read after hydration so server and client render the same page. */
  useEffect(() => {
    setF(filtersFromSearch(location.search));
    setQuoteHref(`/lp/a${lpQuery()}`);
    const first = viewFromHash(location.hash);
    viewRef.current = first;
    setView(first);
    const open = Math.floor(+(new URLSearchParams(location.search).get("open") ?? ""));
    if (!location.hash && MAKERS.some(m => m.id === open)) location.hash = `maker-${open}`;
    const onHash = () => {
      const prev = viewRef.current, next = viewFromHash(location.hash);
      if (prev.name === "find" && next.name === "profile") findScroll.current = window.scrollY;
      viewRef.current = next;
      setView(next);
      requestAnimationFrame(() => {
        if (next.name === "find" && prev.name === "profile" && findScroll.current != null) window.scrollTo(0, findScroll.current);
        else window.scrollTo(0, 0);
        document.getElementById("bm-h1")?.focus({ preventScroll: true });
      });
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const showToast = useCallback((t: string) => { setToast(t); window.setTimeout(() => setToast(""), 2200); }, []);
  const set = (patch: Partial<Filters>) => setF(prev => ({ ...prev, ...patch }));
  const setBox = (box: BoxTypeId | "") => setF(prev => ({ ...prev, box, ply: box && !CORR.has(box) ? "" : prev.ply }));
  const setArea = (area: AreaId | "") => { set({ area }); if (!area && sort === "near") setSort("best"); };

  /* Carry the search into the price check whenever it changes, without overwriting edits made there. */
  useEffect(() => {
    if (view.name !== "price") return;
    setPrice(prev => {
      const key = JSON.stringify([F.box, F.qty, F.print, F.fin, F.ply]);
      if (key === prev.key) return prev;
      let P = prev.P;
      const pbox = priceTypeFor(F.box);
      if (pbox && pbox !== P.box) P = { ...P, ...defaultsFor(pbox) };
      if (+F.qty) P = { ...P, qty: +F.qty };
      if (F.print) P = { ...P, print: ({ flexo: "1", offset: "full", digital: "full", screen: "2", uv: "full" } as const)[F.print] };
      if (F.fin.length) P = { ...P, fin: F.fin.slice() };
      if (F.ply) P = { ...P, ply: +F.ply };
      return { P, key, rev: (prev.rev ?? 0) + 1 };
    });
  }, [view.name, F]);

  const step = modal && modal.kind !== "share" ? 4 : view.name === "price" ? 3 : view.name === "profile" ? 2 : view.name === "find" ? (hasFit(F) ? 2 : 1) : 0;

  let body: ReactNode;
  if (view.name === "profile") {
    const m = MAKERS.find(x => x.id === view.id) ?? MAKERS[0]!;
    body = <MakerProfile m={m} F={F} quoteHref={quoteHref} onContact={kind => setModal({ kind, m })} onPriceFor={() => { if (!F.box) setBox(m.types[0]!); }} />;
  } else if (view.name === "price") {
    body = <PriceCheck state={price} setState={setPrice} quoteHref={quoteHref} onMatch={P => {
      const print: PrintId | "" = P.print === "none" ? "" : P.print === "full" ? "offset" : "flexo";
      const box = dirTypeFor(P.box);
      const next: Filters = { ...F, box, qty: String(P.qty), print, fin: P.fin.slice(), ply: box && !CORR.has(box) ? "" : F.ply };
      setF(next);
      setPrice(prev => ({ ...prev, key: JSON.stringify([next.box, next.qty, next.print, next.fin, next.ply]) }));
    }} />;
  } else if (view.name === "rank") body = <HowWeRank quoteHref={quoteHref} />;
  else body = (
    <>
      <section className="hero">
        <h1 tabIndex={-1} id="bm-h1">Find a Bengaluru box maker that can make your box</h1>
        <p className="lead">{MAKERS.length} manufacturers we have checked. Pick what you need and see who fits, with every estimate labelled. Then call or message them directly.</p>
        <div className="try"><span>Try an example:</span>
          {Object.entries(EXAMPLES).map(([label, e]) => (
            <button key={label} className="chip" type="button" onClick={() => { setF({ ...emptyFilters(), ...e, fin: e.fin?.slice() ?? [] }); resultsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }); }}>{label}</button>
          ))}
        </div>
        <div className="legend"><span><i />Solid: stated by the manufacturer</span><span><i className="dot" />Dotted: our estimate, hover or tap for the basis</span><span><i className="dash" />Dashed: likely fit, not yet confirmed</span></div>
      </section>
      <div className="layout">
        <aside className={`filters ${fopen ? "open" : ""}`} id="bm-filters" aria-label="Filters">
          <FilterPanel F={F} set={set} setBox={setBox} setArea={setArea} onDone={() => setFopen(false)} />
        </aside>
        <section ref={resultsRef} aria-label="Results">
          <ResultsList F={F} sort={sort} setSort={setSort} set={set} quoteHref={quoteHref}
            onToggleFilters={() => setFopen(o => !o)}
            onShare={() => setModal({ kind: "share", link: location.origin + location.pathname + filtersToSearch(F) })}
            onContact={(kind, m) => setModal({ kind, m })} />
        </section>
      </div>
    </>
  );

  return (
    <div className="bm-page">
      <header className="top">
        <div className="wrap topin">
          <a className="brand" href="#find" aria-label="Snaplogo box makers, home"><span className="mark" aria-hidden="true" />snaplogo<span className="brand-sub">Box makers · Bengaluru</span></a>
          <nav className="nav" aria-label="Main">
            <a href="#find" aria-current={view.name === "find" || view.name === "profile" ? "page" : undefined}>Find makers</a>
            <a href="#price" aria-current={view.name === "price" ? "page" : undefined}>Fair price check</a>
            <a href="#rank" aria-current={view.name === "rank" ? "page" : undefined}>How we rank</a>
          </nav>
        </div>
      </header>
      <div className="snapshot">Profiles come from each maker's website, Google listing, buyer reviews and our calls, checked December 2026. Confirm details with the maker before you order.</div>
      <div className="trust"><div className="wrap"><span><b>Free for brands</b>, no commission</span><span><b>No paid placements</b></span><span>Every estimate is labelled</span><span>You contact makers directly</span></div></div>
      <div className="wrap"><Steps now={step} /></div>
      <main className="wrap" aria-live="polite">{body}</main>
      <footer className="bm-footer"><div className="wrap">Snaplogo box makers, Bengaluru. Estimates are ours and always marked. Google ratings, reviews and photos are a December 2026 snapshot. Photos belong to the makers or the Google Maps contributors credited on them.</div></footer>
      <ContactDialog modal={modal} F={F} onClose={() => setModal(null)} toast={showToast} />
      <div className="toast" role="status" style={{ display: toast ? "block" : "none" }}>{toast}</div>
    </div>
  );
}

function Steps({ now }: { now: number }) {
  const st: [string, string, string | null][] = [["Describe your box", "Box type, quantity, area", "#find"], ["Compare makers", "Confirmed and likely fits", "#find"], ["Check the price", "A fair factory range", "#price"], ["Contact directly", "WhatsApp or call, no commission", null]];
  return (
    <ol className="steps" aria-label="Your journey">
      {st.map(([title, d, href], i) => {
        const cls = `step ${i + 1 === now ? "now" : i + 1 < now ? "done" : ""}`;
        const inner = <><span className="n">{i + 1}</span><span><b>{title}</b><span className="d">{d}</span></span></>;
        const current = i + 1 === now ? "step" : undefined;
        return <li key={title} style={{ display: "contents" }}>{href ? <a className={cls} href={href} aria-current={current}>{inner}</a> : <div className={cls} aria-current={current}>{inner}</div>}</li>;
      })}
    </ol>
  );
}

function Chip({ on, onClick, children, disabled }: { on: boolean; onClick: () => void; children: ReactNode; disabled?: boolean }) {
  return <button type="button" className="chip" aria-pressed={on} onClick={onClick} disabled={disabled}>{children}</button>;
}

function FilterPanel({ F, set, setBox, setArea, onDone }: { F: Filters; set: (p: Partial<Filters>) => void; setBox: (b: BoxTypeId | "") => void; setArea: (a: AreaId | "") => void; onDone: () => void }) {
  const corr = !F.box || CORR.has(F.box);
  const toggleFin = (f: FinishId) => set({ fin: F.fin.includes(f) ? F.fin.filter(x => x !== f) : [...F.fin, f] });
  return (
    <>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}><strong style={{ font: "600 17px var(--f-display)" }}>Describe your box</strong><button className="btn small btn-ghost fclose" type="button" onClick={onDone}>Done</button></div>
      <div className="fgroup"><h3>Box type</h3><div className="chips">
        <Chip on={!F.box} onClick={() => setBox("")}>Any<small>{MAKERS.length}</small></Chip>
        {TYPES.map(t => <Chip key={t.id} on={F.box === t.id} onClick={() => setBox(t.id)}>{t.name}<small>{TYPECOUNT[t.id]}</small></Chip>)}
      </div></div>
      <div className="fgroup"><h3>Quantity needed</h3><div className="field">
        <label className="sr" htmlFor="bm-qty">Quantity needed</label>
        <input id="bm-qty" type="number" inputMode="numeric" min={0} step={50} placeholder="For example 1000" value={F.qty} onChange={e => set({ qty: e.target.value })} />
        <div className="chips">{[500, 1000, 2000, 5000].map(q => <Chip key={q} on={+F.qty === q} onClick={() => set({ qty: String(q) })}>{fmt(q)}</Chip>)}</div>
      </div></div>
      <div className="fgroup"><h3>Delivery area</h3><div className="field">
        <label className="sr" htmlFor="bm-area">Delivery area</label>
        <select id="bm-area" value={F.area} onChange={e => setArea(e.target.value as AreaId | "")}>
          <option value="">Not chosen</option>
          {(Object.keys(DELIVERY) as AreaId[]).map(k => <option key={k} value={k}>{DELIVERY[k][0]}</option>)}
        </select>
        <p className="hint">Used for distance and the nearest-first sort.</p>
      </div></div>
      <div className="fgroup"><h3>Printing method</h3><div className="chips">
        <Chip on={!F.print} onClick={() => set({ print: "" })}>Any</Chip>
        {(Object.keys(PRINT) as PrintId[]).map(p => <Chip key={p} on={F.print === p} onClick={() => set({ print: p })}>{PRINT[p]}<small>{PRINT_SUB[p]}</small></Chip>)}
      </div></div>
      <div className="fgroup"><h3>Finishes</h3><div className="chips">
        {(Object.keys(FIN) as FinishId[]).map(f => <Chip key={f} on={F.fin.includes(f)} onClick={() => toggleFin(f)}>{FIN[f]}</Chip>)}
      </div></div>
      <div className="fgroup"><h3>Board strength</h3><div className="chips">
        <Chip on={!F.ply} onClick={() => set({ ply: "" })}>Any</Chip>
        {(["3", "5", "7"] as const).map(p => <Chip key={p} on={F.ply === p} onClick={() => set({ ply: p })} disabled={!corr}>{p} ply</Chip>)}
      </div>{!corr && <p className="hint" style={{ marginTop: 6 }}>Ply applies to corrugated boxes only.</p>}</div>
      <div className="fgroup"><h3>Show only</h3>
        {(Object.keys(TOGGLE_LABELS) as (keyof Toggles)[]).map(k => (
          <label key={k} className="toggle"><input type="checkbox" checked={F.tg[k]} onChange={e => set({ tg: { ...F.tg, [k]: e.target.checked } })} /><span className="sw" aria-hidden="true" /><span>{TOGGLE_LABELS[k]}</span></label>
        ))}
      </div>
      <button className="btn" type="button" onClick={() => set(emptyFilters())}>Clear all filters</button>
    </>
  );
}

function ActivePills({ F, set }: { F: Filters; set: (p: Partial<Filters>) => void }) {
  const pills: [string, string, string, () => void][] = [];
  if (F.box) pills.push(["box", "Box", TNAME[F.box], () => set({ box: "" })]);
  if (+F.qty) pills.push(["qty", "Quantity", fmt(+F.qty), () => set({ qty: "" })]);
  if (F.area) pills.push(["area", "Delivery", areaName(F.area), () => set({ area: "" })]);
  if (F.print) pills.push(["print", "Printing", PRINT[F.print], () => set({ print: "" })]);
  for (const f of F.fin) pills.push([`fin:${f}`, "Finish", FIN[f], () => set({ fin: F.fin.filter(x => x !== f) })]);
  if (F.ply) pills.push(["ply", "Board", `${F.ply} ply`, () => set({ ply: "" })]);
  for (const k of Object.keys(F.tg) as (keyof Toggles)[]) if (F.tg[k]) pills.push([`tg:${k}`, "Only", TOGGLE_LABELS[k], () => set({ tg: { ...F.tg, [k]: false } })]);
  return <div className="pills">{pills.map(([k, a, b, clear]) => <button key={k} className="pill" type="button" onClick={clear} aria-label={`Remove ${a} ${b}`}><span>{a}: <b>{b}</b></span><span className="x" aria-hidden="true">×</span></button>)}</div>;
}

function HiddenSummary({ hidden, F }: { hidden: { why: HideReason }[]; F: Filters }) {
  if (!hidden.length) return null;
  const counts = new Map<HideReason, number>();
  for (const h of hidden) counts.set(h.why, (counts.get(h.why) ?? 0) + 1);
  const label = (k: HideReason, n: number) => {
    switch (k) {
      case "box": return `${n} don't make ${F.box ? TNAME[F.box].toLowerCase() : "this box"}`;
      case "moq": return `${n} state a minimum order above ${fmt(+F.qty)}`;
      case "ply": return `${n} don't list any corrugated box, so ply does not apply`;
      default: return `${n} fail “${TOGGLE_LABELS[k.slice(3) as keyof Toggles]}”`;
    }
  };
  return (
    <details className="hidden-note">
      <summary>{hidden.length} {hidden.length === 1 ? "manufacturer is" : "manufacturers are"} hidden by your filters</summary>
      <ul>{[...counts].map(([k, n]) => <li key={k}>{label(k, n)}</li>)}</ul>
      <p style={{ marginTop: 6 }}>We hide a maker only when something they have stated rules it out. An estimate never hides a maker.</p>
    </details>
  );
}

function MakerCard({ r, F, onContact }: { r: Result; F: Filters; onContact: (k: "wa" | "call", m: Maker) => void }) {
  const m = r.m, pre = !F.box && m.types.length > 1 && Object.keys(m.moq).length > 1 ? "from " : "";
  const likely = r.group === "likely1" || r.group === "likely2";
  const chips = m.chips.filter(c => !(c.name === "Startup friendly" && m.startup === "dark"));
  return (
    <article className={`card ${likely ? "likelycard" : ""}`} id={`m${m.id}`}>
      <Photos m={m} />
      <div className="cbody">
        <div className="chead">
          <div><h3>{m.name}</h3><p className="where">{m.area}{r.sc.d != null ? ` · ${r.sc.d.toFixed(1)} km from ${areaName(F.area)}` : ""}</p></div>
          <div className="badges">
            {r.group === "confirmed" && <span className="tag ok">Confirmed fit</span>}
            {likely && <span className="tag likely">Likely fit</span>}
            {m.quoted && <span className="tag quoted">Quoted through Snaplogo</span>}
            <StartupTag m={m} />
          </div>
        </div>
        <div className="tagrow">
          {m.warns.map(w => <span key={w.name} className="tag bad">{w.name}</span>)}
          {chips.map(c => <span key={c.name} className="tag good">{c.name}</span>)}
          {profileChips(m).map(c => <span key={c} className="tag plain">{c}</span>)}
        </div>
        {r.missing.length > 0 && <p className="missing"><b>Not stated:</b> {r.missing.map(x => x.text).join("; ")}.</p>}
        <div className="facts"><Fact k="Minimum order" f={moqFact(r.mo, pre)} /><Fact k="Lead time" f={leadFact(m.lead)} /><Fact k="Google rating" f={ratingFact(m)} /></div>
        <p className="sum">{m.summary}</p>
        <div className="actions">
          <a className="btn btn-accent" href={`#maker-${m.id}`}>View profile</a>
          <button className="btn" type="button" onClick={() => onContact("wa", m)}>WhatsApp</button>
          <button className="btn" type="button" onClick={() => onContact("call", m)}>Call</button>
        </div>
      </div>
    </article>
  );
}

function ResultsList({ F, sort, setSort, set, quoteHref, onToggleFilters, onShare, onContact }: {
  F: Filters; sort: SortKey; setSort: (s: SortKey) => void; set: (p: Partial<Filters>) => void; quoteHref: string;
  onToggleFilters: () => void; onShare: () => void; onContact: (k: "wa" | "call", m: Maker) => void;
}) {
  const R = useMemo(() => compute(F), [F]);
  const list = useMemo(() => sortList(R.shown, sort), [R, sort]);
  const conf = list.filter(x => x.group === "confirmed"), likely = [...list.filter(x => x.group === "likely1"), ...list.filter(x => x.group === "likely2")], all = list.filter(x => x.group === "all");
  const section = (title: string, sub: string, arr: Result[], dashed: boolean) => arr.length > 0 && (
    <>
      <div className={`sectionhead ${dashed ? "dashed" : ""}`}><h2>{title} ({arr.length})</h2><p>{sub}</p></div>
      <div className="cards">{arr.map(r => <MakerCard key={r.m.id} r={r} F={F} onContact={onContact} />)}</div>
    </>
  );
  const sortOpts: [SortKey, string][] = [["best", "Best match"], ["near", "Nearest first"], ["rating", "Google rating"], ["moq", "Lowest minimum order"]];
  return (
    <>
      <div className="rhead">
        <div>
          <span className="count">{R.fit ? `${conf.length} confirmed · ${likely.length} likely` : `${list.length} manufacturers`}</span>
          <span className="count"> <span>of {MAKERS.length} checked</span></span>
        </div>
        <div className="rtools">
          <button className="btn small mfbtn" type="button" onClick={onToggleFilters} aria-controls="bm-filters">Filters</button>
          <label>Sort<select value={sort} onChange={e => setSort(e.target.value as SortKey)}>
            {sortOpts.map(([k, l]) => <option key={k} value={k} disabled={k === "near" && !F.area}>{l}{k === "near" && !F.area ? " (choose an area)" : ""}</option>)}
          </select></label>
          <button className="btn small" type="button" onClick={onShare}>Share this search</button>
        </div>
      </div>
      <ActivePills F={F} set={set} />
      <HiddenSummary hidden={R.hidden} F={F} />
      {R.fit && list.length > 0 && <div className="nextbar"><p><b>Next:</b> check what a box like yours should cost before you call anyone.</p><a className="btn" href="#price">Check the fair price</a></div>}
      {!list.length ? (
        <div className="box" style={{ marginTop: 12 }}>
          <h2>No manufacturer matches all of these</h2>
          <p>{R.hidden.length} are hidden by what they have stated. Try a smaller quantity, remove a finish, or clear a filter. You can also <a href={quoteHref}>get 3 quotes</a> and let us find makers for you.</p>
          <p style={{ marginTop: 10 }}><button className="btn" type="button" onClick={() => set(emptyFilters())}>Clear all filters</button></p>
        </div>
      ) : R.fit ? (
        <>
          {section("Confirmed fits", "Everything they have stated meets every filter you set.", conf, false)}
          {section("Likely fits", "They have not stated something you filtered on. Ask them to confirm before you order.", likely, true)}
        </>
      ) : section("All manufacturers", "Set a box type and quantity to see confirmed and likely fits.", all, false)}
      <Get3 href={quoteHref} />
    </>
  );
}

function copyText(txt: string, done: (ok: boolean) => void) {
  const fallback = () => {
    const ta = document.createElement("textarea");
    ta.value = txt; ta.style.position = "fixed"; ta.style.opacity = "0";
    document.body.appendChild(ta); ta.select();
    let ok = false;
    try { ok = document.execCommand("copy"); } catch { /* unsupported */ }
    ta.remove(); done(ok);
  };
  try { navigator.clipboard.writeText(txt).then(() => done(true), fallback); } catch { fallback(); }
}

function ContactDialog({ modal, F, onClose, toast }: { modal: Modal; F: Filters; onClose: () => void; toast: (t: string) => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (modal && !d.open) d.showModal();
    else if (!modal && d.open) d.close();
  }, [modal]);
  let content: ReactNode = null;
  if (modal?.kind === "share") content = (
    <>
      <h2 id="bm-modal-title">Share this search</h2>
      <p className="note">Anyone who opens this link sees the same filters.</p>
      <div className="sharebox"><input readOnly value={modal.link} aria-label="Link" onFocus={e => e.currentTarget.select()} /><button className="btn btn-accent" type="button" onClick={() => copyText(modal.link, ok => toast(ok ? "Link copied" : "Press Ctrl+C to copy the link"))}>Copy link</button></div>
      <button className="btn" type="button" onClick={onClose}>Close</button>
    </>
  );
  else if (modal) {
    const m = modal.m, gaps = gapList(m, F);
    const ask = gaps.length > 0 && <div className="askbox"><b>Worth asking them for:</b><ul>{gaps.map(g => <li key={g}>{g}</li>)}</ul></div>;
    const wa = waLink(m, F);
    content = modal.kind === "wa" ? (
      <>
        <h2 id="bm-modal-title">Message {m.name} on WhatsApp</h2>
        <p className="note">This message will be filled in for you. Edit it before you send.</p>
        <div className="msgbox">{waText(m, F)}</div>
        {ask}
        <div className="actions">
          {wa ? <a className="btn btn-accent" href={wa} target="_blank" rel="noopener noreferrer">Open WhatsApp chat</a> : <span className="note">No mobile number is listed for them. Call instead, or copy the message.</span>}
          <button className="btn" type="button" onClick={() => copyText(waText(m, F), ok => toast(ok ? "Message copied" : "Select the text to copy it"))}>Copy message</button>
          <button className="btn btn-ghost" type="button" onClick={onClose}>Close</button>
        </div>
        <p className="note">{wa ? "The number comes from their website or Google listing and may not be on WhatsApp. " : ""}You deal with the manufacturer directly. Snaplogo takes no commission.</p>
      </>
    ) : (
      <>
        <h2 id="bm-modal-title">Call {m.name}</h2>
        {m.phones.length ? m.phones.map(ph => <div key={ph} className="phone"><span>{ph}</span><a className="btn btn-accent small" href={telHref(ph)}>Call</a></div>) : <p className="note">No phone number is listed for them.{m.website ? " Try their website." : ""}</p>}
        <p className="note">Numbers come from their website or Google listing. Please say you found them on Snaplogo.</p>
        {ask}
        <div className="actions"><button className="btn btn-ghost" type="button" onClick={onClose}>Close</button></div>
      </>
    );
  }
  return (
    <dialog ref={ref} className="bm-modal" aria-labelledby="bm-modal-title" onClose={onClose} onClick={e => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="sheet">{content}</div>
    </dialog>
  );
}
