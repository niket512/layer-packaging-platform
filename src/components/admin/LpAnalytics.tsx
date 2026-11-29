import { useEffect, useState } from "react";
import { supabase } from "@/integrations/supabase/client";
import { inAdminDateRange, type AdminDateRange } from "@/lib/admin-date-range";
import { matchesAdminSource } from "@/lib/admin-source-filter";
import { LP_FUNNEL, lpReport, type LpVisit } from "@/lib/lp-report";

const pct = (n: number, d: number) => (d ? `${Math.round((n / d) * 100)}%` : "–");
const top = (m: Record<string, number>, n = 12) => Object.entries(m).sort((a, b) => b[1] - a[1]).slice(0, n);

export function LpAnalytics({ dateRange, sourceFilter }: { dateRange: AdminDateRange; sourceFilter: string }) {
  const [rows, setRows] = useState<LpVisit[]>([]);
  const [device, setDevice] = useState("all");
  const [state, setState] = useState<"loading" | "ok" | "error">("loading");
  useEffect(() => {
    let live = true;
    const load = async () => {
      const all: LpVisit[] = [];
      for (let offset = 0; ; offset += 500) {
        const r = await supabase.from("visitor_behaviour").select("id,created_at,device,source,landing_version,internal,steps,lp_events,perf").not("landing_version", "is", null).eq("internal", false).order("created_at", { ascending: false }).range(offset, offset + 499);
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
  const filtered = rows.filter(v => inAdminDateRange(v.created_at, dateRange) && matchesAdminSource(v.source, sourceFilter) && (device === "all" || v.device === device));
  const reports = (["a", "b"] as const).map(ver => ({ ver, r: lpReport(filtered.filter(v => v.landing_version === ver)) }));
  const Card = ({ title, children }: { title: string; children: React.ReactNode }) => <section className="rounded-lg border border-border p-4"><h3 className="mb-3 text-sm font-semibold">{title}</h3>{children}</section>;
  const Table = ({ pick }: { pick: (r: ReturnType<typeof lpReport>) => Record<string, number> }) => {
    const keys = top({ ...pick(reports[0]!.r), ...Object.fromEntries(Object.entries(pick(reports[1]!.r)).map(([k, v]) => [k, v + (pick(reports[0]!.r)[k] ?? 0)])) });
    if (!keys.length) return <p className="text-sm text-muted-foreground">Nothing recorded yet.</p>;
    return <table className="w-full text-sm"><thead><tr className="text-left text-xs text-muted-foreground"><th className="py-1 font-medium">Item</th><th className="font-medium">A</th><th className="font-medium">B</th></tr></thead><tbody>{keys.map(([k]) => <tr key={k} className="border-t border-border"><td className="break-all py-1.5 pr-2">{k.replace(/_/g, " ")}</td><td>{pick(reports[0]!.r)[k] ?? 0}</td><td>{pick(reports[1]!.r)[k] ?? 0}</td></tr>)}</tbody></table>;
  };
  return <div className="space-y-4">
    <div className="flex flex-wrap items-center justify-between gap-3"><p className="text-sm text-muted-foreground">Landing pages /lp/a and /lp/b · test visits left out · each visit counted once per row</p>
      <div className="flex gap-1" role="group" aria-label="Device">{["all", "mobile", "desktop"].map(d => <button key={d} type="button" onClick={() => setDevice(d)} className={`min-h-9 rounded-md border px-3 text-sm ${device === d ? "border-primary bg-accent text-primary" : "border-border"}`}>{d === "all" ? "All devices" : d[0]!.toUpperCase() + d.slice(1)}</button>)}</div></div>
    {state === "error" && <p role="alert" className="text-sm text-destructive">Couldn’t load landing-page visits.</p>}
    {state === "loading" && <p role="status" className="text-sm text-muted-foreground">Loading landing-page visits…</p>}
    {state === "ok" && <>
      <div className="grid gap-4 md:grid-cols-2">{reports.map(({ ver, r }) => <Card key={ver} title={`Version ${ver.toUpperCase()} funnel · ${r.visits} visits`}>
        <ol className="space-y-2">{LP_FUNNEL.map(([k, label]) => { const n = r.funnel[k]; return <li key={k}><div className="flex justify-between text-sm"><span>{label}</span><span className="font-semibold">{n} <span className="font-normal text-muted-foreground">{pct(n, r.visits)}</span></span></div><div className="mt-1 h-2 rounded bg-muted"><div className="h-2 rounded bg-primary" style={{ width: pct(n, r.visits) === "–" ? "0" : pct(n, r.visits) }} /></div></li>; })}</ol>
        <dl className="mt-4 grid grid-cols-2 gap-2 text-sm sm:grid-cols-3">
          <div><dt className="text-xs text-muted-foreground">Failed saves</dt><dd className="font-semibold">{r.submitFails}</dd></div>
          <div><dt className="text-xs text-muted-foreground">Visits with a page crash</dt><dd className="font-semibold">{r.crashVisits}</dd></div>
          <div><dt className="text-xs text-muted-foreground">Main content shown (p75)</dt><dd className="font-semibold">{r.speed.lcp ? `${(r.speed.lcp / 1000).toFixed(1)}s` : "–"}</dd></div>
          <div><dt className="text-xs text-muted-foreground">First paint (p75)</dt><dd className="font-semibold">{r.speed.fcp ? `${(r.speed.fcp / 1000).toFixed(1)}s` : "–"}</dd></div>
          <div><dt className="text-xs text-muted-foreground">Layout jumps (p75)</dt><dd className="font-semibold">{r.speed.cls ?? "–"}</dd></div>
        </dl>
      </Card>)}</div>
      <div className="grid gap-4 md:grid-cols-2">
        <Card title="How far visits scrolled"><Table pick={r => Object.fromEntries(Object.entries(r.scroll).map(([k, v]) => [`${k}% of page`, v]))} /></Card>
        <Card title="Sections seen"><Table pick={r => r.sections} /></Card>
        <Card title="Taps and clicks"><Table pick={r => r.clicks} /></Card>
        <Card title="Form errors (field and reason)"><Table pick={r => r.fieldErrors} /></Card>
      </div>
    </>}
  </div>;
}
