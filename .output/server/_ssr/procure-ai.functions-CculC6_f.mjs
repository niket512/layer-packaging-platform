import { c as setResponseStatus, n as getRequest } from "./request-response-B_saQ_Op.mjs";
import { l as createServerFn } from "./createServerFn-yTfeHp1H.mjs";
import { t as requireSupabaseAuth } from "./auth-middleware-TS2luttZ.mjs";
import { a as literalType, c as recordType, l as stringType, r as discriminatedUnionType, s as objectType, t as arrayType, u as unknownType } from "../_libs/zod.mjs";
import { t as createServerRpc } from "./createServerRpc-D228ng_7.mjs";
import { n as getLovableAiGatewayRunId, t as createLovableAiGatewayRunIdFetch } from "./ai-gateway-run-id-CuIqYeOU.mjs";
import { t as createOpenAI } from "../_libs/@ai-sdk/openai+[...].mjs";
import { r as streamText } from "../_libs/ai.mjs";
import processModule from "node:process";
//#region node_modules/.nitro/vite/services/ssr/assets/procure-ai.functions-CculC6_f.js
var DRAFT_SYSTEM = `You are a procurement assistant for early-stage Indian D2C founders.
Turn the founder's short ask into a complete request for quote.
Reply with ONLY a JSON object, no markdown, with keys:
title (short), category (short), description (2-3 sentences), specs (bullet lines separated by \\n covering material, dimensions, finish, printing, packaging, compliance and anything a supplier needs to quote accurately; mark assumptions with "(confirm)"), quantity (number or null), unit (string), target_price (number in INR per unit or null).
Keep specs under 12 lines.`;
var COMPARE_SYSTEM = `You are a procurement analyst helping an early-stage founder pick a supplier quote.
Given an RFQ and supplier quotes, write a concise markdown answer under 220 words with:
**Recommendation** (one supplier and why), **Comparison** (short bullets on price, MOQ, lead time, terms), **Risks to check** (missing info, outlier pricing, long lead times, MOQ above requested quantity), **Negotiation tips** (1-3 bullets).
Prices are INR. Do not invent facts that are not in the data.`;
var Body = discriminatedUnionType("mode", [objectType({
	mode: literalType("draft_rfq"),
	ask: stringType().trim().min(1).max(2e3)
}).strict(), objectType({
	mode: literalType("compare"),
	rfq: recordType(unknownType()),
	quotes: arrayType(unknownType()).min(1).max(100)
}).strict()]);
var procureAi_createServerFn_handler = createServerRpc({
	id: "4576f70be9091ecc765eeb0fb46002a6a3a5e9440f775d4d9744de1c9f1244cc",
	name: "procureAi",
	filename: "src/lib/procure-ai.functions.ts"
}, (opts) => procureAi.__executeServer(opts));
var procureAi = createServerFn({ method: "POST" }).middleware([requireSupabaseAuth]).inputValidator(Body).handler(procureAi_createServerFn_handler, async ({ data: body }) => {
	const apiKey = processModule.env["LOVABLE_API_KEY"];
	if (!apiKey) {
		setResponseStatus(500);
		throw new Error("AI is not configured");
	}
	const request = getRequest();
	const system = body.mode === "draft_rfq" ? DRAFT_SYSTEM : COMPARE_SYSTEM;
	const prompt = body.mode === "draft_rfq" ? body.ask : JSON.stringify({
		rfq: body.rfq,
		quotes: body.quotes
	}).slice(0, 12e3);
	const runIdFetch = createLovableAiGatewayRunIdFetch(getLovableAiGatewayRunId(request));
	const provider = createOpenAI({
		baseURL: "https://ai.gateway.lovable.dev/v1",
		apiKey,
		headers: {
			"Lovable-API-Key": apiKey,
			"X-Lovable-AIG-SDK": "vercel-ai-sdk"
		},
		fetch: runIdFetch.fetch
	});
	let failure = null;
	try {
		const text = await streamText({
			model: provider.responses("openai/gpt-6-astra"),
			instructions: system,
			prompt,
			abortSignal: request.signal,
			providerOptions: { openai: {
				forceReasoning: true,
				reasoningEffort: "low",
				reasoningSummary: "auto",
				store: false,
				include: ["reasoning.encrypted_content"]
			} },
			onError: ({ error }) => {
				const e = error;
				failure = {
					status: e.statusCode ?? 500,
					message: e.message ?? "AI request failed"
				};
			}
		}).text;
		if (failure) throw failure;
		if (body.mode === "draft_rfq") {
			const match = text.match(/\{[\s\S]*\}/);
			try {
				const parsed = JSON.parse(match ? match[0] : text);
				if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) throw new Error("Invalid draft");
				return { draft: Object.fromEntries(Object.entries(parsed).flatMap(([key, value]) => typeof value === "string" || typeof value === "number" || value === null ? [[key, value]] : [])) };
			} catch {
				setResponseStatus(502);
				throw new Error("AI returned an unreadable draft, please try again");
			}
		}
		return { analysis: text };
	} catch (error) {
		if (error instanceof Error && error.message === "AI returned an unreadable draft, please try again") throw error;
		const e = failure ?? error;
		const status = e.status ?? e.statusCode ?? 500;
		const message = status === 402 ? "AI credits have run out — add credits in Settings → Plans & credits" : status === 429 ? "AI is busy right now, please try again in a minute" : status === 403 ? e.message ?? "AI access is blocked for this workspace" : "AI request failed, please try again";
		setResponseStatus(status);
		throw new Error(message);
	}
});
//#endregion
export { procureAi_createServerFn_handler };
