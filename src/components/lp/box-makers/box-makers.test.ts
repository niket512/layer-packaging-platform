import { describe, expect, it } from "vitest";
import fs from "node:fs";
import data from "@/data/box-makers-bangalore.json";
import { MAKERS, WEIGHTS, compute, emptyFilters, filtersFromSearch, filtersToSearch, scoreOf, sortList, waLink, type Filters } from "./makers";
import model from "@/data/box-price-model.json";
import { HI, LO, MARGIN, defaultsFor, dieEstimate, priceFinishesFor, priceRange, priceTypeFor, realFor, type PriceInput } from "./price-model";
import { seoFor } from "@/lib/seo-metadata";
import { enquiryText } from "./BoxMakersPage";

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

  it("never gives the outlined startup chip to a maker with an advance complaint", () => {
    for (const m of MAKERS) if (m.startup === "outline") expect(`${m.complaints ?? ""} ${m.warnNames.join(" ")}`).not.toMatch(/advance/i);
    expect(MAKERS.find(m => m.id === 2)?.startup).toBeNull();
  });

  it("never shows IndiaMART desk numbers as contacts", () => {
    const desk = /^(8037|8045|8046|8047|8048|8069|7942|7949)/;
    for (const m of MAKERS) for (const ph of m.phones) expect(ph.replace(/\D/g, "").replace(/^(91|0)/, "")).not.toMatch(desk);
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
      expect(s.proof).toBeLessThanOrEqual(WEIGHTS.proof); expect(s.quoted).toBeLessThanOrEqual(WEIGHTS.quoted);
      expect(s.complete).toBeLessThanOrEqual(WEIGHTS.complete); expect(s.dist).toBeLessThanOrEqual(WEIGHTS.dist); expect(s.ded).toBeLessThanOrEqual(WEIGHTS.ded);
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
  const box = (b: PriceInput["box"], qty: number, extra: Partial<PriceInput> = {}): PriceInput => ({ ...defaultsFor(b), qty, ply: 3, gsm: 300, print: "none", fin: [], ...extra });
  const mailer = box("mailer", 5000);

  it("covers real Bengaluru quotes for a plain 7 × 4 × 3.5 in mailer at 5,000", () => {
    const r = priceRange(mailer);
    for (const quote of [11.15, 12.81, 16.98]) { expect(quote).toBeGreaterThanOrEqual(r.lo); expect(quote).toBeLessThanOrEqual(r.hi); }
    const five = priceRange(box("mailer", 5000, { ply: 5 }));
    expect(16.64).toBeGreaterThanOrEqual(five.lo); expect(16.64).toBeLessThanOrEqual(five.hi);
  });

  it("gives a 0.75x to 1.30x range with a 15% margin", () => {
    const r = priceRange(mailer);
    expect(LO).toBeCloseTo(0.75, 3); expect(HI).toBeCloseTo(1.3, 2); expect(MARGIN).toBeCloseTo(1.15);
    expect(r.lo / r.best).toBeCloseTo(0.75, 3); expect(r.hi / r.best).toBeCloseTo(1.3, 2);
    expect(r.conf).toBe("medium");
  });

  it("gets cheaper per box at larger runs and dearer with print and finishes", () => {
    expect(priceRange(mailer, 10000).best).toBeLessThan(priceRange(mailer, 500).best);
    expect(priceRange(box("mailer", 5000, { print: "full", fin: ["foil", "lamination"] })).best).toBeGreaterThan(priceRange(mailer).best);
    expect(priceRange(box("rigid", 500, { fin: ["magnetic"] })).best).toBeGreaterThan(priceRange(box("rigid", 500)).best);
  });

  it("charges a die for die-cut boxes but not plain shipping cartons", () => {
    expect(dieEstimate(mailer)).toBeGreaterThan(0);
    expect(dieEstimate(box("shipping", 1000))).toBe(0);
  });

  it("maps directory box types and finishes onto the model", () => {
    expect(priceTypeFor("shipping")).toBe("shipping");
    expect(priceTypeFor("paper_bag")).toBeNull();
    expect(priceFinishesFor(["matte", "soft", "uv", "window"])).toEqual(["lamination", "spotuv"]);
  });

  it("keeps Snaplogo quotes anonymous and leaves out marketplace snippets", () => {
    for (const c of model.comparables) {
      expect(c.kind).not.toBe("marketplace_snippet");
      if (c.kind === "snaplogo_quote") expect(c.seller).toMatch(/^[A-Z][a-z]+ manufacturer, quote to a Snaplogo brand$/);
    }
    expect(realFor(mailer).length).toBeGreaterThan(0);
    for (const c of realFor(mailer)) expect(c.t).toBe("mailer");
  });

  it("records the held-out test from the last refit", () => {
    expect(model.fit.heldOut.n).toBeGreaterThan(0);
    expect(model.fit.heldOut.inside).toBeLessThanOrEqual(model.fit.heldOut.n);
  });

  it("records evidence for its main input rates", () => {
    for (const k of ["kraft_kg", "duplex_kg", "greyboard_kg", "artpaper_kg", "margin"]) expect(model.evidence).toHaveProperty(k);
    expect(model.P.margin).toBe(0.15);
  });
});

describe("WhatsApp enquiry", () => {
  it("carries the search but never a size the buyer did not enter", () => {
    const m = MAKERS[0]!;
    const plain = enquiryText(m, withF({ box: "mailer", qty: "2000", area: "hsr" }));
    expect(plain).toContain("Mailer box"); expect(plain).toContain("2,000 pcs"); expect(plain).toContain("HSR Layout");
    expect(plain).toContain("I'll share it");
    expect(enquiryText(m, withF({ box: "mailer" }), [9, 4, 3.5])).toContain("9 × 4 × 3.5 in");
  });
});

describe("box-maker page metadata", () => {
  it("is indexable, listed in the sitemap and ships no Google content", () => {
    expect(seoFor("/lp/box-makers").indexable).toBe(true);
    expect(fs.readFileSync("public/sitemap.xml", "utf8")).toContain("<loc>https://snaplogo.in/lp/box-makers</loc>");
    const raw = fs.readFileSync("src/data/box-makers-bangalore.json", "utf8");
    expect(raw).not.toMatch(/googleusercontent|"rating"|"reviews"|"solicited"|"author"/);
    for (const m of MAKERS) for (const l of [...m.chips, ...m.warns]) expect(Object.keys(l).sort()).toEqual(["n", "name"]);
  });
});
