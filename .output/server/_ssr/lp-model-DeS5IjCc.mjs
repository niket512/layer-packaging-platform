import { a as lpSessionId, i as lpSession, n as lpParams } from "./lp-tracking-Dyj6bb6L.mjs";
import { c as indianMobile, o as formBrief, s as formSubmission } from "./sourcing-form-Dq3N81_L.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/lp-model-DeS5IjCc.js
var db = async () => (await import("./client-C_2YsBK2.mjs").then((n) => n.t).then((n) => n.t)).supabase;
/** Prepare the client during form entry; never send contact or create a lead here. */
async function prepareLpSave() {
	await db();
}
var LP_PHONE = "917424960090";
var LP_DISPLAY_PHONE = "+91 74249 60090";
var LP_BOXES = [
	{
		id: "mailer",
		label: "Mailer",
		title: "Mailer box",
		use: "D2C unboxing",
		image: "mailer"
	},
	{
		id: "corrugated",
		label: "Corrugated",
		title: "Corrugated shipping box",
		use: "Shipping",
		image: "corrugated"
	},
	{
		id: "carton",
		label: "Carton",
		title: "Carton / product box",
		use: "Retail shelf",
		image: "product"
	},
	{
		id: "rigid",
		label: "Rigid",
		title: "Rigid box",
		use: "Luxury and gifting",
		image: "rigid"
	},
	{
		id: "gift",
		label: "Gift",
		title: "Gift box",
		use: "Hampers",
		image: "gift"
	},
	{
		id: "display",
		label: "Display",
		title: "Display / counter box",
		use: "Counter retail",
		image: "display"
	},
	{
		id: "unsure",
		label: "Not sure",
		title: "Not sure — help me choose",
		use: "We’ll help you choose",
		image: ""
	}
];
/** Optional quantity the buyer types; saved as text and as a number for reports. */
var lpQuantityMin = (q) => /^\d{1,7}$/.test(q.trim()) && Number(q) > 0 ? Number(q) : null;
function storeLpReceipt(receipt) {
	try {
		sessionStorage.setItem("snaplogo.lp.thanks", JSON.stringify(receipt));
	} catch {
		sessionStorage.setItem("snaplogo.lp.thanks", JSON.stringify({
			...receipt,
			photos: []
		}));
	}
}
/** Shown under every LP submit button and stored with the lead word for word. */
var LP_CONSENT = "By continuing you agree to be contacted on WhatsApp about this request.";
var draftKey = (v) => `snaplogo.lp.${v}.draft`;
function initialBox(version, search) {
	const params = new URLSearchParams(search);
	const box = params.get("bt");
	const match = LP_BOXES.find((b) => b.id === box);
	if (match) return match.id;
	const keyword = (params.get("kw") ?? params.get("utm_term") ?? "").toLowerCase();
	return LP_BOXES.find((b) => b.id !== "unsure" && new RegExp(`\\b${b.id === "carton" ? "(?:carton|product)" : b.id}\\b`).test(keyword))?.id ?? "";
}
var emptyLpDraft = (version, search = "") => ({
	box: initialBox(version, search),
	quantity: "",
	phone: "",
	name: "",
	city: "",
	brand: "",
	message: ""
});
function lpErrors(draft) {
	const errors = {};
	if (!/^\d{10}$/.test(draft.phone) || !indianMobile(draft.phone)) errors["phone"] = "Enter a valid 10-digit WhatsApp number.";
	return errors;
}
function lpBrief(draft) {
	const box = LP_BOXES.find((b) => b.id === draft.box);
	return formBrief("boxes", {
		format: box?.title ?? "Not sure",
		quantity: draft.quantity || "Not sure",
		delivery: draft.city,
		notes: [
			draft.name && `Name: ${draft.name}`,
			draft.brand && `Brand: ${draft.brand}`,
			draft.message
		].filter(Boolean).join("\n")
	});
}
var lpWhatsAppUrl = (draft) => `https://wa.me/${LP_PHONE}?text=${encodeURIComponent(draft ? `Hi Snaplogo! I need quotes for ${LP_BOXES.find((b) => b.id === draft.box)?.title ?? "custom boxes"}. Quantity: ${draft.quantity || "to confirm"}.${draft.city ? ` City: ${draft.city}.` : ""}${draft.message ? ` ${draft.message}` : ""}` : "Hi Snaplogo! I need quotes for custom boxes.")}`;
async function saveLpChat(draft, photos, leadId, chatId, version) {
	const key = `snaplogo.chat.write.${chatId}`;
	let token = sessionStorage.getItem(key);
	if (!token) {
		token = crypto.randomUUID();
		sessionStorage.setItem(key, token);
	}
	const { error } = await (await db()).rpc("save_sourcing_chat", {
		_id: chatId,
		_token: token,
		_revision: Date.now(),
		_snapshot: {
			title: `Landing ${version.toUpperCase()} box enquiry`,
			transcript: [{
				query: lpBrief(draft).map((f) => `${f.topic}: ${f.value}`).join("\n"),
				images: photos
			}],
			brief: lpBrief(draft).map((f) => ({
				topic: f.topic,
				value: f.value,
				source: f.source
			})),
			status: "submitted",
			contact: indianMobile(draft.phone),
			submission_id: leadId,
			session_id: lpSessionId()
		}
	});
	if (error) throw new Error("Couldn’t save the extra details. Please try again.");
}
async function correctLpRequest(receipt, draft, photos) {
	if (Object.keys(lpErrors(draft)).length) throw new Error("Please check your request details.");
	await saveLpChat(draft, photos, receipt.leadId, receipt.chatId, receipt.version);
	return {
		...receipt,
		draft,
		photos,
		pending: false
	};
}
async function saveLpEnquiry(draft, photos, leadId, chatId, version, requestMode = "quote") {
	if (Object.keys(lpErrors(draft)).length) throw new Error("Please check your request details.");
	const number = indianMobile(draft.phone);
	if (!number) throw new Error("Please check your WhatsApp number.");
	const brief = lpBrief(draft);
	const payload = formSubmission(brief, number, brief.map((f) => `${f.topic}: ${f.value}`).join("\n"), photos);
	if (!payload) throw new Error("Please check your request details.");
	const { error } = await (await db()).from("requirement_submissions").insert({
		...payload,
		id: leadId,
		landing_version: version,
		details: {
			form_variant: `lp-${version}`,
			request_mode: requestMode,
			box_type: draft.box,
			quantity_band: draft.quantity || "Not sure",
			quantity_min: lpQuantityMin(draft.quantity),
			consent: LP_CONSENT,
			consent_at: (/* @__PURE__ */ new Date()).toISOString()
		},
		attribution: {
			...lpParams(),
			landing_version: version,
			internal: lpSession()?.internal ?? false,
			session_id: lpSessionId()
		}
	});
	if (error) throw new Error("Your enquiry couldn’t be sent. Your details are kept — please try again.");
	saveLpChat(draft, photos, leadId, chatId, version).catch(() => {});
	return {
		leadId,
		chatId,
		version,
		draft,
		photos,
		requestMode,
		internal: lpSession()?.internal ?? false
	};
}
//#endregion
export { correctLpRequest as a, lpErrors as c, saveLpEnquiry as d, storeLpReceipt as f, LP_PHONE as i, lpWhatsAppUrl as l, LP_CONSENT as n, draftKey as o, LP_DISPLAY_PHONE as r, emptyLpDraft as s, LP_BOXES as t, prepareLpSave as u };
