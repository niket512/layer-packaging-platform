import { c as setResponseStatus, n as getRequest } from "./request-response-B_saQ_Op.mjs";
import { l as createServerFn } from "./createServerFn-yTfeHp1H.mjs";
import { t as requireSupabaseAuth } from "./auth-middleware-TS2luttZ.mjs";
import { l as stringType, o as numberType, s as objectType, t as arrayType } from "../_libs/zod.mjs";
import { t as createServerRpc } from "./createServerRpc-D228ng_7.mjs";
import { n as getLovableAiGatewayRunId, t as createLovableAiGatewayRunIdFetch } from "./ai-gateway-run-id-CuIqYeOU.mjs";
import processModule from "node:process";
//#region node_modules/.nitro/vite/services/ssr/assets/extract-catalogue.functions-BK3NoCxJ.js
var SYSTEM = `You are a packaging-procurement data analyst. Convert the manufacturer catalogue pages into a structured product list with photo locations, ready to load into a supplier/SKU database.

METHOD
- First map the catalogue's visual grammar: the repeating "panel" unit (e.g. coloured header bar + product photo with item codes + code/capacity table), the section heading per page, and special pages (cover, company profile, spec table, colour chart, closures, pumps).
- Transcribe details EXACTLY as printed: per panel note the page, section heading, series/range name verbatim, panel notes (options, neck finishes per code, plug/wad options, weight variants, printing MOQs, "new" flags), then every item code with its capacity/size and unit as printed (ml / gm / oz; keep OFC vs nominal distinctions).
- Spec tables: read them carefully and join spec rows to items by item code within the matching series. Where codes differ (suffixes like (P), (FT), (C1), A/B variants) map explicitly; if there is no clear match, leave the detail blank — never guess.
- Closures / caps / pumps / accessories count as products too: code, name, neck diameter or finish, dosage, options.

QUALITY RULES
- Preserve codes, punctuation, units and tolerances verbatim; never reformat an item code.
- Every product carries a page reference. Flag inferences in the description. Add nothing the catalogue does not state (prices, MOQs, lead times, materials).
- One product per (panel x item code): an item shown in several series gets an entry in each (different application and photo); do not de-duplicate.

OUTPUT
ALWAYS fill "page" (a number) for every product — it is required to attach the product photo.
Reply with ONLY a JSON object, no markdown: {"products":[{"name","category","material","capacity","dimensions","moq","description","page","bbox"}]}.
- name: short buyer-facing product name including the series/range name and item code as printed, no customer brand names.
- category: e.g. "Bottle", "Jar", "Pouch", "Sachet", "Cap", "Closure", "Pump", "Box", "Label".
- material, capacity (with unit), dimensions, moq: strings or null if not stated. For rigid bottles/jars prefer capacity, neck finish, dimensions; for pouches prefer W x H x gusset and laminate structure.
- description: one sentence from catalogue facts only (options, neck finishes, "new" flags).
- page: 1-based PDF page number where the product's photo/drawing appears, or null.
- bbox: [x0, y0, x1, y1] tight box around that product's photo on that page, as fractions 0-1 of page width/height measured from the top-left corner, or null if no photo.
Only list products whose photo or drawing appears on these pages. Do NOT create products from spec/price tables or index pages; use such tables only to fill details. Never invent facts. Include at most 150 products.`;
var Body = objectType({
	uploadId: stringType().uuid(),
	text: stringType().max(26e4).optional(),
	images: arrayType(objectType({
		page: numberType().int().positive(),
		url: stringType().startsWith("data:image/jpeg;base64,").max(3e6)
	}).strict()).max(6).optional()
}).strict();
var num = (value) => {
	const number = Number(value);
	return value != null && value !== "" && isFinite(number) && number > 0 ? number : null;
};
var box = (value) => {
	if (!Array.isArray(value) || value.length !== 4) return null;
	const bounds = value.map((item) => Math.min(1, Math.max(0, Number(item))));
	if (bounds.some((item) => !isFinite(item)) || bounds[2] - bounds[0] < .02 || bounds[3] - bounds[1] < .02) return null;
	return bounds;
};
var str = (value, length) => typeof value === "string" && value.trim() ? value.trim().slice(0, length) : null;
var extractCatalogue_createServerFn_handler = createServerRpc({
	id: "d48d827af9139b71ed0cb791321cabb8d0f981b5cb82c314650eba154262403b",
	name: "extractCatalogue",
	filename: "src/lib/extract-catalogue.functions.ts"
}, (opts) => extractCatalogue.__executeServer(opts));
var extractCatalogue = createServerFn({ method: "POST" }).middleware([requireSupabaseAuth]).inputValidator(Body).handler(extractCatalogue_createServerFn_handler, async ({ data: body, context }) => {
	const { data: upload } = await context.supabase.from("catalogue_uploads").select("*").eq("id", body.uploadId).maybeSingle();
	if (!upload || upload.owner_id !== context.userId || !String(upload.file_path).startsWith(`${context.userId}/`) || String(upload.file_path).includes("..")) {
		setResponseStatus(404);
		throw new Error("Upload not found");
	}
	const { supabaseAdmin: admin } = await import("./client.server-KzwUIAkW.mjs");
	const fail = async (message, status) => {
		await admin.from("catalogue_uploads").update({
			status: "failed",
			error: message
		}).eq("id", body.uploadId);
		setResponseStatus(status);
		throw new Error(message);
	};
	const apiKey = processModule.env["LOVABLE_API_KEY"];
	if (!apiKey) await fail("AI is not configured", 500);
	await admin.from("catalogue_uploads").update({
		status: "processing",
		error: null
	}).eq("id", body.uploadId);
	const pageText = body.text?.trim() ? body.text : null;
	const pageImages = body.images?.length ? body.images : null;
	let content;
	if (pageImages) {
		content = [{
			type: "text",
			text: "Extract every product from these catalogue pages. Each picture is labelled with its page number; use it for \"page\" and give a tight bbox around each product's photo on that page."
		}];
		for (const image of pageImages) {
			content.push({
				type: "text",
				text: `Page ${image.page}:`
			});
			content.push({
				type: "image_url",
				image_url: { url: image.url }
			});
		}
	} else if (pageText) content = [{
		type: "text",
		text: `Extract every product from this catalogue. Its text is given page by page; use those page numbers. Pages showing more photos usually hold more products.\n${pageText}`
	}];
	else {
		const download = await admin.storage.from("catalogue-pdfs").download(upload.file_path);
		if (download.error) return fail("Could not read the PDF", 500);
		const file = download.data;
		if (!file) return fail("Could not read the PDF", 500);
		if (file.size > 8388608) return fail("This PDF has no readable text and is too large — try a smaller PDF", 413);
		const bytes = new Uint8Array(await file.arrayBuffer());
		let binary = "";
		for (let index = 0; index < bytes.length; index += 32768) binary += String.fromCharCode(...bytes.subarray(index, index + 32768));
		content = [{
			type: "text",
			text: "Extract every product from this catalogue."
		}, {
			type: "file",
			file: {
				filename: upload.file_name,
				file_data: `data:application/pdf;base64,${btoa(binary)}`
			}
		}];
	}
	const request = getRequest();
	const runIdFetch = createLovableAiGatewayRunIdFetch(getLovableAiGatewayRunId(request));
	let failure = null;
	let text = "";
	try {
		const response = await runIdFetch.fetch("https://ai.gateway.lovable.dev/v1/chat/completions", {
			method: "POST",
			headers: {
				Authorization: `Bearer ${apiKey}`,
				"Content-Type": "application/json"
			},
			body: JSON.stringify({
				model: "openai/gpt-6-astra",
				reasoning_effort: "low",
				response_format: { type: "json_object" },
				messages: [{
					role: "system",
					content: SYSTEM
				}, {
					role: "user",
					content
				}]
			}),
			signal: request.signal
		});
		if (!response.ok) failure = {
			status: response.status,
			message: (await response.text()).slice(0, 300)
		};
		else text = (await response.json()).choices?.[0]?.message?.content ?? "";
	} catch {
		failure = {
			status: 500,
			message: "AI request failed"
		};
	}
	if (failure) {
		const current = failure;
		await fail(current.status === 402 ? "AI credits have run out — add credits in Settings → Plans & credits" : current.status === 429 ? "AI is busy right now, please try again in a minute" : current.status === 403 ? current.message : "AI could not read this catalogue, please try again", current.status);
	}
	let items = [];
	try {
		const match = text.match(/\{[\s\S]*\}/);
		items = JSON.parse(match ? match[0] : text).products ?? [];
	} catch {
		await fail("AI returned an unreadable result, please try again", 502);
	}
	const rows = items.slice(0, 150).map((product) => ({
		store_id: upload.store_id,
		owner_id: context.userId,
		upload_id: body.uploadId,
		name: str(product["name"], 200) ?? "Untitled product",
		category: str(product["category"], 80),
		material: str(product["material"], 120),
		capacity: str(product["capacity"], 80),
		dimensions: str(product["dimensions"], 120),
		moq: str(product["moq"], 80),
		description: str(product["description"], 600),
		page: num(product["page"]) ? Math.round(num(product["page"])) : null,
		bbox: box(product["bbox"]),
		status: "draft"
	}));
	if (rows.length) {
		const { error } = await admin.from("market_products").insert(rows);
		if (error) await fail("Could not save products", 500);
	}
	await admin.from("catalogue_uploads").update({ status: "done" }).eq("id", body.uploadId);
	return { count: rows.length };
});
//#endregion
export { extractCatalogue_createServerFn_handler };
