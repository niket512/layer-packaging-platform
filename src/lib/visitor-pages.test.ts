import { describe, expect, it } from "vitest";
import { visitorPageReport, type VisitorPageMetadata } from "./visitor-pages";
import type { VisitorReportRow } from "./visitor-metrics";

const row = (id: string, overrides: Partial<VisitorReportRow> = {}): VisitorReportRow => ({
  id,
  created_at: "2026-11-29T10:00:00Z",
  updated_at: "2026-11-29T10:00:00Z",
  device: "mobile",
  source: "paid_search",
  steps: {},
  scroll_depth: {},
  viewed: 0,
  opened: 0,
  selected: 0,
  journey: [],
  ...overrides,
});
const lp = (id: string, overrides: Partial<VisitorPageMetadata> = {}): VisitorPageMetadata => ({ id, landing_version: "a", internal: false, lp_events: [], ...overrides });

describe("visitor page report", () => {
  it("counts a visit once per page and uses the earliest page as its landing", () => {
    const result = visitorPageReport([
      row("one", {
        steps: { request_saved: 4 },
        scroll_depth: { "/designs": 50 },
        journey: [
          { kind: "page", path: "/designs", at: 2 },
          { kind: "page", path: "/", at: 1 },
          { kind: "page", path: "/designs", at: 3 },
        ],
      }),
      row("two", { journey: [{ kind: "page", path: "/", at: 1 }] }),
    ], []);

    expect(result.pages).toEqual([
      { path: "/", visitIds: ["one", "two"], landingIds: ["one", "two"], savedIds: ["one"] },
      { path: "/designs", visitIds: ["one"], landingIds: [], savedIds: ["one"] },
    ]);
    expect(result.withoutPageHistory).toBe(0);
    expect(result.withoutLandingHistory).toBe(0);
  });

  it("includes LP and confirmation openings and excludes internal LP visits", () => {
    const result = visitorPageReport([
      row("ad", { created_at: "2026-11-29T10:00:00Z" }),
      row("internal"),
    ], [
      lp("ad", { lp_events: [
        { name: "page_view", page: "/lp/a", t: 100 },
        { name: "page_view", page: "/lp/thanks", t: 200 },
      ] }),
      lp("internal", { internal: true }),
    ]);

    expect(result.pages).toEqual([
      { path: "/lp/a", visitIds: ["ad"], landingIds: ["ad"], savedIds: [] },
      { path: "/lp/thanks", visitIds: ["ad"], landingIds: [], savedIds: [] },
    ]);
  });

  it("uses the LP version for older visits and leaves unknown landing history uncounted", () => {
    const result = visitorPageReport([
      row("old-lp"),
      row("scroll-only", { scroll_depth: { "/designs": 25 } }),
      row("no-history"),
    ], [lp("old-lp", { landing_version: "b" })]);

    expect(result.pages).toEqual([
      { path: "/designs", visitIds: ["scroll-only"], landingIds: [], savedIds: [] },
      { path: "/lp/b", visitIds: ["old-lp"], landingIds: ["old-lp"], savedIds: [] },
    ]);
    expect(result.withoutPageHistory).toBe(1);
    expect(result.withoutLandingHistory).toBe(2);
  });
});
