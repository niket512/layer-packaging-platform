import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { lpQuery } from "@/lib/lp-tracking";
import {
  CORR, DELIVERY, FIN, MAKERS, PRINT, PRINT_SUB, TNAME, TPLURAL, TOGGLE_LABELS, TYPECOUNT, TYPES, areaName, compute, emptyFilters, filtersFromSearch,
  filtersToSearch, hasFit, sortList, telHref, waLink, type AreaId, type BoxTypeId, type FinishId, type Filters, type HideReason, type Maker,
  type PrintId, type Result, type SortKey, type Toggles,
} from "./makers";
import { Cta, Fact, Photos, PhoneIcon, ReviewChip, TermsChip, WaIcon, WarnChip, fmt, leadValue, moqValue, ratingValue } from "./bits";
import { MakerProfile } from "./MakerProfile";
import { PriceCheck, priceInputFrom, type PriceState } from "./PriceCheck";
import { HowWeRank } from "./HowWeRank";
import { defaultsFor, priceFinishesFor, priceTypeFor } from "./price-model";

type Dialog = { kind: "maker"; id: number } | { kind: "rank" } | { kind: "share"; link: string } | null;

function dialogFromHash(hash: string): Dialog {
  const h = hash.replace(/^#/, "");
  if (h === "rank") return { kind: "rank" };
  const m = /^maker-(\d+)$/.exec(h);
  if (m && MAKERS.some(x => x.id === +m[1]!)) return { kind: "maker", id: +m[1]! };
  return null;
}

const EXAMPLES: Record<string, Partial<Filters>> = {
  "Mailers, 1,000 pcs, Koramangala": { box: "mailer", qty: "1000", area: "koramangala" },
  "Mono cartons, 5,000, offset": { box: "mono", qty: "5000", print: "offset" },
  "Rigid boxes, 500, foil": { box: "rigid", qty: "500", fin: ["foil"] },
};

export function BoxMakersPage() {
  const [F, setF] = useState<Filters>(emptyFilters);
  const [sort, setSort] = useState<SortKey>("best");
  const [price, setPrice] = useState<PriceState>(() => ({ P: priceInputFrom("mailer", 1000), key: "" }));
  const [priceOpen, setPriceOpen] = useState(false);
  const [dialog, setDialog] = useState<Dialog>(null);
  const [toast, setToast] = useState("");
  const [quoteHref, setQuoteHref] = useState("/lp/a");
  const pushed = useRef(false);
  const priceRef = useRef<HTMLDetailsElement>(null);
  const resultsRef = useRef<HTMLElement>(null);

  /* Browser-only state (shared search, hash dialog, ad params) is read after hydration so server and client render the same page. */
  useEffect(() => {
    setF(filtersFromSearch(location.search));
    setQuoteHref(`/lp/a${lpQuery()}`);
    const sync = () => {
      setDialog(prev => (prev?.kind === "share" ? prev : dialogFromHash(location.hash)));
      if (location.hash === "#price") { setPriceOpen(true); requestAnimationFrame(() => priceRef.current?.scrollIntoView({ block: "start" })); }
    };
    const open = Math.floor(+(new URLSearchParams(location.search).get("open") ?? ""));
    if (window.matchMedia("(min-width: 981px)").matches) setPriceOpen(true);
    if (!location.hash && MAKERS.some(m => m.id === open)) history.replaceState(null, "", `#maker-${open}`);
    sync();
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);

  const openMaker = (id: number) => { pushed.current = true; location.hash = `maker-${id}`; };
  const openRank = () => { pushed.current = true; location.hash = "rank"; };
  const closeDialog = useCallback(() => {
    setDialog(null);
    if (location.hash === "#rank" || location.hash.startsWith("#maker-")) {
      if (pushed.current) { pushed.current = false; history.back(); }
      else history.replaceState(null, "", location.pathname + location.search);
    }
  }, []);
  const showToast = useCallback((t: string) => { setToast(t); window.setTimeout(() => setToast(""), 2200); }, []);
  const set = (patch: Partial<Filters>) => setF(prev => ({ ...prev, ...patch }));
  const setBox = (box: BoxTypeId | "") => setF(prev => ({ ...prev, box, ply: box && !CORR.has(box) ? "" : prev.ply }));
  const setArea = (area: AreaId | "") => { set({ area }); if (!area && sort === "near") setSort("best"); };

  /* The price check follows the search wherever the search says something about the box, without overwriting edits made there. */
  useEffect(() => {
    setPrice(prev => {
      const key = JSON.stringify([F.box, F.qty, F.print, F.fin, F.ply]);
      if (key === prev.key) return prev;
      let P = prev.P;
      const pbox = priceTypeFor(F.box);
      if (pbox && pbox !== P.box) P = { ...P, ...defaultsFor(pbox) };
      if (+F.qty >= 50) P = { ...P, qty: +F.qty };
      if (F.print) P = { ...P, print: ({ flexo: "logo", offset: "full", digital: "full", screen: "logo", uv: "full" } as const)[F.print] };
      const fin = priceFinishesFor(F.fin);
      if (fin.length) P = { ...P, fin };
      if (F.ply) P = { ...P, ply: +F.ply };
      return { P, key, rev: (prev.rev ?? 0) + 1 };
    });
  }, [F]);

  const dialogMaker = dialog?.kind === "maker" ? MAKERS.find(m => m.id === dialog.id) ?? null : null;
  return (
    <div className="bm-page">
      <header className="top">
        <div className="wrap">
          <a className="logo" href="/lp/box-makers" aria-label="Snaplogo box makers">
            <picture><source srcSet="/snaplogo-logo-dark.svg" media="(prefers-color-scheme: dark)" /><img src="/snaplogo-logo.svg" alt="Snaplogo" width={289} height={60} /></picture>
            <span>Box makers · Bengaluru</span>
          </a>
          <div className="toptag"><span className="hide-sm"><b>Free for brands.</b> No commission.</span><button className="linkbtn" type="button" onClick={openRank}>How we rank</button></div>
        </div>
      </header>
      <main className="wrap">
        <section className="hero">
          <h1>Find the right box manufacturer in Bengaluru</h1>
          <p>Tell us what you need. See which manufacturers can make it, with their minimum order, materials, finishes and what their customers say, and a fair price for your box. Then call or WhatsApp them directly.</p>
          <div className="promise"><span>{MAKERS.length} manufacturers checked</span><span>Direct contacts</span><span>No paid placements</span><span>Every estimate labelled</span></div>
          <div className="try"><span>Try:</span>
            {Object.entries(EXAMPLES).map(([label, e]) => (
              <button key={label} className="chip" type="button" onClick={() => { setF({ ...emptyFilters(), ...e, fin: e.fin?.slice() ?? [] }); resultsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }); }}>{label}</button>
            ))}
          </div>
        </section>
        <FilterBar F={F} set={set} setBox={setBox} setArea={setArea} />
        <div className="layout">
          <aside className="pcside" aria-label="Price estimate">
            <PriceCheck ref={priceRef} open={priceOpen} onToggle={setPriceOpen} state={price} setState={setPrice} />
          </aside>
          <section ref={resultsRef} aria-label="Manufacturers" style={{ scrollMarginTop: 80 }}>
            <ResultsList F={F} sort={sort} setSort={setSort} set={set} quoteHref={quoteHref} onOpen={openMaker}
              onShare={() => setDialog({ kind: "share", link: location.origin + location.pathname + filtersToSearch(F) })} />
          </section>
        </div>
      </main>
      <footer className="bm-footer"><div className="wrap">Snaplogo box makers, Bengaluru. Profiles come from each maker's website, Google listing, buyer reviews and our calls, checked December 2026. Google ratings, reviews and photos are a December 2026 snapshot; photos belong to the makers or the Google Maps contributors credited on them. Estimates are ours and always marked.</div></footer>
      <Modal open={Boolean(dialogMaker)} onClose={closeDialog} labelledBy="bm-maker-title">
        {dialogMaker && <MakerProfile m={dialogMaker} F={F} onClose={closeDialog} />}
      </Modal>
      <Modal open={dialog?.kind === "rank"} onClose={closeDialog} labelledBy="bm-rank-title"><HowWeRank onClose={closeDialog} /></Modal>
      <Modal open={dialog?.kind === "share"} onClose={() => setDialog(null)} labelledBy="bm-share-title" narrow>
        {dialog?.kind === "share" && <ShareSheet link={dialog.link} onClose={() => setDialog(null)} toast={showToast} />}
      </Modal>
      {toast && <div className="toast" role="status">{toast}</div>}
    </div>
  );
}

/** Native modal dialog: focus trap, Escape and backdrop click close it. */
function Modal({ open, onClose, labelledBy, narrow, children }: { open: boolean; onClose: () => void; labelledBy: string; narrow?: boolean; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) { d.showModal(); d.scrollTop = 0; }
    else if (!open && d.open) d.close();
  }, [open]);
  return (
    <dialog ref={ref} className={narrow ? "narrow" : undefined} aria-labelledby={labelledBy}
      onCancel={e => { e.preventDefault(); onClose(); }} onClick={e => { if (e.target === e.currentTarget) onClose(); }}>
      {children}
    </dialog>
  );
}

function Chip({ on, onClick, children, disabled }: { on: boolean; onClick: () => void; children: ReactNode; disabled?: boolean }) {
  return <button type="button" className="chip" aria-pressed={on} onClick={onClick} disabled={disabled}>{children}</button>;
}

/** Filters across the top: box type, the main specs in one row, finishes and "only show" behind More filters. */
function FilterBar({ F, set, setBox, setArea }: { F: Filters; set: (p: Partial<Filters>) => void; setBox: (b: BoxTypeId | "") => void; setArea: (a: AreaId | "") => void }) {
  const [more, setMore] = useState(false);
  const corr = !F.box || CORR.has(F.box);
  const extra = F.fin.length + Object.values(F.tg).filter(Boolean).length;
  const toggleFin = (f: FinishId) => set({ fin: F.fin.includes(f) ? F.fin.filter(x => x !== f) : [...F.fin, f] });
  return (
    <section className="fbar" aria-label="Describe your box">
      <div>
        <span className="flabel">Box type</span>
        <div className="chips">
          <Chip on={!F.box} onClick={() => setBox("")}>Any<small>{MAKERS.length}</small></Chip>
          {TYPES.map(t => <Chip key={t.id} on={F.box === t.id} onClick={() => setBox(t.id)}>{t.name}<small>{TYPECOUNT[t.id]}</small></Chip>)}
        </div>
      </div>
      <div className="ffields">
        <div>
          <label className="flabel" htmlFor="bm-qty">Quantity</label>
          <input id="bm-qty" className="input" type="number" inputMode="numeric" min={0} step={50} placeholder="e.g. 1000" value={F.qty} onChange={e => set({ qty: e.target.value })} title="Hides makers whose stated minimum is higher. An estimate never hides anyone." />
        </div>
        <div>
          <label className="flabel" htmlFor="bm-print">Printing</label>
          <select id="bm-print" value={F.print} onChange={e => set({ print: e.target.value as PrintId | "" })}>
            <option value="">Any</option>
            {(Object.keys(PRINT) as PrintId[]).map(p => <option key={p} value={p}>{PRINT[p]} ({PRINT_SUB[p]})</option>)}
          </select>
        </div>
        <div>
          <label className="flabel" htmlFor="bm-ply">Board strength</label>
          <select id="bm-ply" value={corr ? F.ply : ""} disabled={!corr} onChange={e => set({ ply: e.target.value as Filters["ply"] })} title={corr ? undefined : "Ply applies to corrugated boxes only"}>
            <option value="">{corr ? "Any" : "Not corrugated"}</option>
            {(["3", "5", "7"] as const).map(p => <option key={p} value={p}>{p} ply</option>)}
          </select>
        </div>
        <div>
          <label className="flabel" htmlFor="bm-area">Deliver to</label>
          <select id="bm-area" value={F.area} onChange={e => setArea(e.target.value as AreaId | "")}>
            <option value="">Anywhere in Bengaluru</option>
            {(Object.keys(DELIVERY) as AreaId[]).map(k => <option key={k} value={k}>{DELIVERY[k][0]}</option>)}
          </select>
        </div>
        <button className="btn fmore" type="button" aria-expanded={more} aria-controls="bm-more" onClick={() => setMore(o => !o)}>
          {more ? "Fewer filters" : "More filters"}{extra ? ` (${extra})` : ""}
        </button>
      </div>
      {more && (
        <div className="fextra" id="bm-more">
          <div><span className="flabel">Finishes</span><div className="chips">
            {(Object.keys(FIN) as FinishId[]).map(f => <Chip key={f} on={F.fin.includes(f)} onClick={() => toggleFin(f)}>{FIN[f]}</Chip>)}
          </div></div>
          <div><span className="flabel">Only show</span><div className="checks">
            {(Object.keys(TOGGLE_LABELS) as (keyof Toggles)[]).map(k => (
              <label key={k} className="check"><input type="checkbox" checked={F.tg[k]} onChange={e => set({ tg: { ...F.tg, [k]: e.target.checked } })} />{TOGGLE_LABELS[k]}</label>
            ))}
          </div></div>
        </div>
      )}
      <div className="ffoot">
        <span>A stated minimum above your quantity hides a maker; an estimate never does. Delivery area sets distance and the nearest-first sort.</span>
        <button className="linkbtn" type="button" onClick={() => set(emptyFilters())}>Clear all filters</button>
      </div>
    </section>
  );
}

function ActivePills({ F, set }: { F: Filters; set: (p: Partial<Filters>) => void }) {
  const pills: [string, string, () => void][] = [];
  if (F.box) pills.push(["box", TNAME[F.box], () => set({ box: "" })]);
  if (+F.qty) pills.push(["qty", `${fmt(+F.qty)} pcs`, () => set({ qty: "" })]);
  if (F.print) pills.push(["print", `${PRINT[F.print]} print`, () => set({ print: "" })]);
  for (const f of F.fin) pills.push([`fin:${f}`, FIN[f], () => set({ fin: F.fin.filter(x => x !== f) })]);
  if (F.ply) pills.push(["ply", `${F.ply} ply`, () => set({ ply: "" })]);
  if (F.area) pills.push(["area", `To ${areaName(F.area)}`, () => set({ area: "" })]);
  for (const k of Object.keys(F.tg) as (keyof Toggles)[]) if (F.tg[k]) pills.push([`tg:${k}`, TOGGLE_LABELS[k], () => set({ tg: { ...F.tg, [k]: false } })]);
  if (!pills.length) return null;
  return <div className="pills">{pills.map(([k, label, clear]) => <button key={k} className="pill" type="button" onClick={clear} aria-label={`Remove filter: ${label}`}><span>{label}</span><span className="x" aria-hidden="true">×</span></button>)}</div>;
}

function HiddenSummary({ hidden, F }: { hidden: { why: HideReason }[]; F: Filters }) {
  if (!hidden.length) return null;
  const counts = new Map<HideReason, number>();
  for (const h of hidden) counts.set(h.why, (counts.get(h.why) ?? 0) + 1);
  const label = (k: HideReason, n: number) => {
    switch (k) {
      case "box": return `${n} don't list ${F.box ? TPLURAL[F.box] : "this box"}`;
      case "moq": return `${n} state a minimum order above ${fmt(+F.qty)}`;
      case "ply": return `${n} don't list any corrugated box, so ply does not apply`;
      default: return `${n} are not “${TOGGLE_LABELS[k.slice(3) as keyof Toggles]}”`;
    }
  };
  return (
    <details className="hidden-note">
      <summary>{hidden.length} {hidden.length === 1 ? "manufacturer is" : "manufacturers are"} hidden by your filters</summary>
      <ul>{[...counts].map(([k, n]) => <li key={k}>{label(k, n)}</li>)}</ul>
    </details>
  );
}

function FitBadge({ r }: { r: Result }) {
  if (r.group === "confirmed") return <span className="fit yes">✓ Confirmed fit</span>;
  return <span className="fit maybe"><span><b>Likely fit</b> · {r.missing.map(x => x.text).join("; ")}</span></span>;
}

function MakerCard({ r, F, onOpen }: { r: Result; F: Filters; onOpen: (id: number) => void }) {
  const m = r.m, pre = !F.box && Object.keys(m.moq).length > 1 && r.mo && Object.values(m.moq).some(x => x.v !== r.mo!.v) ? "From " : "";
  const wa = waLink(m, F), phone = m.phones[0];
  const types = m.types.map(t => TNAME[t]);
  const chips = m.chips;
  return (
    <article className={`card${r.group === "likely1" || r.group === "likely2" ? " likely" : ""}`}>
      <Photos m={m} />
      <div className="cbody">
        <div className="ctop"><div>
          <button type="button" className="cname" onClick={() => onOpen(m.id)}>{m.name}</button>
          <div className="cwhere">{m.area}{r.sc.d != null ? ` · ${r.sc.d < 10 ? r.sc.d.toFixed(1) : Math.round(r.sc.d)} km` : ""}</div>
        </div></div>
        {(r.group !== "all" || m.quoted) && <div className="badges">{r.group !== "all" && <FitBadge r={r} />}{m.quoted && <span className="fit snap">Quoted through Snaplogo</span>}</div>}
        {m.warns.length > 0 && <div className="markers">{m.warns.map(w => <WarnChip key={w.name} l={w} />)}</div>}
        {(chips.length > 0 || m.startup === "outline") && <div className="markers"><TermsChip m={m} />{chips.slice(0, 4).map(c => <ReviewChip key={c.name} l={c} />)}</div>}
        {m.trust.length > 0 && <div className="markers">{m.trust.slice(0, chips.length ? 4 : 6).map(c => <span key={c} className="marker">{c}</span>)}</div>}
        <div className="facts">
          <Fact k="Min. order">{moqValue(r.mo, pre)}</Fact>
          <Fact k="Lead time">{leadValue(m.lead)}</Fact>
          <Fact k="Google rating">{ratingValue(m)}</Fact>
        </div>
        <p className="makes"><b>Makes:</b> {types.slice(0, 5).join(", ")}{types.length > 5 ? ` +${types.length - 5}` : ""}</p>
        {m.about && <p className="sum">{m.about}</p>}
        <div className="actions">
          <button className="btn primary" type="button" onClick={() => onOpen(m.id)}>View profile</button>
          {wa && <a className="btn wa" href={wa} target="_blank" rel="noopener noreferrer"><WaIcon />WhatsApp</a>}
          {phone && <a className="btn" href={telHref(phone)} aria-label={`Call ${m.name} on ${phone}`}><PhoneIcon />Call</a>}
        </div>
      </div>
    </article>
  );
}

function ResultsList({ F, sort, setSort, set, quoteHref, onOpen, onShare }: {
  F: Filters; sort: SortKey; setSort: (s: SortKey) => void; set: (p: Partial<Filters>) => void; quoteHref: string;
  onOpen: (id: number) => void; onShare: () => void;
}) {
  const R = useMemo(() => compute(F), [F]);
  const list = useMemo(() => sortList(R.shown, sort), [R, sort]);
  const conf = list.filter(x => x.group === "confirmed"), likely = list.filter(x => x.group === "likely1" || x.group === "likely2");
  const grid = (arr: Result[]) => <div className="grid">{arr.map(r => <MakerCard key={r.m.id} r={r} F={F} onOpen={onOpen} />)}</div>;
  const grouped = R.fit && sort === "best";
  const sortOpts: [SortKey, string][] = [["best", "Best match"], ["near", "Nearest first"], ["rating", "Google rating"], ["moq", "Lowest minimum order"]];
  return (
    <>
      <div className="resbar">
        <div className="count">{list.length ? <><b>{list.length}</b> manufacturer{list.length === 1 ? "" : "s"}{R.fit ? ` · ${conf.length} confirmed, ${likely.length} likely` : ""}</> : "No matches"}</div>
        <div className="rtools">
          <label className="sr" htmlFor="bm-sort">Sort</label>
          <select id="bm-sort" value={sort} onChange={e => setSort(e.target.value as SortKey)}>
            {sortOpts.map(([k, l]) => <option key={k} value={k} disabled={k === "near" && !F.area}>{l}{k === "near" && !F.area ? " (choose where to deliver)" : ""}</option>)}
          </select>
          <button className="btn" type="button" onClick={onShare}>Share</button>
        </div>
      </div>
      <ActivePills F={F} set={set} />
      <p className="legend"><span className="est" style={{ cursor: "default" }}>~500<sup>est.</sup></span> marks a Snaplogo estimate where the manufacturer hasn't published a figure. Tap it to see what it's based on, and confirm with them.</p>
      <HiddenSummary hidden={R.hidden} F={F} />
      {!list.length ? (
        <div className="empty"><b>No manufacturer matches all your filters.</b><span>Try a higher quantity, another box type or fewer filters, or let us find makers for you.</span>
          <span style={{ display: "flex", gap: 8, flexWrap: "wrap", justifyContent: "center" }}><button className="btn" type="button" onClick={() => set(emptyFilters())}>Clear filters</button><a className="btn primary" href={quoteHref}>Get 3 quotes</a></span></div>
      ) : grouped ? (
        <>
          {conf.length > 0 && <><div className="section-h"><h2>Confirmed fits</h2><p>Everything they have stated meets your filters.</p></div>{grid(conf)}</>}
          {likely.length > 0 && <><div className="section-h"><h2>Likely fits · ask them to confirm</h2><p>Each card says what they haven't stated.</p></div>{grid(likely)}</>}
        </>
      ) : <div style={{ marginTop: 12 }}>{grid(list)}</div>}
      <Cta href={quoteHref} />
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

function ShareSheet({ link, onClose, toast }: { link: string; onClose: () => void; toast: (t: string) => void }) {
  return (
    <>
      <div className="mhead"><h2 id="bm-share-title">Share this search</h2><button className="close" type="button" onClick={onClose} aria-label="Close">×</button></div>
      <div className="mbody" style={{ gap: 12 }}>
        <p className="note">Anyone who opens this link sees the same filters.</p>
        <div className="sharebox"><input readOnly value={link} aria-label="Link to this search" onFocus={e => e.currentTarget.select()} /><button className="btn primary" type="button" onClick={() => copyText(link, ok => toast(ok ? "Link copied" : "Press Ctrl+C to copy the link"))}>Copy link</button></div>
      </div>
    </>
  );
}
