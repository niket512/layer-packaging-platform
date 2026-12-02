import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { lpQuery } from "@/lib/lp-tracking";
import {
  CORR, DELIVERY, FIN, MAKERS, PRINT, PRINT_SUB, QTY_RANGES, TNAME, TPLURAL, TOGGLE_LABELS, TYPECOUNT, TYPES, areaName, compute, emptyFilters, filtersFromSearch,
  filtersToSearch, qtyLabel, sortList, telHref, type AreaId, type BoxTypeId, type FinishId, type Filters, type HideReason, type Maker,
  type PrintId, type Result, type SortKey, type Toggles,
} from "./makers";
import {
  ArrowIcon, CheckIcon, ChevronIcon, CloseIcon, CopyIcon, Cta, InfoIcon, Media, Metric, MoonIcon, PhoneIcon, PinIcon, ReviewChip, SearchIcon,
  ShareIcon, SlidersIcon, SunIcon, Tags, TermsChip, WaIcon, WarnChip, fmt, leadValue, moqValue, ratingValue,
} from "./bits";
import { MakerProfile } from "./MakerProfile";
import { PriceCheck, priceInputFrom, type PriceState } from "./PriceCheck";
import { HowWeRank } from "./HowWeRank";
import { defaultsFor, priceFinishesFor, priceTypeFor } from "./price-model";

type Dialog = { kind: "maker"; id: number } | { kind: "rank" } | { kind: "share"; link: string } | { kind: "wa"; id: number } | null;
type Theme = "light" | "dark" | null;
const THEME_KEY = "snaplogo.box-makers.theme";

function dialogFromHash(hash: string): Dialog {
  const h = hash.replace(/^#/, "");
  if (h === "rank") return { kind: "rank" };
  const m = /^maker-(\d+)$/.exec(h);
  if (m && MAKERS.some(x => x.id === +m[1]!)) return { kind: "maker", id: +m[1]! };
  return null;
}

const PRESETS: [string, Partial<Filters>][] = [
  ["Mailers · 1,000 pcs · Koramangala", { box: "mailer", qty: "1000", area: "koramangala" }],
  ["Mono cartons · 5,000 pcs · Offset", { box: "mono", qty: "5000", print: "offset" }],
  ["Rigid boxes · 500 pcs · Foil", { box: "rigid", qty: "500", fin: ["foil"] }],
  ["Shipping cartons · 1,000 pcs · 5 ply", { box: "shipping", qty: "1000", ply: "5" }],
];

export function BoxMakersPage() {
  const [F, setF] = useState<Filters>(emptyFilters);
  const [sort, setSort] = useState<SortKey>("best");
  const [price, setPrice] = useState<PriceState>(() => ({ P: priceInputFrom("mailer", 1000), key: "" }));
  const [priceOpen, setPriceOpen] = useState(true);
  const [dialog, setDialog] = useState<Dialog>(null);
  const [toast, setToast] = useState("");
  const [quoteHref, setQuoteHref] = useState("/lp/a");
  const [theme, setTheme] = useState<Theme>(null);
  const pushed = useRef(false);
  const resultsRef = useRef<HTMLElement>(null);

  /* Browser-only state (shared search, hash dialog, ad params, theme) is read after hydration so server and client render the same page. */
  useEffect(() => {
    setF(filtersFromSearch(location.search));
    setQuoteHref(`/lp/a${lpQuery()}`);
    try { const t = localStorage.getItem(THEME_KEY); if (t === "light" || t === "dark") setTheme(t); } catch { /* storage blocked */ }
    if (window.matchMedia("(max-width: 980px)").matches) setPriceOpen(false);
    const sync = () => {
      setDialog(prev => (prev?.kind === "share" || prev?.kind === "wa" ? prev : dialogFromHash(location.hash)));
      if (location.hash === "#price") { setPriceOpen(true); requestAnimationFrame(() => document.getElementById("price")?.scrollIntoView({ block: "start" })); }
    };
    const open = Math.floor(+(new URLSearchParams(location.search).get("open") ?? ""));
    if (!location.hash && MAKERS.some(m => m.id === open)) history.replaceState(null, "", `#maker-${open}`);
    sync();
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);

  const toggleTheme = () => {
    const current = theme ?? (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    const next = current === "dark" ? "light" : "dark";
    setTheme(next);
    try { localStorage.setItem(THEME_KEY, next); } catch { /* memory only */ }
  };
  const openMaker = (id: number) => { pushed.current = true; location.hash = `maker-${id}`; };
  const openRank = () => { pushed.current = true; location.hash = "rank"; };
  const closeDialog = useCallback(() => {
    setDialog(null);
    if (location.hash === "#rank" || location.hash.startsWith("#maker-")) {
      if (pushed.current) { pushed.current = false; history.back(); }
      else history.replaceState(null, "", location.pathname + location.search);
    }
  }, []);
  const showToast = useCallback((t: string) => { setToast(t); window.setTimeout(() => setToast(""), 2400); }, []);
  const set = (patch: Partial<Filters>) => setF(prev => ({ ...prev, ...patch }));
  const setBox = (box: BoxTypeId | "") => setF(prev => ({ ...prev, box, ply: box && !CORR.has(box) ? "" : prev.ply }));
  const setArea = (area: AreaId | "") => { set({ area }); if (!area && sort === "near") setSort("best"); };
  const share = () => setDialog({ kind: "share", link: location.origin + location.pathname + filtersToSearch(F) });

  /* The benchmark follows the search wherever the search says something about the box, without overwriting edits made there. */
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
  const waMaker = dialog?.kind === "wa" ? MAKERS.find(m => m.id === dialog.id) ?? null : null;
  /* Only a size the buyer typed goes into an enquiry; the benchmark's default size is not theirs. */
  const def = defaultsFor(price.P.box);
  const sizeEdited = [def.L - price.P.L, def.W - price.P.W, def.H - price.P.H].some(d => Math.abs(d) > 0.01);
  return (
    <div className="bm-page" data-theme={theme ?? undefined}>
      <header className="top">
        <div className="wrap">
          <div className="brand">
            <a className="logo" href="/lp/box-makers" aria-label="Snaplogo box makers">
              <img className="on-light" src="/snaplogo-logo.svg" alt="Snaplogo" width={289} height={60} />
              <img className="on-dark" src="/snaplogo-logo-dark.svg" alt="" width={289} height={60} />
            </a>
            <span className="slash" aria-hidden="true">/</span>
            <span className="city"><PinIcon />Bengaluru</span>
          </div>
          <div className="trust">
            <span><i className="ok" />{MAKERS.length} manufacturers checked</span><span><i />Direct factory contacts</span><span><i />No paid placements</span><span><i />Every estimate labelled</span>
          </div>
          <div className="actions-top">
            <button className="btn sm hide-sm" type="button" onClick={openRank}>How we rank</button>
            <button className="btn sm" type="button" onClick={share} aria-label="Share search"><ShareIcon /><span className="hide-sm">Share search</span></button>
            <button className="btn sm soft" type="button" onClick={toggleTheme} aria-label="Switch between light and dark"><span className="ic-moon"><MoonIcon /></span><span className="ic-sun"><SunIcon /></span></button>
          </div>
        </div>
      </header>

      <section className="hero">
        <div className="wrap">
          <div className="hero-row">
            <div>
              <h1>Find the right box manufacturer in Bengaluru</h1>
              <p className="lead sm-short">Compare {MAKERS.length} factories, check a fair price and contact them directly. Free, no commission.</p>
              <p className="lead lg-long">Compare {MAKERS.length} factories by minimum order, board, printing and what their buyers say, check a fair price for your box, then call or WhatsApp them directly. Free for brands, no commission.</p>
            </div>
            <div className="tpills sm-only"><span className="tpill k">{MAKERS.length} manufacturers checked</span><span className="tpill">Direct contacts</span><span className="tpill">No paid placements</span></div>
          </div>
          <div className="presets">
            <span className="kicker" style={{ marginRight: 4 }}>Try</span>
            {PRESETS.map(([label, e]) => (
              <button key={label} className="preset" type="button" onClick={() => { setF({ ...emptyFilters(), ...e, fin: e.fin?.slice() ?? [] }); resultsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }); }}>{label}</button>
            ))}
          </div>
        </div>
      </section>

      <div className="wrap">
        <FilterBar F={F} set={set} setBox={setBox} setArea={setArea} />
        <PhoneFilters F={F} set={set} setBox={setBox} setArea={setArea} />
        <div className="layout">
          <aside className="bench-col" aria-label="Fair-price benchmark">
            <PriceCheck open={priceOpen} onToggle={setPriceOpen} state={price} setState={setPrice} onPickQty={q => set({ qty: String(q) })} />
          </aside>
          <section ref={resultsRef} className="results" aria-label="Manufacturers" style={{ scrollMarginTop: 72 }}>
            <ResultsList F={F} sort={sort} setSort={setSort} set={set} quoteHref={quoteHref} onOpen={openMaker} onWhatsApp={id => setDialog({ kind: "wa", id })} />
          </section>
        </div>
      </div>
      <footer className="bm-footer"><div className="wrap">Snaplogo box makers, Bengaluru. Profiles come from each maker's website, Google listing, buyer reviews and our calls, checked December 2026. Google ratings, reviews and photos are a December 2026 snapshot; photos belong to the makers or the Google Maps contributors credited on them. Estimates are ours and always marked.</div></footer>

      <Modal open={Boolean(dialogMaker)} onClose={closeDialog} labelledBy="bm-maker-title" variant="drawer">
        {dialogMaker && <MakerProfile m={dialogMaker} F={F} P={price.P} onClose={closeDialog} onWhatsApp={() => { const id = dialogMaker.id; closeDialog(); setDialog({ kind: "wa", id }); }} />}
      </Modal>
      <Modal open={Boolean(waMaker)} onClose={() => setDialog(null)} labelledBy="bm-wa-title">
        {waMaker && <WhatsAppSheet m={waMaker} F={F} sizeIn={sizeEdited ? [price.P.L, price.P.W, price.P.H] : undefined} onClose={() => setDialog(null)} toast={showToast} />}
      </Modal>
      <Modal open={dialog?.kind === "rank"} onClose={closeDialog} labelledBy="bm-rank-title" variant="wide"><HowWeRank onClose={closeDialog} /></Modal>
      <Modal open={dialog?.kind === "share"} onClose={() => setDialog(null)} labelledBy="bm-share-title">
        {dialog?.kind === "share" && <ShareSheet link={dialog.link} onClose={() => setDialog(null)} toast={showToast} />}
      </Modal>
      {toast && <div className="toast" role="status"><i />{toast}</div>}
    </div>
  );
}

/** Native modal dialog (focus trap, Escape, backdrop click), centred or as a right slide-over drawer. */
function Modal({ open, onClose, labelledBy, variant, children }: { open: boolean; onClose: () => void; labelledBy: string; variant?: "drawer" | "wide" | "sheet"; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) { d.showModal(); d.scrollTop = 0; }
    else if (!open && d.open) d.close();
  }, [open]);
  return (
    <dialog ref={ref} className={variant} aria-labelledby={labelledBy}
      onCancel={e => { e.preventDefault(); onClose(); }} onClick={e => { if (e.target === e.currentTarget) onClose(); }}>
      {children}
    </dialog>
  );
}

type Sheet = "box" | "qty" | "print" | "ply" | "area" | "more" | null;
const SHEET_TITLE: Record<Exclude<Sheet, null>, string> = { box: "Box type", qty: "Order quantity", print: "Printing", ply: "Board strength", area: "Deliver to", more: "More filters" };

/** Phones: one sticky row of filter chips that scrolls sideways; each opens a bottom sheet of preset choices. */
function PhoneFilters({ F, set, setBox, setArea }: { F: Filters; set: (p: Partial<Filters>) => void; setBox: (b: BoxTypeId | "") => void; setArea: (a: AreaId | "") => void }) {
  const [sheet, setSheet] = useState<Sheet>(null);
  const corr = !F.box || CORR.has(F.box);
  const extra = F.fin.length + Object.values(F.tg).filter(Boolean).length;
  const active = Boolean(F.box || +F.qty || F.print || (corr && F.ply) || F.area || extra);
  const close = () => setSheet(null);
  const pick = (fn: () => void) => () => { fn(); close(); };
  const Chip = ({ k, value, label }: { k: Exclude<Sheet, null>; value: string; label: string }) => (
    <button type="button" className={`fchip${value ? " on" : ""}`} aria-haspopup="dialog" onClick={() => setSheet(k)}>{value || label}<span className="dd"><ChevronIcon /></span></button>
  );
  const Opt = ({ on, onPick, children, sub }: { on: boolean; onPick: () => void; children: ReactNode; sub?: ReactNode }) => (
    <button type="button" className="opt" aria-pressed={on} onClick={pick(onPick)}><span>{children}</span>{sub != null && <small>{sub}</small>}{on && <CheckIcon />}</button>
  );
  return (
    <div className="pfilters" role="group" aria-label="Filters">
      <div className="fchips">
        <Chip k="box" value={F.box ? TNAME[F.box] : ""} label="Box type" />
        <Chip k="qty" value={qtyLabel(F.qty)} label="Quantity" />
        <Chip k="print" value={F.print ? PRINT[F.print] : ""} label="Printing" />
        {corr && <Chip k="ply" value={F.ply ? `${F.ply} ply` : ""} label="Ply" />}
        <Chip k="area" value={F.area ? DELIVERY[F.area][0] : ""} label="Deliver to" />
        <button type="button" className={`fchip${extra ? " on" : ""}`} aria-haspopup="dialog" onClick={() => setSheet("more")}><SlidersIcon />More{extra > 0 && <span className="badge">{extra}</span>}</button>
        {active && <button type="button" className="fchip clear" onClick={() => set(emptyFilters())}>Clear</button>}
      </div>
      <Modal open={sheet !== null} onClose={close} labelledBy="bm-sheet-title" variant="sheet">
        {sheet && <>
          <div className="mhead"><h2 id="bm-sheet-title">{SHEET_TITLE[sheet]}</h2><button className="close" type="button" onClick={close} aria-label="Close"><CloseIcon /></button></div>
          <div className="sheet-body">
            {sheet === "box" && <>
              <Opt on={!F.box} onPick={() => setBox("")} sub={MAKERS.length}>Any box</Opt>
              {TYPES.map(t => <Opt key={t.id} on={F.box === t.id} onPick={() => setBox(t.id)} sub={TYPECOUNT[t.id]}>{t.name}</Opt>)}
            </>}
            {sheet === "qty" && <>
              <Opt on={!+F.qty} onPick={() => set({ qty: "" })}>Any quantity</Opt>
              {QTY_RANGES.map(([v, l]) => <Opt key={v} on={+F.qty === v} onPick={() => set({ qty: String(v) })}>{l} pcs</Opt>)}
              <form className="qexact" onSubmit={e => { e.preventDefault(); const v = new FormData(e.currentTarget).get("q"); set({ qty: String(Math.max(0, Math.round(+(v ?? 0))) || "") }); close(); }}>
                <label htmlFor="bm-qty-exact" className="kicker">Or an exact number</label>
                <div><input id="bm-qty-exact" name="q" type="number" inputMode="numeric" min={1} placeholder="e.g. 1,200" defaultValue={QTY_RANGES.some(([v]) => v === +F.qty) ? "" : F.qty} /><button className="btn sm" type="submit">Apply</button></div>
              </form>
              <p className="note">Makers whose stated minimum is above the top of your range are hidden; estimates never hide anyone.</p>
            </>}
            {sheet === "print" && <>
              <Opt on={!F.print} onPick={() => set({ print: "" })}>Any printing</Opt>
              {(Object.keys(PRINT) as PrintId[]).map(p => <Opt key={p} on={F.print === p} onPick={() => set({ print: p })} sub={PRINT_SUB[p]}>{PRINT[p]}</Opt>)}
            </>}
            {sheet === "ply" && <>
              <Opt on={!F.ply} onPick={() => set({ ply: "" })}>Any ply</Opt>
              {(["3", "5", "7"] as const).map(p => <Opt key={p} on={F.ply === p} onPick={() => set({ ply: p })}>{p} ply corrugated</Opt>)}
            </>}
            {sheet === "area" && <>
              <Opt on={!F.area} onPick={() => setArea("")}>Anywhere in Bengaluru</Opt>
              {(Object.keys(DELIVERY) as AreaId[]).map(k => <Opt key={k} on={F.area === k} onPick={() => setArea(k)}>{DELIVERY[k][0]}</Opt>)}
              <p className="note">Sets the distance on each card and the nearest-first sort.</p>
            </>}
            {sheet === "more" && <>
              <span className="kicker">Finishes</span>
              <div className="chips">{(Object.keys(FIN) as FinishId[]).map(f => <button key={f} type="button" className="chip" aria-pressed={F.fin.includes(f)} onClick={() => set({ fin: F.fin.includes(f) ? F.fin.filter(x => x !== f) : [...F.fin, f] })}>{FIN[f]}</button>)}</div>
              <span className="kicker" style={{ marginTop: 8 }}>Only show</span>
              <div>{(Object.keys(TOGGLE_LABELS) as (keyof Toggles)[]).map(k => (
                <label key={k} className="check"><input type="checkbox" checked={F.tg[k]} onChange={e => set({ tg: { ...F.tg, [k]: e.target.checked } })} />{TOGGLE_LABELS[k]}</label>
              ))}</div>
              <button className="btn" type="button" onClick={close} style={{ marginTop: 8 }}>Show results</button>
            </>}
          </div>
        </>}
      </Modal>
    </div>
  );
}

/** Filters across the top: box type pills, then quantity, printing, board and delivery area, with finishes and "only show" in a popover. */
function FilterBar({ F, set, setBox, setArea }: { F: Filters; set: (p: Partial<Filters>) => void; setBox: (b: BoxTypeId | "") => void; setArea: (a: AreaId | "") => void }) {
  const [more, setMore] = useState(false);
  const moreRef = useRef<HTMLDivElement>(null);
  const corr = !F.box || CORR.has(F.box);
  const extra = F.fin.length + Object.values(F.tg).filter(Boolean).length;
  const qty = +F.qty || 0;
  const toggleFin = (f: FinishId) => set({ fin: F.fin.includes(f) ? F.fin.filter(x => x !== f) : [...F.fin, f] });
  useEffect(() => {
    if (!more) return;
    const down = (e: MouseEvent) => { if (moreRef.current && !moreRef.current.contains(e.target as Node)) setMore(false); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") setMore(false); };
    document.addEventListener("mousedown", down);
    document.addEventListener("keydown", key);
    return () => { document.removeEventListener("mousedown", down); document.removeEventListener("keydown", key); };
  }, [more]);
  return (
    <section className="fbar" aria-label="Describe your box">
      <div className="fhead"><span className="kicker">Box type</span><button className="linkbtn" type="button" onClick={() => set(emptyFilters())}>Clear all filters</button></div>
      <div className="pills">
        <button type="button" className="pill" aria-pressed={!F.box} onClick={() => setBox("")}>Any<small>{MAKERS.length}</small></button>
        {TYPES.map(t => <button key={t.id} type="button" className="pill" aria-pressed={F.box === t.id} onClick={() => setBox(t.id)}>{t.name}<small>{TYPECOUNT[t.id]}</small></button>)}
      </div>
      <div className="ffields">
        <div>
          <div className="flab"><label className="kicker" htmlFor="bm-qty">Order quantity</label>
            <span className="qbtns">{[[500, "500"], [1000, "1k"], [2000, "2k"], [5000, "5k"]].map(([q, l]) => <button key={q} type="button" className="qbtn" aria-pressed={qty === q} onClick={() => set({ qty: String(q) })}>{l}</button>)}</span>
          </div>
          <div className="stepper">
            <button type="button" aria-label="Fewer boxes" onClick={() => set({ qty: qty - 250 > 0 ? String(qty - 250) : "" })}>−</button>
            <input id="bm-qty" type="number" inputMode="numeric" min={0} step={50} placeholder="Any" value={F.qty} onChange={e => set({ qty: e.target.value })} />
            <span className="u">pcs</span>
            <button type="button" aria-label="More boxes" onClick={() => set({ qty: String(qty + 250) })}>+</button>
          </div>
        </div>
        <div>
          <div className="flab"><label className="kicker" htmlFor="bm-print">Printing</label></div>
          <select id="bm-print" className="sel" value={F.print} onChange={e => set({ print: e.target.value as PrintId | "" })}>
            <option value="">Any printing</option>
            {(Object.keys(PRINT) as PrintId[]).map(p => <option key={p} value={p}>{PRINT[p]} ({PRINT_SUB[p]})</option>)}
          </select>
        </div>
        <div>
          <div className="flab"><label className="kicker" htmlFor="bm-ply">Board strength</label></div>
          <select id="bm-ply" className="sel" value={corr ? F.ply : ""} disabled={!corr} onChange={e => set({ ply: e.target.value as Filters["ply"] })} title={corr ? undefined : "Ply applies to corrugated boxes only"}>
            <option value="">{corr ? "Any ply" : "Not corrugated"}</option>
            {(["3", "5", "7"] as const).map(p => <option key={p} value={p}>{p} ply corrugated</option>)}
          </select>
        </div>
        <div className="area-more">
          <div>
            <div className="flab"><label className="kicker" htmlFor="bm-area">Deliver to</label></div>
            <select id="bm-area" className="sel" value={F.area} onChange={e => setArea(e.target.value as AreaId | "")}>
              <option value="">Anywhere in Bengaluru</option>
              {(Object.keys(DELIVERY) as AreaId[]).map(k => <option key={k} value={k}>{DELIVERY[k][0]}</option>)}
            </select>
          </div>
          <div className="morewrap" ref={moreRef}>
            <button type="button" className="btn morebtn" aria-expanded={more} aria-controls="bm-more" onClick={() => setMore(o => !o)}><SlidersIcon />More{extra > 0 && <span className="badge">{extra}</span>}</button>
            {more && (
              <div className="popover" id="bm-more" role="group" aria-label="More filters">
                <div className="sec-h" style={{ marginBottom: 0 }}><span className="kicker">Finishes</span><button className="linkbtn" type="button" onClick={() => setMore(false)}>Done</button></div>
                <div className="chips">{(Object.keys(FIN) as FinishId[]).map(f => <button key={f} type="button" className="chip" aria-pressed={F.fin.includes(f)} onClick={() => toggleFin(f)}>{FIN[f]}</button>)}</div>
                <div><span className="kicker">Only show</span>
                  <div style={{ marginTop: 6 }}>{(Object.keys(TOGGLE_LABELS) as (keyof Toggles)[]).map(k => (
                    <label key={k} className="check"><input type="checkbox" checked={F.tg[k]} onChange={e => set({ tg: { ...F.tg, [k]: e.target.checked } })} />{TOGGLE_LABELS[k]}</label>
                  ))}</div>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
      <p className="fnote">A stated minimum above your quantity hides a maker; an <span className="est" style={{ cursor: "default" }}>estimate</span> never does. Delivery area sets the distance and the nearest-first sort.</p>
    </section>
  );
}

const hideLabel = (why: HideReason, m: Maker, F: Filters) => {
  switch (why) {
    case "box": return `Doesn't list ${F.box ? TPLURAL[F.box] : "this box"}`;
    case "moq": { const v = F.box ? m.moq[F.box]?.v : undefined; return v ? `States a minimum of ${fmt(v)}` : "Stated minimum is higher"; }
    case "ply": return "No corrugated boxes";
    default: return `Not “${TOGGLE_LABELS[why.slice(3) as keyof Toggles].toLowerCase()}”`;
  }
};

function ActiveChips({ F, set }: { F: Filters; set: (p: Partial<Filters>) => void }) {
  const chips: [string, string, () => void][] = [];
  if (F.box) chips.push(["box", TNAME[F.box], () => set({ box: "" })]);
  if (+F.qty) chips.push(["qty", `${fmt(+F.qty)} pcs`, () => set({ qty: "" })]);
  if (F.print) chips.push(["print", `${PRINT[F.print]} print`, () => set({ print: "" })]);
  for (const f of F.fin) chips.push([`fin:${f}`, FIN[f], () => set({ fin: F.fin.filter(x => x !== f) })]);
  if (F.ply) chips.push(["ply", `${F.ply} ply`, () => set({ ply: "" })]);
  if (F.area) chips.push(["area", `To ${areaName(F.area)}`, () => set({ area: "" })]);
  for (const k of Object.keys(F.tg) as (keyof Toggles)[]) if (F.tg[k]) chips.push([`tg:${k}`, TOGGLE_LABELS[k], () => set({ tg: { ...F.tg, [k]: false } })]);
  return <div className="achips">{chips.map(([k, label, clear]) => <button key={k} className="achip" type="button" onClick={clear} aria-label={`Remove filter: ${label}`}>{label}<span className="x" aria-hidden="true">×</span></button>)}</div>;
}

function FitBadge({ r }: { r: Result }) {
  if (r.group === "confirmed") return <span className="fit yes"><CheckIcon />Confirmed fit</span>;
  return <span className="fit maybe"><span><b>Likely fit</b> · {r.missing.map(x => x.text).join("; ")}</span></span>;
}

function MakerCard({ r, F, onOpen, onWhatsApp }: { r: Result; F: Filters; onOpen: (id: number) => void; onWhatsApp: (id: number) => void }) {
  const m = r.m, pre = !F.box && Object.keys(m.moq).length > 1 && r.mo && Object.values(m.moq).some(x => x.v !== r.mo!.v) ? "from " : "";
  const phone = m.phones[0];
  const types = m.types.map(t => TNAME[t]);
  return (
    <article className={`card${r.group === "likely1" || r.group === "likely2" ? " likely" : ""}`}>
      <div>
        <Media m={m} />
        <div className="cbody">
          <button type="button" className="cname" onClick={() => onOpen(m.id)}>{m.name}</button>
          <div className="where"><span>{m.area}</span>{r.sc.d != null && <span className="km">· ~{r.sc.d < 10 ? r.sc.d.toFixed(1) : Math.round(r.sc.d)} km away</span>}</div>
          {(r.group !== "all" || m.quoted) && <div className="badges">{r.group !== "all" && <FitBadge r={r} />}{m.quoted && <span className="fit snap">Quoted through Snaplogo</span>}</div>}
          {(m.warns.length > 0 || m.chips.length > 0 || m.startup === "outline") && (
            <div className="tags">{m.warns.map(w => <WarnChip key={w.name} l={w} />)}<TermsChip m={m} />{m.chips.slice(0, 4).map(c => <ReviewChip key={c.name} l={c} />)}</div>
          )}
          {m.trust.length > 0 && <div className="tags"><Tags items={m.trust.slice(0, m.chips.length ? 4 : 6)} /></div>}
          <div className="metrics">
            <Metric k="Min. order">{moqValue(r.mo, pre)}</Metric>
            <Metric k="Lead time">{leadValue(m.lead)}</Metric>
            <Metric k="Google rating" plain>{ratingValue(m)}</Metric>
          </div>
          <p className="makes"><b>Makes:</b> <span>{types.slice(0, 5).join(", ")}{types.length > 5 ? ` +${types.length - 5}` : ""}</span></p>
          {m.about && <p className="sum">{m.about}</p>}
        </div>
      </div>
      <div className="cfoot">
        <button className="btn soft" type="button" onClick={() => onOpen(m.id)}>View profile</button>
        <button className="btn wa" type="button" onClick={() => onWhatsApp(m.id)} disabled={!m.whatsapp && !phone} title={!m.whatsapp ? "No mobile number listed; the message can still be copied" : undefined}><WaIcon />WhatsApp</button>
        {phone && <a className="btn call" href={telHref(phone)} aria-label={`Call ${m.name} on ${phone}`}><PhoneIcon /><span className="hide-sm">Call</span></a>}
      </div>
    </article>
  );
}

function ResultsList({ F, sort, setSort, set, quoteHref, onOpen, onWhatsApp }: {
  F: Filters; sort: SortKey; setSort: (s: SortKey) => void; set: (p: Partial<Filters>) => void; quoteHref: string; onOpen: (id: number) => void; onWhatsApp: (id: number) => void;
}) {
  const [showHidden, setShowHidden] = useState(false);
  const R = useMemo(() => compute(F), [F]);
  const list = useMemo(() => sortList(R.shown, sort), [R, sort]);
  const conf = list.filter(x => x.group === "confirmed"), likely = list.filter(x => x.group === "likely1" || x.group === "likely2");
  const grid = (arr: Result[]) => <div className="grid">{arr.map(r => <MakerCard key={r.m.id} r={r} F={F} onOpen={onOpen} onWhatsApp={onWhatsApp} />)}</div>;
  const grouped = R.fit && sort === "best";
  const sortOpts: [SortKey, string][] = [["best", "Best match"], ["near", "Nearest to delivery area"], ["rating", "Google rating"], ["moq", "Lowest minimum order"], ["lead", "Fastest lead time"]];
  return (
    <>
      <div className="rtool">
        <div>
          <div className="cnt"><h2>{list.length} manufacturer{list.length === 1 ? "" : "s"}</h2>{R.fit && <span>· <span className="c">{conf.length} confirmed fit</span>, {likely.length} likely</span>}</div>
          <p className="legend"><span className="e">~500 est.</span> marks a Snaplogo estimate where the maker hasn't published a figure.</p>
        </div>
        <div className="sortw"><label htmlFor="bm-sort">Sort by</label>
          <select id="bm-sort" className="sel" value={sort} onChange={e => setSort(e.target.value as SortKey)}>
            {sortOpts.map(([k, l]) => <option key={k} value={k} disabled={k === "near" && !F.area}>{l}{k === "near" && !F.area ? " (choose an area)" : ""}</option>)}
          </select>
        </div>
      </div>
      <div className="rchips">
        <ActiveChips F={F} set={set} />
        {R.hidden.length > 0 && <button type="button" className="hidtog" aria-expanded={showHidden} aria-controls="bm-hidden" onClick={() => setShowHidden(o => !o)}><ChevronIcon />{R.hidden.length} {R.hidden.length === 1 ? "manufacturer is" : "manufacturers are"} hidden by your filters</button>}
      </div>
      {showHidden && R.hidden.length > 0 && (
        <div className="hiddrawer" id="bm-hidden">
          <div className="h"><span>Why are these manufacturers hidden?</span><button className="linkbtn" type="button" onClick={() => set(emptyFilters())}>Show all {MAKERS.length}</button></div>
          <p className="note">Only something a maker has stated hides it: an unlisted box type, a stated minimum above your quantity, or no corrugated boxes when you pick a ply. Estimates never hide anyone.</p>
          <div className="hidlist">{R.hidden.map(({ m, why }) => <div key={m.id}><span>{m.name}</span><span>{hideLabel(why, m, F)}</span></div>)}</div>
        </div>
      )}
      {!list.length ? (
        <div className="empty"><span className="i"><SearchIcon /></span><h3>No manufacturer matches all your filters</h3><p>Try a higher quantity (many corrugated plants start at 500–1,000 pieces), another box type or fewer filters, or let us find makers for you.</p>
          <span className="row2" style={{ justifyContent: "center" }}><button className="btn" type="button" onClick={() => set(emptyFilters())}>Reset filters</button><a className="btn kraft" href={quoteHref}>Get 3 quotes</a></span></div>
      ) : grouped ? (
        <>
          {conf.length > 0 && <><div className="gsec"><h3>Confirmed fits</h3><p>Everything they have stated meets your filters.</p></div>{grid(conf)}</>}
          {likely.length > 0 && <><div className="gsec"><h3>Likely fits · ask them to confirm</h3><p>Each card says what they haven't stated.</p></div>{grid(likely)}</>}
        </>
      ) : grid(list)}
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

/** Editable WhatsApp enquiry pre-filled with the search, so the maker can quote from the first message. */
export function enquiryText(m: Maker, F: Filters, sizeIn?: [number, number, number]) {
  const r1 = (v: number) => Math.round(v * 10) / 10;
  const lines = [
    `Hi ${m.name} team, I found you on Snaplogo (Bengaluru box makers).`,
    "I'd like a quote for custom boxes:",
    `• Box type: ${F.box ? TNAME[F.box] : "custom box (please suggest)"}`,
    `• Quantity: ${+F.qty ? `${fmt(+F.qty)} pcs` : "to confirm"}`,
    `• Size (outside, L × W × H): ${sizeIn ? `${r1(sizeIn[0])} × ${r1(sizeIn[1])} × ${r1(sizeIn[2])} in` : "I'll share it"}`,
    `• Printing: ${F.print ? PRINT[F.print] : "please advise options"}`,
    ...(F.fin.length ? [`• Finishes: ${F.fin.map(f => FIN[f]).join(", ")}`] : []),
    ...(F.ply ? [`• Board: ${F.ply} ply`] : []),
    `• Deliver to: ${F.area ? areaName(F.area) : "Bengaluru"}`,
    "Please share your per-box rate, die charges if any, minimum order and current lead time.",
  ];
  return lines.join("\n");
}

function WhatsAppSheet({ m, F, sizeIn, onClose, toast }: { m: Maker; F: Filters; sizeIn: [number, number, number] | undefined; onClose: () => void; toast: (t: string) => void }) {
  const [text, setText] = useState(() => enquiryText(m, F, sizeIn));
  const href = m.whatsapp ? `https://wa.me/91${m.whatsapp}?text=${encodeURIComponent(text)}` : null;
  return (
    <>
      <div className="mhead wa">
        <div style={{ display: "flex", gap: 10, alignItems: "center", minWidth: 0 }}>
          <span className="wa-ic"><WaIcon /></span>
          <div style={{ minWidth: 0 }}><h2 id="bm-wa-title" style={{ fontSize: 15 }}>WhatsApp enquiry · {m.name}</h2><p className="note">{m.area}{m.whatsapp ? ` · +91 ${m.whatsapp.slice(0, 5)} ${m.whatsapp.slice(5)}` : ""}</p></div>
        </div>
        <button className="close" type="button" onClick={onClose} aria-label="Close"><CloseIcon /></button>
      </div>
      <div className="mbody">
        <div>
          <div className="sec-h"><label className="kicker" htmlFor="bm-wa-msg">Your message (edit before sending)</label><span className="note" style={{ color: "var(--ok-text)", fontWeight: 500 }}>Includes your search</span></div>
          <textarea id="bm-wa-msg" className="msg" value={text} onChange={e => setText(e.target.value)} />
        </div>
        <div className="hint"><InfoIcon /><span>Attach a reference photo or your exact size in mm once WhatsApp opens; makers quote fastest with both. {href ? "The number is from their website or Google listing and may not be on WhatsApp." : "No mobile number is listed for them, so copy the message and use their website or call."}</span></div>
        <div className="row2">
          <button className="btn" type="button" onClick={() => copyText(text, ok => toast(ok ? "Message copied" : "Select the text to copy it"))}><CopyIcon />Copy message</button>
          {href && <a className="btn wa" href={href} target="_blank" rel="noopener noreferrer">Open WhatsApp<ArrowIcon /></a>}
        </div>
        <p className="note">You deal with the manufacturer directly. Please mention Snaplogo; we take no commission.</p>
      </div>
    </>
  );
}

function ShareSheet({ link, onClose, toast }: { link: string; onClose: () => void; toast: (t: string) => void }) {
  return (
    <>
      <div className="mhead"><h2 id="bm-share-title">Share this search</h2><button className="close" type="button" onClick={onClose} aria-label="Close"><CloseIcon /></button></div>
      <div className="mbody">
        <p className="note">Anyone who opens this link sees the same filters.</p>
        <div className="sharebox"><input readOnly value={link} aria-label="Link to this search" onFocus={e => e.currentTarget.select()} /><button className="btn kraft" type="button" onClick={() => copyText(link, ok => toast(ok ? "Link copied" : "Press Ctrl+C to copy the link"))}>Copy link</button></div>
      </div>
    </>
  );
}
