import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { BoxMakersAnalytics } from "./BoxMakersAnalytics";

const rows = [
  { id: "1", created_at: new Date().toISOString(), device: "mobile", source: "organic_search", landing_version: "bm", internal: false, steps: { page_opened: 1 }, perf: { lcp: 1800 },
    lp_events: [{ name: "page_view", t: 1, v: "bm" }, { name: "box_selected", t: 2, v: "bm", box: "mailer" }, { name: "cta_click", t: 3, v: "bm", action: "profile_open", maker: 1 }, { name: "whatsapp_click", t: 4, v: "bm", action: "whatsapp_send", maker: 1 }, { name: "page_hidden", t: 5, v: "bm", time_on_page: 75 }] },
  { id: "2", created_at: new Date().toISOString(), device: "desktop", source: "direct", landing_version: "bm", internal: false, steps: {}, perf: null, lp_events: [{ name: "page_view", t: 1, v: "bm" }] },
];
const query = { select: () => query, eq: () => query, order: () => query, range: async () => ({ data: rows, error: null }) };
vi.mock("@/integrations/supabase/client", () => ({ supabase: { from: () => query } }));

describe("BoxMakersAnalytics", () => {
  it("shows visits, the funnel, box types, makers and the visit story", async () => {
    render(<BoxMakersAnalytics dateRange={{ from: "", to: "" }} sourceFilter="all" />);
    expect(await screen.findByText("Makers people opened and contacted")).toBeTruthy();
    expect(screen.getByText("Visits").nextSibling?.textContent).toBe("2");
    expect(screen.getAllByText("1m 15s").length).toBe(2);
    expect(screen.getAllByText("Mailer box").length).toBeGreaterThan(0);
    expect(screen.getByText(/Chose mailer → Opened SVT Prints → Opened WhatsApp to SVT Prints/)).toBeTruthy();
    expect(screen.getByText("Looked without tapping anything")).toBeTruthy();
  });
});
