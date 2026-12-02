//#region node_modules/.nitro/vite/services/ssr/assets/visitor-metrics-lPaoJkG6.js
var JOURNEY_FIELDS = [
	"family",
	"format",
	"quantity",
	"size",
	"printing",
	"material",
	"wall",
	"closure",
	"finishing",
	"delivery",
	"notes",
	"phone",
	"photos"
];
function addJourney(snapshot, event) {
	const events = snapshot.journey ??= [];
	if (events.length >= 1e3) return false;
	if (event.kind === "field" && [...events].reverse().find((e) => e.kind === "field" && e.field === event.field)?.filled === event.filled) return false;
	if (event.kind === "viewed" && events.some((e) => e.kind === "viewed" && e.design === event.design && e.position === event.position && e.family === event.family && e.category === event.category && e.path === event.path)) return false;
	events.push(event);
	return true;
}
function journeyFields(events) {
	const fields = /* @__PURE__ */ new Map();
	for (const e of events) if (e.kind === "field" && e.field) fields.set(e.field, e.filled === true);
	return [...fields].filter(([, filled]) => filled).map(([field]) => field);
}
function scrollDepth(top, height, viewport) {
	if (height <= viewport || top <= 0) return 0;
	return Math.min(100, Math.floor(top / (height - viewport) * 100));
}
function addDesign(snapshot, kind, id) {
	const key = `${kind}_designs`;
	if (!/^[a-zA-Z0-9_-]{1,100}$/.test(id) || snapshot[key].includes(id) || snapshot[key].length >= 1e3) return false;
	snapshot[key].push(id);
	return true;
}
function trafficSource(search, referrer, origin) {
	const params = new URLSearchParams(search);
	const medium = params.get("utm_medium")?.toLowerCase();
	if (params.has("gclid") || params.has("gbraid") || params.has("wbraid") || [
		"cpc",
		"ppc",
		"paidsearch"
	].includes(medium ?? "")) return "paid_search";
	if (medium === "email") return "email";
	if (medium?.includes("social")) return "social";
	if (medium || params.has("utm_source")) return "other_campaign";
	try {
		const url = new URL(referrer);
		if (url.origin === origin) return "direct";
		if (/(^|\.)(google\.[a-z.]+|bing\.com|duckduckgo\.com|yahoo\.com)$/.test(url.hostname)) return "organic_search";
		if (/(^|\.)(facebook\.com|instagram\.com|linkedin\.com|t\.co)$/.test(url.hostname)) return "social";
		return "referral";
	} catch {
		return "direct";
	}
}
//#endregion
export { scrollDepth as a, journeyFields as i, addDesign as n, trafficSource as o, addJourney as r, JOURNEY_FIELDS as t };
