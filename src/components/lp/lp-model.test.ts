import { describe, expect, it, vi } from "vitest";
import { emptyLpDraft, initialBox, lpErrors, lpQuantityMin, lpBrief, extraDetailsMessage, correctLpRequest } from "./lp-model";
import { canFireLpConversion } from "./lp-conversion";
import { isInternal } from "@/lib/lp-tracking";

const cloud = vi.hoisted(() => ({ rpc: vi.fn(), from: vi.fn() }));
vi.mock("@/integrations/supabase/client", () => ({ supabase: cloud }));

describe("isolated landing request rules", () => {
  it("starts without a box selection", () => {
    expect(initialBox("a", "")).toBe("");
    expect(initialBox("b", "")).toBe("");
  });
  it("selects only supported box types from ad parameters", () => {
    expect(initialBox("a", "?bt=corrugated")).toBe("corrugated");
    expect(initialBox("b", "?bt=rigid")).toBe("rigid");
    expect(initialBox("b", "?bt=pouches")).toBe("");
    expect(initialBox("b", "?kw=corrugated%20box%20manufacturers")).toBe("corrugated");
    expect(initialBox("a", "?utm_term=rigid%20box%20manufacturer")).toBe("rigid");
  });
  it("lets box be skipped and requires quantity and exactly ten valid mobile digits", () => {
    expect(lpErrors(emptyLpDraft("b"))).toEqual({ phone: "Enter a valid 10-digit WhatsApp number." });
    const draft = { ...emptyLpDraft("a"), quantity: "500", phone: "9876543210" };
    expect(lpErrors(draft)).toEqual({});
    expect(lpErrors({ ...draft, phone: "919876543210" })["phone"]).toBeTruthy();
  });
  it("makes quantity an optional band and saves its lower bound", () => {
    const draft = { ...emptyLpDraft("a"), phone: "9876543210" };
    expect(lpErrors(draft)).toEqual({});
    expect(lpBrief(draft).find(f => f.topic === "quantity")?.value).toBe("Not sure");
    expect(lpBrief({ ...draft, quantity: "500 to 2,000" }).find(f => f.topic === "quantity")?.value).toBe("500 to 2,000");
    expect(lpQuantityMin("2,000 to 10,000")).toBe(2000);
    expect(lpQuantityMin("10,000+")).toBe(10000);
    expect(lpQuantityMin("Not sure")).toBeNull();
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
  it("replaces additional dimensions instead of appending stale specifications", () => {
    const first = extraDetailsMessage("Please use my logo", { length: "100", width: "", height: "", printing: "1 colour" });
    const changed = extraDetailsMessage(first, { length: "200", width: "50", height: "", printing: "Full colour" });
    expect(changed).toBe("Please use my logo\n\nAdditional box details:\nApproximate size (mm): 200 × 50 × to confirm\nPrinting: Full colour");
    expect(changed).not.toContain("100");
    const withoutMessage = extraDetailsMessage("", { length: "100", width: "", height: "", printing: "" });
    expect(extraDetailsMessage(withoutMessage, { length: "200", width: "", height: "", printing: "" })).toBe("Additional box details:\nApproximate size (mm): 200 × to confirm × to confirm");
  });
  it("corrects the existing conversation without creating or converting another enquiry", async () => {
    cloud.rpc.mockResolvedValue({ error: null });
    cloud.from.mockClear();
    const draft = { ...emptyLpDraft("a"), quantity: "500", phone: "9876543210" };
    const receipt = { draft, leadId: "saved-lead", chatId: "existing-chat", version: "a" as const, internal: true, pending: false };
    const changed = await correctLpRequest(receipt, { ...draft, phone: "9876543211" }, ["data:image/jpeg;base64,reference"]);
    expect(changed.leadId).toBe("saved-lead");
    expect(changed.pending).toBe(false);
    expect(changed.draft.phone).toBe("9876543211");
    expect(cloud.from).not.toHaveBeenCalled();
    expect(cloud.rpc).toHaveBeenCalledWith("save_sourcing_chat", expect.objectContaining({ _id: "existing-chat", _snapshot: expect.objectContaining({ contact: "+91 9876543211", submission_id: "saved-lead" }) }));
  });
});