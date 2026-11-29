import { describe, expect, it } from "vitest";
import { lpReport, type LpVisit } from "./lp-report";

const visit = (events: [string, Record<string, unknown>?][], extra: Partial<LpVisit> = {}): LpVisit => ({ id: "x", created_at: "2026-11-29T10:00:00Z", device: "mobile", source: "paid_search", landing_version: "a", internal: false, steps: {}, perf: null, lp_events: events.map(([name, p], t) => ({ name, t, v: "a", ...p })), ...extra });

describe("lpReport", () => {
  it("counts each visit once per funnel step", () => {
    const r = lpReport([
      visit([["page_view"], ["scroll_depth", { percent: 25 }], ["scroll_depth", { percent: 25 }], ["box_selected"], ["field_focus", { field: "phone" }], ["submit_attempt"], ["submit_success"]]),
      visit([["page_view"], ["field_error", { field: "phone", message: "invalid_phone" }], ["field_error", { field: "phone", message: "invalid_phone" }], ["page_error", { kind: "script" }]]),
    ]);
    expect(r.funnel).toEqual({ opened: 2, interacted: 1, started: 1, phone: 1, attempted: 1, saved: 1 });
    expect(r.scroll["25"]).toBe(1);
    expect(r.fieldErrors["phone (invalid_phone)"]).toBe(1);
    expect(r.crashVisits).toBe(1);
  });
});
