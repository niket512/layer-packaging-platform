/** Aggregates /lp/box-makers browsing (visitor_behaviour rows with landing_version "bm") for the Admin Chats "Box makers" tab. */
import type { LpEvent, LpVisit } from "./lp-report";

export const BM_FUNNEL = [
  ["opened", "Opened the page"],
  ["interacted", "Tapped or scrolled"],
  ["filtered", "Used a filter"],
  ["profile", "Opened a maker's profile"],
  ["wa_open", "Started a WhatsApp enquiry"],
  ["contacted", "Opened WhatsApp or called a maker"],
  ["quotes", "Asked Snaplogo for 3 quotes"],
] as const;
export type BmStep = (typeof BM_FUNNEL)[number][0];

const act = (e: LpEvent) => String(e["action"] ?? "");
const isFilter = (e: LpEvent) => e.name === "box_selected" || (e.name === "cta_click" && ["filter", "clear_filters", "sort"].includes(act(e)));

export function bmVisitSteps(v: LpVisit): Set<BmStep> {
  const ev = v.lp_events, s = new Set<BmStep>();
  if (ev.some(e => e.name === "page_view") || v.steps["page_opened"]) s.add("opened");
  if (ev.some(e => e.name === "first_interaction" || e.name === "scroll_depth")) s.add("interacted");
  if (ev.some(isFilter)) s.add("filtered");
  if (ev.some(e => act(e) === "profile_open")) s.add("profile");
  if (ev.some(e => act(e) === "whatsapp_open")) s.add("wa_open");
  if (ev.some(e => e.name === "whatsapp_click" || e.name === "call_click")) s.add("contacted");
  if (ev.some(e => act(e) === "get_quotes")) s.add("quotes");
  return s;
}

/** Seconds on the page: the longest of the leave time and the last heartbeat. */
export const bmSeconds = (v: LpVisit) => Math.max(0, ...v.lp_events.filter(e => e.name === "page_hidden" || e.name === "heartbeat").map(e => Number(e["time_on_page"] ?? e["seconds"] ?? 0)));

export type MakerTally = { profile: number; waOpen: number; waSend: number; call: number; links: number };
const bump = (m: Record<string, number>, k: string) => { m[k] = (m[k] ?? 0) + 1; };
const median = (xs: number[]) => { if (!xs.length) return null; const a = [...xs].sort((x, y) => x - y), m = a.length >> 1; return a.length % 2 ? a[m]! : Math.round((a[m - 1]! + a[m]!) / 2); };
const p75 = (xs: number[]) => { if (!xs.length) return null; const a = [...xs].sort((x, y) => x - y); return a[Math.min(a.length - 1, Math.ceil(a.length * 0.75) - 1)]!; };

/** Every count is visits, not taps: a visit that chose mailers three times counts once for mailers. */
export function bmReport(visits: LpVisit[]) {
  const funnel = Object.fromEntries(BM_FUNNEL.map(([k]) => [k, 0])) as Record<BmStep, number>;
  const devices: Record<string, number> = {}, sources: Record<string, number> = {}, scroll: Record<string, number> = { "25": 0, "50": 0, "75": 0, "100": 0 };
  const filters: Record<string, Record<string, number>> = { box: {}, qty: {}, print: {}, ply: {}, finish: {}, only_show: {}, area: {}, sort: {} };
  const taps: Record<string, number> = {}, makers: Record<number, MakerTally> = {};
  const seconds: number[] = [], lcp: number[] = [];
  let crashVisits = 0;
  for (const v of visits) {
    bmVisitSteps(v).forEach(s => funnel[s]++);
    bump(devices, v.device); bump(sources, v.source);
    const once = (bucket: Record<string, number>, keys: Iterable<string>) => new Set(keys).forEach(k => bump(bucket, k));
    once(scroll, v.lp_events.filter(e => e.name === "scroll_depth").map(e => String(e["percent"])));
    once(filters["box"]!, v.lp_events.filter(e => e.name === "box_selected").map(e => String(e["box"])));
    for (const f of ["qty", "print", "ply", "finish", "only_show", "area"]) once(filters[f]!, v.lp_events.filter(e => act(e) === "filter" && e["filter"] === f).map(e => String(e["value"])));
    once(filters["sort"]!, v.lp_events.filter(e => act(e) === "sort").map(e => String(e["value"])));
    once(taps, v.lp_events.filter(e => e.name === "cta_click" && !["filter", "sort", "profile_open", "whatsapp_open"].includes(act(e))).map(act));
    const seen: Record<number, Set<keyof MakerTally>> = {};
    for (const e of v.lp_events) {
      const id = Number(e["maker"]);
      if (!id) continue;
      const k: keyof MakerTally | null = act(e) === "profile_open" ? "profile" : act(e) === "whatsapp_open" ? "waOpen" : e.name === "whatsapp_click" ? "waSend" : e.name === "call_click" ? "call" : ["website", "google_maps", "google_reviews"].includes(act(e)) ? "links" : null;
      if (k) (seen[id] ??= new Set()).add(k);
    }
    for (const [id, ks] of Object.entries(seen)) { const t = (makers[+id] ??= { profile: 0, waOpen: 0, waSend: 0, call: 0, links: 0 }); ks.forEach(k => t[k]++); }
    if (v.lp_events.some(e => e.name === "page_error")) crashVisits++;
    const s = bmSeconds(v); if (s > 0) seconds.push(s);
    if (v.perf?.["lcp"]) lcp.push(v.perf["lcp"]);
  }
  return { visits: visits.length, funnel, devices, sources, scroll, filters, taps, makers, crashVisits, medianSeconds: median(seconds), lcpP75: p75(lcp) };
}

/** One line per visit for the recent-visits list, in the order things happened. */
export function bmVisitStory(v: LpVisit, makerName: (id: number) => string, tapName: (action: string) => string = a => a.replace(/_/g, " ")): string[] {
  const out: string[] = [];
  for (const e of v.lp_events) {
    const a = act(e), who = e["maker"] ? makerName(Number(e["maker"])) : "";
    if (e.name === "box_selected") out.push(`Chose ${String(e["box"]).replace(/_/g, " ")}`);
    else if (a === "filter") out.push(`${String(e["filter"]).replace(/_/g, " ")}: ${String(e["value"]).replace(/_/g, " ")}`);
    else if (a === "sort") out.push(`Sorted by ${String(e["value"])}`);
    else if (a === "profile_open") out.push(`Opened ${who}`);
    else if (a === "whatsapp_open") out.push(`Started WhatsApp to ${who}`);
    else if (e.name === "whatsapp_click") out.push(`Opened WhatsApp to ${who}`);
    else if (e.name === "call_click") out.push(`Called ${who}`);
    else if (e.name === "cta_click" && a) out.push(`${tapName(a)}${who ? ` (${who})` : ""}`);
  }
  return out.filter((x, i) => x !== out[i - 1]);
}
