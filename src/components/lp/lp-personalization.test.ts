import { describe, expect, it } from "vitest";
import { lpSearchIntent } from "./lp-personalization";

describe("landing search intent", () => {
  it("matches box type and location in the keyword", () => {
    expect(lpSearchIntent("?kw=custom+printed+mailer+boxes+in+Mumbai")).toMatchObject({ box: "mailer", city: "Mumbai" });
  });
  it("recognizes Bengaluru as Bangalore", () => {
    expect(lpSearchIntent("?utm_term=rigid+box+manufacturer+bengaluru")).toMatchObject({ box: "rigid", city: "Bangalore" });
  });
  it("uses an explicit supported box over keyword inference", () => {
    expect(lpSearchIntent("?bt=gift&kw=mailer+Mumbai&city=Bangalore")).toMatchObject({ box: "gift", city: "Bangalore" });
  });
  it("accepts only cities with listed makers", () => {
    expect(lpSearchIntent("?city=Pune").city).toBe("");
    expect(lpSearchIntent("?kw=boxes+delhi").heading).toBe("Compare quotes from top box manufacturers");
  });
  it("uses short box nouns in the heading", () => {
    expect(lpSearchIntent("?bt=corrugated").heading).toBe("Compare quotes from top corrugated box manufacturers");
    expect(lpSearchIntent("?bt=display&city=Mumbai").heading).toBe("Compare quotes from top display box manufacturers in Mumbai");
  });
  it("does not fabricate location or box type from tracking IDs", () => {
    expect(lpSearchIntent("?gclid=rigidMumbai")).toMatchObject({ box: "", city: "" });
  });
});