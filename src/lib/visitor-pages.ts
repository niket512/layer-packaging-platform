import type { VisitorReportRow } from "./visitor-metrics";

export type VisitorPageMetadata = {
  id: string;
  landing_version: string | null;
  internal: boolean;
  lp_events: { name: string; t: number; page?: unknown }[];
};

export type VisitorPageReportRow = {
  path: string;
  visitIds: string[];
  landingIds: string[];
  savedIds: string[];
};

type PageEvent = { path: string; at: number };
const lpPaths = new Set(["/lp/a", "/lp/b", "/lp/thanks"]);
const validPath = (path: unknown): path is string => typeof path === "string" && path.startsWith("/") && path.length <= 200;

/** Counts each visit once per opened page; landing is the earliest recorded page event. */
export function visitorPageReport(rows: VisitorReportRow[], metadata: VisitorPageMetadata[]) {
  const lpById = new Map(metadata.map(row => [row.id, row]));
  const pages = new Map<string, { visits: Set<string>; landings: Set<string>; saved: Set<string> }>();
  let withoutPageHistory = 0;
  let withoutLandingHistory = 0;

  for (const row of rows) {
    const lp = lpById.get(row.id);
    if (lp?.internal) continue;
    const events: PageEvent[] = (row.journey ?? [])
      .filter(event => event.kind === "page" && validPath(event.path))
      .map(event => ({ path: event.path, at: event.at }));
    const opened = new Set(events.map(event => event.path));
    Object.keys(row.scroll_depth).filter(validPath).forEach(path => opened.add(path));

    if (lp) {
      for (const event of lp.lp_events) {
        if (event.name === "page_view" && lpPaths.has(String(event.page))) {
          const path = String(event.page);
          events.push({ path, at: event.t });
          opened.add(path);
        }
      }
      const fallback = lp.landing_version === "a" || lp.landing_version === "b" ? `/lp/${lp.landing_version}` : null;
      if (fallback && ![...opened].some(path => path.startsWith("/lp/"))) {
        opened.add(fallback);
        events.push({ path: fallback, at: new Date(row.created_at).getTime() });
      }
    }

    if (!opened.size) withoutPageHistory++;
    const landing = events.sort((a, b) => a.at - b.at)[0]?.path;
    if (!landing) withoutLandingHistory++;
    for (const path of opened) {
      const page = pages.get(path) ?? { visits: new Set<string>(), landings: new Set<string>(), saved: new Set<string>() };
      page.visits.add(row.id);
      if (landing === path) page.landings.add(row.id);
      if (row.steps.request_saved !== undefined) page.saved.add(row.id);
      pages.set(path, page);
    }
  }

  const report: VisitorPageReportRow[] = [...pages.entries()]
    .map(([path, page]) => ({ path, visitIds: [...page.visits], landingIds: [...page.landings], savedIds: [...page.saved] }))
    .sort((a, b) => b.visitIds.length - a.visitIds.length || a.path.localeCompare(b.path));
  return { pages: report, withoutPageHistory, withoutLandingHistory };
}
