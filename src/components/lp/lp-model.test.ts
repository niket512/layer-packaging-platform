import { describe, expect, it } from "vitest";
import { emptyLpDraft, initialBox, lpErrors, lpBrief } from "./lp-model";
import { canFireLpConversion } from "./lp-conversion";
import { isInternal } from "@/lib/lp-tracking";

describe("isolated landing request rules", () => {
  it("starts A on mailer and B without a selection", () => {
    expect(initialBox("a", "")).toBe("mailer");
    expect(initialBox("b", "")).toBe("");
  });
  it("selects only supported box types from ad parameters", () => {
    expect(initialBox("a", "?bt=corrugated")).toBe("corrugated");
    expect(initialBox("b", "?bt=rigid")).toBe("rigid");
    expect(initialBox("b", "?bt=pouches")).toBe("");
    expect(initialBox("b", "?kw=corrugated%20box%20manufacturers")).toBe("corrugated");
    expect(initialBox("a", "?utm_term=rigid%20box%20manufacturer")).toBe("rigid");
  });
  it("requires box type, quantity and exactly ten valid mobile digits", () => {
    expect(lpErrors(emptyLpDraft("b"))).toEqual({ box: "Choose a box type, or tap Not sure.", quantity: "Pick a quantity, or tap Not sure.", phone: "Enter a valid 10-digit WhatsApp number." });
    const draft = { ...emptyLpDraft("a"), quantity: "500–2,000", phone: "9876543210" };
    expect(lpErrors(draft)).toEqual({});
    expect(lpErrors({ ...draft, phone: "919876543210" })["phone"]).toBeTruthy();
  });
  it("accepts Not sure quantity without inventing an exact quantity", () => {
    const draft = { ...emptyLpDraft("a"), quantity: "Not sure", phone: "9876543210" };
    expect(lpErrors(draft)).toEqual({});
    expect(lpBrief(draft).find(f => f.topic === "quantity")?.value).toBe("Not sure");
  });
  it("never converts internal or already consumed leads", () => {
    const receipt = { leadId: "saved-lead", pending: true, internal: false };
    expect(canFireLpConversion(receipt, "AW-18547475916/configuredLabel")).toBe(true);
    expect(canFireLpConversion({ ...receipt, internal: true }, "AW-18547475916/configuredLabel")).toBe(false);
    expect(canFireLpConversion({ ...receipt, pending: false }, "AW-18547475916/configuredLabel")).toBe(false);
    expect(canFireLpConversion(receipt, "mailer box manufacturers")).toBe(false);
    expect(canFireLpConversion(receipt, "")).toBe(false);
  });
  it("flags test=1 and internal UTM sessions", () => {
    expect(isInternal({ test: "1" })).toBe(true);
    expect(isInternal({ utm_source: "internal" })).toBe(true);
    expect(isInternal({ utm_source: "google" })).toBe(false);
  });
});