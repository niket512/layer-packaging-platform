import { describe, expect, it } from "vitest";
import { bmReport, bmSeconds, bmVisitStory } from "./bm-report";
import type { LpVisit } from "./lp-report";

const visit = (events: [string, Record<string, unknown>?][], extra: Partial<LpVisit> = {}): LpVisit => ({ id: "x", created_at: "2026-12-02T10:00:00Z", device: "mobile", source: "organic_search", landing_version: "bm", internal: false, steps: {}, perf: null, lp_events: events.map(([name, p], t) => ({ name, t, v: "bm", ...p })), ...extra });

describe("bmReport", () => {
  const a = visit([["page_view"], ["first_interaction"], ["box_selected", { box: "mailer" }], ["box_selected", { box: "mailer" }], ["cta_click", { action: "filter", filter: "qty", value: "1000" }],
    ["cta_click", { action: "profile_open", maker: 1, location: "card_name" }], ["cta_click", { action: "profile_open", maker: 1 }], ["cta_click", { action: "whatsapp_open", maker: 1 }], ["whatsapp_click", { action: "whatsapp_send", maker: 1 }],
    ["cta_click", { action: "share" }], ["heartbeat", { seconds: 45 }], ["page_hidden", { time_on_page: 52 }]]);
  const b = visit([["page_view"], ["scroll_depth", { percent: 25 }], ["call_click", { action: "call", maker: 3, location: "card" }], ["cta_click", { action: "get_quotes", location: "list_end" }], ["page_error", { kind: "script" }]], { device: "desktop" });
  const c = visit([["page_view"]]);
  const r = bmReport([a, b, c]);

  it("counts each visit once per funnel step", () => {
    expect(r.funnel).toEqual({ opened: 3, interacted: 2, filtered: 1, profile: 1, wa_open: 1, contacted: 2, quotes: 1 });
  });
  it("counts filters and makers per visit, not per tap", () => {
    expect(r.filters["box"]).toEqual({ mailer: 1 });
    expect(r.filters["qty"]).toEqual({ "1000": 1 });
    expect(r.makers[1]).toEqual({ profile: 1, waOpen: 1, waSend: 1, call: 0, links: 0 });
    expect(r.makers[3]).toEqual({ profile: 0, waOpen: 0, waSend: 0, call: 1, links: 0 });
    expect(r.taps).toEqual({ share: 1, get_quotes: 1 });
    expect(r.devices).toEqual({ mobile: 2, desktop: 1 });
    expect(r.crashVisits).toBe(1);
  });
  it("reads time on page and tells each visit's story in order", () => {
    expect(bmSeconds(a)).toBe(52);
    expect(bmVisitStory(a, id => `Maker ${id}`)).toEqual(["Chose mailer", "qty: 1000", "Opened Maker 1", "Started WhatsApp to Maker 1", "Opened WhatsApp to Maker 1", "share"]);
  });
});
