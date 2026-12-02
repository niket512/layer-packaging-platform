import { describe, expect, it } from "vitest";
import data from "@/data/box-makers-bangalore.json";
import { MAKERS, QUOTES, compute, emptyFilters, filtersFromSearch, filtersToSearch, scoreOf, sortList, waLink, type Filters } from "./makers";
import { HI, LO, MARGIN, defaultsFor, dirTypeFor, priceModel, priceRange, priceTypeFor, realFor } from "./price-model";
import { seoFor } from "@/lib/seo-metadata";

const withF = (p: Partial<Filters>): Filters => ({ ...emptyFilters(), ...p });

describe("box-maker data", () => {
  it("lists the 50 makers marked for listing, each with a box type and a locality", () => {
    expect(MAKERS).toHaveLength(50);
    for (const m of MAKERS) {
      expect(m.types.length).toBeGreaterThan(0);
      expect(m.lat).toBeGreaterThan(12.5); expect(m.lat).toBeLessThan(13.5);
      expect(m.lng).toBeGreaterThan(77.2); expect(m.lng).toBeLessThan(78);
    }
  });

  it("ships no emails, internal flags, call priorities or private contact names", () => {
    const text = JSON.stringify(data);
    expect(text).not.toMatch(/@[a-z0-9-]+\.[a-z]/i);
    for (const key of ['"flags"', '"priority"', '"emails"', '"decision_maker"', '"listing_status"']) expect(text).not.toContain(key);
  });

  it("only offers WhatsApp for a 10-digit Indian mobile number", () => {
    for (const m of MAKERS) {
      const link = waLink(m, emptyFilters());
      if (m.whatsapp) expect(link).toMatch(/^https:\/\/wa\.me\/91[6-9]\d{9}\?text=/);
      else expect(link).toBeNull();
    }
  });
});

describe("box-maker directory rules", () => {
  it("shows every maker with no filters", () => {
    const r = compute(emptyFilters());
    expect(r.shown).toHaveLength(50);
    expect(r.fit).toBe(false);
  });

  it("hides only on box type, a stated minimum above the quantity, or no corrugated box for a ply", () => {
    const r = compute(withF({ box: "shipping", qty: "100", print: "screen", fin: ["foil"], ply: "7" }));
    for (const h of r.hidden) {
      expect(["box", "moq", "ply"]).toContain(h.why);
      if (h.why === "box") expect(h.m.types).not.toContain("shipping");
      if (h.why === "moq") { expect(h.m.moq.shipping?.stated).toBe(true); expect(h.m.moq.shipping!.v).toBeGreaterThan(100); }
    }
  });

  it("never hides a maker for an estimated minimum, and never calls it confirmed", () => {
    const r = compute(withF({ box: "mono", qty: "500" }));
    const estimated = r.shown.filter(x => x.mo && !x.mo.stated);
    expect(estimated.length).toBeGreaterThan(0);
    for (const x of estimated) expect(x.group).not.toBe("confirmed");
    expect(r.hidden.every(h => h.why === "box" || h.m.moq.mono?.stated)).toBe(true);
  });

  it("keeps makers that don't list a finish as likely fits", () => {
    const r = compute(withF({ fin: ["window"] }));
    expect(r.hidden).toHaveLength(0);
    for (const x of r.shown) expect(x.group === "confirmed").toBe(x.m.fin.includes("window"));
  });

  it("puts confirmed fits before likely fits under best match", () => {
    const r = compute(withF({ box: "rigid", fin: ["foil"] }));
    const groups = sortList(r.shown, "best").map(x => x.group);
    expect(groups.indexOf("confirmed")).toBe(0);
    expect(groups.lastIndexOf("confirmed")).toBeLessThan(groups.findIndex(g => g !== "confirmed"));
  });

  it("keeps every score component inside its weight and the total within 0 to 100", () => {
    for (const m of MAKERS) for (const area of ["", "koramangala", "yelahanka"] as const) {
      const s = scoreOf(m, area);
      expect(s.rating).toBeLessThanOrEqual(25); expect(s.proof).toBeLessThanOrEqual(20); expect(s.quoted).toBeLessThanOrEqual(15);
      expect(s.complete).toBeLessThanOrEqual(25); expect(s.dist).toBeLessThanOrEqual(15); expect(s.ded).toBeLessThanOrEqual(20);
      expect(s.total).toBeGreaterThanOrEqual(0); expect(s.total).toBeLessThanOrEqual(100);
    }
  });

  it("round-trips shared searches through allowlisted URL params only", () => {
    const F = withF({ box: "mailer", qty: "1000", area: "hsr", print: "flexo", fin: ["matte", "uv"], ply: "5" });
    expect(filtersFromSearch(filtersToSearch(F))).toEqual(F);
    const junk = filtersFromSearch("?box=../x&qty=-4&area=mars&print=laser&fin=gold,foil&ply=9&gclid=abc");
    expect(junk).toEqual(withF({ fin: ["foil"] }));
    expect(filtersFromSearch("?box=rigid&ply=5").ply).toBe("");
  });
});

describe("fair price model", () => {
  const plainMailer = { ...defaultsFor("mailer"), qty: 5000, print: "none" as const, fin: [] };

  it("calibrates a plain 3 ply mailer at 5,000 to about ₹13.6", () => {
    expect(priceModel(plainMailer, 5000).per).toBeCloseTo(13.6, 5);
  });

  it("gives a 0.75x to 1.30x range with a 15% margin", () => {
    const r = priceRange(plainMailer);
    expect(LO).toBe(0.75); expect(HI).toBe(1.3); expect(MARGIN).toBe(1.15);
    expect(r.lo / r.best).toBeCloseTo(0.75); expect(r.hi / r.best).toBeCloseTo(1.3);
    expect(r.conf).toBe("medium");
  });

  it("gets cheaper per box at larger runs and dearer with print and finishes", () => {
    expect(priceModel(plainMailer, 10000).per).toBeLessThan(priceModel(plainMailer, 500).per);
    expect(priceModel({ ...plainMailer, print: "full", fin: ["foil", "soft", "window"] }, 5000).per).toBeGreaterThan(priceModel(plainMailer, 5000).per);
  });

  it("maps directory box types to the price check and back", () => {
    expect(priceTypeFor("shipping")).toBe("ship");
    expect(priceTypeFor("paper_bag")).toBeNull();
    expect(dirTypeFor("ship")).toBe("shipping");
    expect(dirTypeFor("agar")).toBe("mono");
  });

  it("shows real anonymised quotes for mailers", () => {
    expect(QUOTES.length).toBeGreaterThan(0);
    const real = realFor("mailer", 5000);
    expect(real.length).toBeGreaterThan(0);
    for (const q of real) expect(q.t).toBe("mailer");
  });
});

describe("box-maker page metadata", () => {
  it("stays out of search until ratings and photos are fetched live", () => {
    expect(seoFor("/lp/box-makers").indexable).toBe(false);
  });
});
