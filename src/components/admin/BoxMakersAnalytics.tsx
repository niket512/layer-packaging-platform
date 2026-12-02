import { useEffect, useMemo, useState, type ReactNode } from "react";
import { supabase } from "@/integrations/supabase/client";
import { inAdminDateRange, type AdminDateRange } from "@/lib/admin-date-range";
import { matchesAdminSource } from "@/lib/admin-source-filter";
import type { LpVisit } from "@/lib/lp-report";
import { BM_FUNNEL, bmReport, bmSeconds, bmVisitStory } from "@/lib/bm-report";
import { MAKERS, TNAME, DELIVERY, PRINT, FIN, TOGGLE_LABELS, type BoxTypeId, type AreaId, type PrintId, type FinishId, type Toggles } from "@/components/lp/box-makers/makers";

const pct = (n: number, d: number) => (d ? `${Math.round((n / d) * 100)}%` : "–");
const top = (m: Record<string, number>, n = 12) => Object.entries(m).sort((a, b) => b[1] - a[1]).slice(0, n);
const mins = (s: number | null) => (s == null ? "–" : s < 60 ? `${s}s` : `${Math.floor(s / 60)}m ${s % 60}s`);
const when = (v: string) => new Date(v).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" });
const NAMES = new Map(MAKERS.map(m => [m.id, m.name.replace(/\s*\(.*\)$/, "")]));
const makerName = (id: number) => NAMES.get(id) ?? `Maker ${id}`;
/* Readable labels for recorded filter values. */
const LABEL: Record<string, (v: string) => string> = {
  box: v => TNAME[v as BoxTypeId] ?? v, print: v => (v === "any" ? "Any printing" : PRINT[v as PrintId] ?? v), area: v => (v === "any" ? "Anywhere" : DELIVERY[v as AreaId]?.[0] ?? v),
  finish: v => FIN[v as FinishId] ?? v, only_show: v => TOGGLE_LABELS[v as keyof Toggles] ?? v, qty: v => (v === "any" ? "Any quantity" : `${Number(v).toLocaleString("en-IN")} pcs`),
  ply: v => (v === "any" ? "Any ply" : `${v} ply`), sort: v => ({ best: "Best match", near: "Nearest first", rating: "Google rating", moq: "Lowest minimum", lead: "Fastest lead time" }[v] ?? v),
};
const TAP: Record<string, string> = {
  share: "Share search", get_quotes: "Get 3 quotes", how_we_rank: "How we rank", hidden_list_open: "Opened the hidden-makers list", hidden_list_close: "Closed the hidden-makers list",
  reset_filters: "Reset filters (no results)", clear_filters: "Cleared all filters", whatsapp_copy: "Copied the WhatsApp message", website: "Maker website", google_maps: "Google Maps", google_reviews: "Read reviews on Google",
  opened_with_search: "Arrived from a shared search",
};

function Card({ title, children, note }: { title: string; children: ReactNode; note?: string }) {
  return <section className="rounded-lg border border-border p-4"><h3 className="text-sm font-semibold">{title}</h3>{note && <p className="mt-0.5 text-xs text-muted-foreground">{note}</p>}<div className="mt-3">{children}</div></section>;
}
function Bars({ rows, total, label = k => k }: { rows: [string, number][]; total: number; label?: (k: string) => string }) {
  if (!rows.length) return <p className="text-sm text-muted-foreground">Nothing recorded yet.</p>;
  const max = Math.max(...rows.map(r => r[1]));
  return <ul className="space-y-2">{rows.map(([k, n]) => (
    <li key={k}><div className="flex justify-between gap-3 text-sm"><span className="min-w-0 break-words">{label(k)}</span><span className="shrink-0 font-semibold tabular-nums">{n} <span className="font-normal text-muted-foreground">{pct(n, total)}</span></span></div>
      <div className="mt-1 h-1.5 rounded-full bg-muted"><div className="h-1.5 rounded-full bg-primary" style={{ width: `${Math.max(3, (n / max) * 100)}%` }} /></div></li>
  ))}</ul>;
}
const Kpi = ({ label, value, sub }: { label: string; value: ReactNode; sub?: string }) => (
  <div className="rounded-lg border border-border p-4"><p className="text-xs text-muted-foreground">{label}</p><p className="mt-1 text-2xl font-semibold tabular-nums">{value}</p>{sub && <p className="text-xs text-muted-foreground">{sub}</p>}</div>
);

/** Admin dashboard for /lp/box-makers browsing: funnel, filters people use, makers they open and contact, and recent visits. */
export function BoxMakersAnalytics({ dateRange, sourceFilter }: { dateRange: AdminDateRange; sourceFilter: string }) {
  const [rows, setRows] = useState<LpVisit[]>([]);
  const [device, setDevice] = useState("all");
  const [state, setState] = useState<"loading" | "ok" | "error">("loading");
  useEffect(() => {
    let live = true;
    const load = async () => {
      const all: LpVisit[] = [];
      for (let offset = 0; ; offset += 500) {
        const r = await supabase.from("visitor_behaviour").select("id,created_at,device,source,landing_version,internal,steps,lp_events,perf").eq("landing_version", "bm").eq("internal", false).order("created_at", { ascending: false }).range(offset, offset + 499);
        if (r.error) { if (live) setState("error"); return; }
        all.push(...(r.data as unknown as LpVisit[]));
        if (r.data.length < 500) break;
      }
      if (live) { setRows(all); setState("ok"); }
    };
    void load();
    const t = window.setInterval(() => void load(), 30000);
    return () => { live = false; window.clearInterval(t); };
  }, []);
  const visits = useMemo(() => rows.filter(v => inAdminDateRange(v.created_at, dateRange) && matchesAdminSource(v.source, sourceFilter) && (device === "all" || v.device === device)), [rows, dateRange, sourceFilter, device]);
  const r = useMemo(() => bmReport(visits), [visits]);
  const makerRows = Object.entries(r.makers).map(([id, t]) => ({ id: +id, ...t })).sort((a, b) => b.waSend + b.call - (a.waSend + a.call) || b.profile - a.profile).slice(0, 20);

  return <div className="space-y-4">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <p className="text-sm text-muted-foreground">/lp/box-makers · test visits left out · each visit counted once per row</p>
      <div className="flex gap-1" role="group" aria-label="Device">{["all", "mobile", "desktop"].map(d => <button key={d} type="button" onClick={() => setDevice(d)} className={`min-h-9 rounded-md border px-3 text-sm ${device === d ? "border-primary bg-accent text-primary" : "border-border"}`}>{d === "all" ? "All devices" : d[0]!.toUpperCase() + d.slice(1)}</button>)}</div>
    </div>
    {state === "error" && <p role="alert" className="text-sm text-destructive">Couldn’t load box-maker visits.</p>}
    {state === "loading" && <p role="status" className="text-sm text-muted-foreground">Loading box-maker visits…</p>}
    {state === "ok" && !visits.length && <p className="rounded-lg border border-dashed border-border p-6 text-sm text-muted-foreground">No visits to /lp/box-makers in this range yet. Visits appear here a few seconds after someone browses the page.</p>}
    {state === "ok" && visits.length > 0 && <>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Kpi label="Visits" value={r.visits} sub={`${r.devices["mobile"] ?? 0} mobile · ${r.devices["desktop"] ?? 0} desktop`} />
        <Kpi label="Median time on page" value={mins(r.medianSeconds)} />
        <Kpi label="Contacted a maker" value={r.funnel.contacted} sub={`${pct(r.funnel.contacted, r.visits)} of visits · WhatsApp or call`} />
        <Kpi label="Asked for 3 quotes" value={r.funnel.quotes} sub={`${pct(r.funnel.quotes, r.visits)} of visits`} />
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card title="Funnel" note="Share of visits that reached each step">
          <ol className="space-y-2">{BM_FUNNEL.map(([k, label]) => { const n = r.funnel[k]; return <li key={k}><div className="flex justify-between text-sm"><span>{label}</span><span className="font-semibold tabular-nums">{n} <span className="font-normal text-muted-foreground">{pct(n, r.visits)}</span></span></div><div className="mt-1 h-2 rounded-full bg-muted"><div className="h-2 rounded-full bg-primary" style={{ width: `${r.visits ? Math.max(2, (n / r.visits) * 100) : 0}%` }} /></div></li>; })}</ol>
        </Card>
        <Card title="Box types chosen" note="Visits that picked each box type"><Bars rows={top(r.filters["box"]!)} total={r.visits} label={LABEL["box"]} /></Card>
      </div>

      <Card title="Makers people opened and contacted" note="Visits per maker · sorted by WhatsApp and calls">
        {makerRows.length ? <div className="overflow-x-auto"><table className="w-full min-w-[560px] text-sm">
          <thead><tr className="text-left text-xs text-muted-foreground"><th className="py-1 font-medium">Maker</th><th className="font-medium">Profile opened</th><th className="font-medium">WhatsApp started</th><th className="font-medium">WhatsApp opened</th><th className="font-medium">Called</th><th className="font-medium">Website / Maps</th></tr></thead>
          <tbody>{makerRows.map(m => <tr key={m.id} className="border-t border-border"><td className="py-1.5 pr-2"><a className="hover:underline" href={`/lp/box-makers#maker-${m.id}`} target="_blank" rel="noreferrer">{makerName(m.id)}</a></td><td className="tabular-nums">{m.profile}</td><td className="tabular-nums">{m.waOpen}</td><td className="tabular-nums font-semibold">{m.waSend}</td><td className="tabular-nums font-semibold">{m.call}</td><td className="tabular-nums">{m.links}</td></tr>)}</tbody>
        </table></div> : <p className="text-sm text-muted-foreground">No maker opened yet.</p>}
      </Card>

      <div className="grid gap-4 md:grid-cols-3">
        <Card title="Quantities"><Bars rows={top(r.filters["qty"]!)} total={r.visits} label={LABEL["qty"]} /></Card>
        <Card title="Printing"><Bars rows={top(r.filters["print"]!)} total={r.visits} label={LABEL["print"]} /></Card>
        <Card title="Distance from"><Bars rows={top(r.filters["area"]!)} total={r.visits} label={LABEL["area"]} /></Card>
        <Card title="Finishes and “only show”"><Bars rows={top({ ...Object.fromEntries(Object.entries(r.filters["finish"]!).map(([k, v]) => [`f:${k}`, v])), ...Object.fromEntries(Object.entries(r.filters["only_show"]!).map(([k, v]) => [`o:${k}`, v])) })} total={r.visits} label={k => (k.startsWith("f:") ? LABEL["finish"]!(k.slice(2)) : LABEL["only_show"]!(k.slice(2)))} /></Card>
        <Card title="Sort and board"><Bars rows={top({ ...Object.fromEntries(Object.entries(r.filters["sort"]!).map(([k, v]) => [`s:${k}`, v])), ...Object.fromEntries(Object.entries(r.filters["ply"]!).map(([k, v]) => [`p:${k}`, v])) })} total={r.visits} label={k => (k.startsWith("s:") ? `Sort: ${LABEL["sort"]!(k.slice(2))}` : LABEL["ply"]!(k.slice(2)))} /></Card>
        <Card title="Other taps"><Bars rows={top(r.taps)} total={r.visits} label={k => TAP[k] ?? k.replace(/_/g, " ")} /></Card>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <Card title="How far visits scrolled"><Bars rows={Object.entries(r.scroll).map(([k, v]) => [`${k}% of page`, v] as [string, number])} total={r.visits} /></Card>
        <Card title="Where visits came from"><Bars rows={top(r.sources)} total={r.visits} label={k => k.replace(/_/g, " ")} /></Card>
        <Card title="Health">
          <dl className="grid grid-cols-2 gap-2 text-sm">
            <div><dt className="text-xs text-muted-foreground">Visits with a page crash</dt><dd className="font-semibold">{r.crashVisits}</dd></div>
            <div><dt className="text-xs text-muted-foreground">Main content shown (p75)</dt><dd className="font-semibold">{r.lcpP75 ? `${(r.lcpP75 / 1000).toFixed(1)}s` : "–"}</dd></div>
          </dl>
        </Card>
      </div>

      <Card title="Recent visits" note="Latest 25 · what each visit did, in order">
        <ul className="divide-y divide-border">{visits.slice(0, 25).map(v => { const story = bmVisitStory(v, makerName, a => TAP[a] ?? a.replace(/_/g, " ")); return (
          <li key={v.id} className="py-2.5 text-sm">
            <div className="flex flex-wrap gap-x-3 text-xs text-muted-foreground"><span>{when(v.created_at)}</span><span>{v.device}</span><span>{v.source.replace(/_/g, " ")}</span><span>{mins(bmSeconds(v) || null)}</span></div>
            <p className="mt-1 break-words">{story.length ? story.slice(0, 14).join(" → ") + (story.length > 14 ? ` → …${story.length - 14} more` : "") : <span className="text-muted-foreground">Looked without tapping anything</span>}</p>
          </li>); })}</ul>
      </Card>
    </>}
  </div>;
}
