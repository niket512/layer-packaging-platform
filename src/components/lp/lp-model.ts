import { formBrief, formSubmission, indianMobile } from "@/lib/sourcing-form";
// Loaded on submit only, so the database client is not part of the first paint.
const db = async () => (await import("@/integrations/supabase/client")).supabase;
/** Prepare the client during form entry; never send contact or create a lead here. */
export async function prepareLpSave() { await db(); }
import { lpParams, lpSessionId, lpSession, type LpVersion } from "@/lib/lp-tracking";

export const LP_PHONE = "917424960090";
export const LP_DISPLAY_PHONE = "+91 74249 60090";
export const LP_BOXES = [
  { id: "mailer", label: "Mailer", title: "Mailer box", use: "D2C unboxing", image: "mailer" },
  { id: "corrugated", label: "Corrugated", title: "Corrugated shipping box", use: "Shipping", image: "corrugated" },
  { id: "carton", label: "Carton", title: "Carton / product box", use: "Retail shelf", image: "product" },
  { id: "rigid", label: "Rigid", title: "Rigid box", use: "Luxury and gifting", image: "rigid" },
  { id: "gift", label: "Gift", title: "Gift box", use: "Hampers", image: "gift" },
  { id: "display", label: "Display", title: "Display / counter box", use: "Counter retail", image: "display" },
  { id: "unsure", label: "Not sure", title: "Not sure — help me choose", use: "We’ll help you choose", image: "" },
] as const;
export type LpBox = typeof LP_BOXES[number]["id"];
/** Optional quantity the buyer types; saved as text and as a number for reports. */
export const lpQuantityMin = (q: string): number | null => /^\d{1,7}$/.test(q.trim()) && Number(q) > 0 ? Number(q) : null;
export type LpDraft = { box: LpBox | ""; quantity: string; phone: string; name: string; city: string; brand: string; message: string };
export type LpExtraDetails = { length: string; width: string; height: string; printing: string };
export type LpReceipt = { leadId: string; chatId: string; version: LpVersion; draft: LpDraft; photos?: string[]; internal: boolean; pending: boolean; extra?: LpExtraDetails; requestMode?: "quote" | "callback" };
export function storeLpReceipt(receipt: LpReceipt) {
  try { sessionStorage.setItem("snaplogo.lp.thanks", JSON.stringify(receipt)); }
  catch { sessionStorage.setItem("snaplogo.lp.thanks", JSON.stringify({ ...receipt, photos: [] })); }
}
export function extraDetailsMessage(message: string, extra: LpExtraDetails) {
  const original = message.split(/(?:^|\n\n)Additional box details:\n/)[0] ?? "";
  const dimensions = [extra.length, extra.width, extra.height];
  const details = [dimensions.some(Boolean) ? `Approximate size (mm): ${dimensions.map(v => v || "to confirm").join(" × ")}` : "", extra.printing ? `Printing: ${extra.printing}` : ""].filter(Boolean).join("\n");
  return details ? `${original}\n\nAdditional box details:\n${details}`.trim() : original;
}
/** Shown under every LP submit button and stored with the lead word for word. */
export const LP_CONSENT = "By continuing you agree to be contacted on WhatsApp about this request.";
export const draftKey = (v: LpVersion) => `snaplogo.lp.${v}.draft`;
export function initialBox(version: LpVersion, search: string): LpBox | "" {
  const params = new URLSearchParams(search);
  const box = params.get("bt");
  const match = LP_BOXES.find(b => b.id === box);
  if (match) return match.id;
  const keyword = (params.get("kw") ?? params.get("utm_term") ?? "").toLowerCase();
  const keywordBox = LP_BOXES.find(b => b.id !== "unsure" && new RegExp(`\\b${b.id === "carton" ? "(?:carton|product)" : b.id}\\b`).test(keyword));
  return keywordBox?.id ?? "";
}
export const emptyLpDraft = (version: LpVersion, search = ""): LpDraft => ({ box: initialBox(version, search), quantity: "", phone: "", name: "", city: "", brand: "", message: "" });
export function lpErrors(draft: LpDraft) {
  const errors: Record<string, string> = {};
  if (!/^\d{10}$/.test(draft.phone) || !indianMobile(draft.phone)) errors["phone"] = "Enter a valid 10-digit WhatsApp number.";
  return errors;
}
export function lpBrief(draft: LpDraft) {
  const box = LP_BOXES.find(b => b.id === draft.box);
  return formBrief("boxes", { format: box?.title ?? "Not sure", quantity: draft.quantity || "Not sure", delivery: draft.city, notes: [draft.name && `Name: ${draft.name}`, draft.brand && `Brand: ${draft.brand}`, draft.message].filter(Boolean).join("\n") });
}
export const lpWhatsAppUrl = (draft?: LpDraft) => `https://wa.me/${LP_PHONE}?text=${encodeURIComponent(draft ? `Hi Snaplogo! I need quotes for ${LP_BOXES.find(b => b.id === draft.box)?.title ?? "custom boxes"}. Quantity: ${draft.quantity || "to confirm"}.${draft.city ? ` City: ${draft.city}.` : ""}${draft.message ? ` ${draft.message}` : ""}` : "Hi Snaplogo! I need quotes for custom boxes.")}`;
export async function saveLpChat(draft: LpDraft, photos: string[], leadId: string, chatId: string, version: LpVersion) {
  const key = `snaplogo.chat.write.${chatId}`;
  let token = sessionStorage.getItem(key);
  if (!token) { token = crypto.randomUUID(); sessionStorage.setItem(key, token); }
  const { error } = await (await db()).rpc("save_sourcing_chat", { _id: chatId, _token: token, _revision: Date.now(), _snapshot: { title: `Landing ${version.toUpperCase()} box enquiry`, transcript: [{ query: lpBrief(draft).map(f => `${f.topic}: ${f.value}`).join("\n"), images: photos }], brief: lpBrief(draft).map(f => ({ topic: f.topic, value: f.value, source: f.source })), status: "submitted", contact: indianMobile(draft.phone), submission_id: leadId, session_id: lpSessionId() } });
  if (error) throw new Error("Couldn’t save the extra details. Please try again.");
}
export async function correctLpRequest(receipt: LpReceipt, draft: LpDraft, photos: string[]): Promise<LpReceipt> {
  if (Object.keys(lpErrors(draft)).length) throw new Error("Please check your request details.");
  await saveLpChat(draft, photos, receipt.leadId, receipt.chatId, receipt.version);
  return { ...receipt, draft, photos, pending: false };
}
export async function saveLpEnquiry(draft: LpDraft, photos: string[], leadId: string, chatId: string, version: LpVersion, requestMode: "quote" | "callback" = "quote") {
  if (Object.keys(lpErrors(draft)).length) throw new Error("Please check your request details.");
  const number = indianMobile(draft.phone);
  if (!number) throw new Error("Please check your WhatsApp number.");
  const brief = lpBrief(draft);
  const payload = formSubmission(brief, number, brief.map(f => `${f.topic}: ${f.value}`).join("\n"), photos);
  if (!payload) throw new Error("Please check your request details.");
  const { error } = await (await db()).from("requirement_submissions").insert({ ...payload, id: leadId, landing_version: version, details: { form_variant: `lp-${version}`, request_mode: requestMode, box_type: draft.box, quantity_band: draft.quantity || "Not sure", quantity_min: lpQuantityMin(draft.quantity), consent: LP_CONSENT, consent_at: new Date().toISOString() }, attribution: { ...lpParams(), landing_version: version, internal: lpSession()?.internal ?? false, session_id: lpSessionId() } });
  if (error) throw new Error("Your enquiry couldn’t be sent. Your details are kept — please try again.");
  // The admin chat copy is secondary; save it in the background so confirmation is not held up.
  void saveLpChat(draft, photos, leadId, chatId, version).catch(() => {});
  return { leadId, chatId, version, draft, photos, requestMode, internal: lpSession()?.internal ?? false };
}