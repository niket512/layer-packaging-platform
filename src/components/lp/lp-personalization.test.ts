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
  it("does not mistake Navi Mumbai for Mumbai", () => {
    expect(lpSearchIntent("?q=corrugated+boxes+navi+mumbai").city).toBe("Navi Mumbai");
  });
  it("does not fabricate location or box type from tracking IDs", () => {
    expect(lpSearchIntent("?gclid=rigidMumbai")).toMatchObject({ box: "", city: "" });
  });
});