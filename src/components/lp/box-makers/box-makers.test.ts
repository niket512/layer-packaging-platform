import { describe, expect, it } from "vitest";
import { MAKERS, compute, emptyFilters, filtersFromSearch, filtersToSearch, scoreOf, sortList, type Filters } from "./makers";
import { HI, LO, MARGIN, priceModel, priceRange, defaultsFor } from "./price-model";
import { seoFor } from "@/lib/seo-metadata";

const withF = (p: Partial<Filters>): Filters => ({ ...emptyFilters(), ...p });

describe("box-maker directory rules", () => {
  it("has 50 sample makers and shows them all with no filters", () => {
    expect(MAKERS).toHaveLength(50);
    const r = compute(emptyFilters());
    expect(r.shown).toHaveLength(50);
    expect(r.fit).toBe(false);
  });

  it("hides a maker for a quantity only when its minimum is stated, never for an estimate", () => {
    const r = compute(withF({ box: "mailer", qty: "50" }));
    for (const h of r.hidden.filter(x => x.why === "moq")) expect(h.m.moq.mailer!.stated).toBe(true);
    const estimatedAbove = r.shown.filter(x => !x.mo.stated && x.mo.v > 50);
    expect(estimatedAbove.length).toBeGreaterThan(0);
    for (const x of estimatedAbove) expect(x.group).not.toBe("confirmed");
  });

  it("hides on printing and ply only when stated", () => {
    const r = compute(withF({ print: "screen", ply: "7" }));
    for (const h of r.hidden) {
      if (h.why === "print") expect(h.m.printStated).toBe(true);
      if (h.why === "ply") expect(h.m.ply.length === 0 || h.m.plyStated).toBe(true);
    }
  });

  it("puts confirmed fits before likely fits under best match", () => {
    const r = compute(withF({ box: "mailer", qty: "1000" }));
    const groups = sortList(r.shown, "best").map(x => x.group);
    expect(groups.lastIndexOf("confirmed")).toBeLessThan(Math.max(groups.indexOf("likely1"), groups.indexOf("likely2"), groups.length));
    expect(groups.indexOf("confirmed")).toBe(0);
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
    expect(priceModel({ ...plainMailer, print: "full", fin: ["foil"] }, 5000).per).toBeGreaterThan(priceModel(plainMailer, 5000).per);
  });
});

describe("box-maker page metadata", () => {
  it("stays out of search while it shows sample makers", () => {
    expect(seoFor("/lp/box-makers").indexable).toBe(false);
  });
});
