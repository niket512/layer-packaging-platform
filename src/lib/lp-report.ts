/** Aggregates landing-page (/lp/*) visits for Admin Chats. Each visit counts once per funnel step. */
export type LpEvent = { name: string; t: number; v: string } & Record<string, unknown>;
export type LpVisit = { id: string; created_at: string; device: string; source: string; landing_version: string | null; internal: boolean; steps: Record<string, number>; lp_events: LpEvent[]; perf: Record<string, number> | null };

export const LP_FUNNEL = [
  ["opened", "Opened the page"],
  ["interacted", "Tapped or scrolled"],
  ["started", "Picked a box or started typing"],
  ["phone", "Reached WhatsApp number"],
  ["attempted", "Pressed submit"],
  ["saved", "Enquiry saved"],
] as const;
type Step = (typeof LP_FUNNEL)[number][0];

export function lpVisitSteps(v: LpVisit): Set<Step> {
  const names = new Set(v.lp_events.map(e => e.name));
  const s = new Set<Step>();
  if (names.has("page_view") || v.steps["page_opened"]) s.add("opened");
  if (names.has("first_interaction") || names.has("scroll_depth")) s.add("interacted");
  if (names.has("box_selected") || names.has("field_focus")) s.add("started");
  if (v.lp_events.some(e => (e.name === "step_viewed" && e["step"] === "phone") || (e.name === "field_focus" && e["field"] === "phone"))) s.add("phone");
  if (names.has("submit_attempt")) s.add("attempted");
  if (names.has("submit_success") || v.steps["request_saved"]) s.add("saved");
  return s;
}

const p75 = (xs: number[]) => { if (!xs.length) return null; const a = [...xs].sort((x, y) => x - y); return a[Math.min(a.length - 1, Math.ceil(a.length * 0.75) - 1)]!; };
const bump = (m: Record<string, number>, k: string) => { m[k] = (m[k] ?? 0) + 1; };

export function lpReport(visits: LpVisit[]) {
  const funnel = Object.fromEntries(LP_FUNNEL.map(([k]) => [k, 0])) as Record<Step, number>;
  const scroll: Record<string, number> = { "25": 0, "50": 0, "75": 0, "100": 0 };
  const sections: Record<string, number> = {}, clicks: Record<string, number> = {}, fieldErrors: Record<string, number> = {};
  let submitFails = 0, crashVisits = 0;
  const lcp: number[] = [], fcp: number[] = [], cls: number[] = [];
  for (const v of visits) {
    lpVisitSteps(v).forEach(s => funnel[s]++);
    const once = (bucket: Record<string, number>, keys: Iterable<string>) => new Set(keys).forEach(k => bump(bucket, k));
    once(scroll, v.lp_events.filter(e => e.name === "scroll_depth").map(e => String(e["percent"])));
    once(sections, v.lp_events.filter(e => e.name === "section_viewed").map(e => String(e["section"])));
    once(clicks, v.lp_events.filter(e => ["cta_click", "whatsapp_click", "call_click"].includes(e.name)).map(e => `${e.name === "cta_click" ? "" : e.name.replace("_click", "") + ": "}${String(e["location"] ?? e["action"] ?? "other")}`));
    once(fieldErrors, v.lp_events.filter(e => e.name === "field_error").map(e => `${String(e["field"])} (${String(e["message"])})`));
    if (v.lp_events.some(e => e.name === "submit_fail")) submitFails++;
    if (v.lp_events.some(e => e.name === "page_error")) crashVisits++;
    if (v.perf?.["lcp"]) lcp.push(v.perf["lcp"]);
    if (v.perf?.["fcp"]) fcp.push(v.perf["fcp"]);
    if (typeof v.perf?.["cls"] === "number") cls.push(v.perf["cls"]);
  }
  return { visits: visits.length, funnel, scroll, sections, clicks, fieldErrors, submitFails, crashVisits, speed: { lcp: p75(lcp), fcp: p75(fcp), cls: p75(cls) } };
}
