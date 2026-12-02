import { c as setResponseStatus, n as getRequest } from "./request-response-B_saQ_Op.mjs";
import { l as createServerFn } from "./createServerFn-yTfeHp1H.mjs";
import { l as stringType, o as numberType, s as objectType } from "../_libs/zod.mjs";
import { t as createServerRpc } from "./createServerRpc-D228ng_7.mjs";
import { t as redditClickMatch } from "./reddit-click-id-CpvbHeBQ.mjs";
import processModule from "node:process";
//#region node_modules/.nitro/vite/services/ssr/assets/reddit-capi.functions-D5UIJbnE.js
var PIXEL_ID = "a2_jykx84cbgi9e";
var Body = objectType({
	conversionId: stringType().min(1).max(100),
	submissionId: stringType().uuid(),
	clickId: stringType().max(500).optional(),
	screen: objectType({
		width: numberType().int().positive(),
		height: numberType().int().positive()
	}).optional()
}).strict();
async function sha256(value) {
	const buffer = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
	return [...new Uint8Array(buffer)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}
var reportRedditLead_createServerFn_handler = createServerRpc({
	id: "d4a92b4f19cd1811dd9af5a22da135bf8d97d754fbfade114cf25f10b8e47f78",
	name: "reportRedditLead",
	filename: "src/lib/reddit-capi.functions.ts"
}, (opts) => reportRedditLead.__executeServer(opts));
var reportRedditLead = createServerFn({ method: "POST" }).inputValidator(Body).handler(reportRedditLead_createServerFn_handler, async ({ data }) => {
	const { conversionId, submissionId, clickId, screen } = data;
	const token = processModule.env["REDDIT_CAPI_TOKEN"];
	if (!token) {
		setResponseStatus(500);
		throw new Error("not configured");
	}
	const { supabaseAdmin } = await import("./client.server-KzwUIAkW.mjs");
	const since = (/* @__PURE__ */ new Date(Date.now() - 36e5)).toISOString();
	const { data: row } = await supabaseAdmin.from("requirement_submissions").select("contact").eq("id", submissionId).gte("created_at", since).maybeSingle();
	if (!row) return { ok: false };
	const phone = String(row.contact ?? "");
	const digits = phone.replace(/\D/g, "").slice(-10);
	if (digits.length < 6) return { ok: false };
	const e164 = digits.length === 10 ? `+91${digits}` : `+${phone.replace(/\D/g, "")}`;
	const request = getRequest();
	const ip = request.headers.get("x-forwarded-for")?.split(",")[0]?.trim();
	const event = {
		event_at: (/* @__PURE__ */ new Date()).toISOString(),
		event_type: { tracking_type: "Lead" },
		...redditClickMatch(clickId),
		event_metadata: { conversion_id: conversionId },
		user: {
			phone_number: await sha256(e164),
			...ip ? { ip_address: await sha256(ip) } : {},
			user_agent: request.headers.get("user-agent") ?? void 0,
			...screen ? { screen_dimensions: screen } : {}
		}
	};
	const response = await fetch(`https://ads-api.reddit.com/api/v2.0/conversions/events/${PIXEL_ID}`, {
		method: "POST",
		headers: {
			Authorization: `Bearer ${token}`,
			"Content-Type": "application/json"
		},
		body: JSON.stringify({
			test_mode: false,
			events: [event]
		})
	});
	if (!response.ok) {
		console.error("Reddit CAPI error", response.status, await response.text());
		setResponseStatus(502);
		throw new Error("reddit rejected event");
	}
	return { ok: true };
});
//#endregion
export { reportRedditLead_createServerFn_handler };
