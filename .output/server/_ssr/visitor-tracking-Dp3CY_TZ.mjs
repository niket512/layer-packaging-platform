import { i as __toESM } from "../_runtime.mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
import { n as useLocation$1 } from "./router-compat-CAufiT0y.mjs";
import { a as scrollDepth, n as addDesign, o as trafficSource, r as addJourney, t as JOURNEY_FIELDS } from "./visitor-metrics-lPaoJkG6.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/visitor-tracking-Dp3CY_TZ.js
var import_react = /* @__PURE__ */ __toESM(require_react());
var KEY$1 = "snaplogo.attribution";
var PARAMS = {
	gclid: "gclid",
	gbraid: "gbraid",
	wbraid: "wbraid",
	campaignid: "campaign_id",
	utm_id: "campaign_id",
	campaign: "campaign_name",
	adgroupid: "ad_group_id",
	adgroup: "ad_group",
	keyword: "keyword",
	matchtype: "match_type",
	searchterm: "search_term",
	search_term: "search_term",
	network: "network",
	device: "ad_device",
	utm_source: "utm_source",
	utm_medium: "utm_medium",
	utm_campaign: "utm_campaign",
	utm_content: "utm_content",
	utm_term: "utm_term"
};
var AD_KEYS = [
	"gclid",
	"gbraid",
	"wbraid",
	"utm_source",
	"utm_medium",
	"utm_campaign",
	"campaign_id"
];
function attributionFromUrl(search, context) {
	const params = new URLSearchParams(search);
	const found = {};
	for (const [param, key] of Object.entries(PARAMS)) {
		const value = params.get(param)?.trim();
		if (value && !/[{}]/.test(value) && !found[key]) found[key] = value.slice(0, 200);
	}
	if (!found["keyword"] && found["utm_term"]) found["keyword"] = found["utm_term"];
	if (!Object.keys(found).some((key) => AD_KEYS.includes(key) || key === "keyword")) return null;
	return {
		...found,
		landing_page: context.landing.slice(0, 300),
		referrer: context.referrer.slice(0, 300),
		device: context.device,
		first_seen: context.now
	};
}
/** A new ad click replaces earlier attribution; plain internal or direct visits never overwrite it. */
function nextAttribution(saved, fromUrl, context, sameSite) {
	if (fromUrl) return fromUrl;
	if (saved) return saved;
	return {
		landing_page: context.landing.slice(0, 300),
		referrer: sameSite ? "" : context.referrer.slice(0, 300),
		device: context.device,
		first_seen: context.now
	};
}
function captureAttribution() {
	const context = {
		landing: location.pathname + location.search,
		referrer: document.referrer,
		device: window.innerWidth < 768 ? "mobile" : window.innerWidth < 1024 ? "tablet" : "desktop",
		now: (/* @__PURE__ */ new Date()).toISOString()
	};
	let saved = null;
	try {
		saved = JSON.parse(localStorage.getItem(KEY$1) ?? "null");
	} catch {}
	const sameSite = Boolean(document.referrer) && document.referrer.startsWith(location.origin);
	const next = nextAttribution(saved, attributionFromUrl(location.search, context), context, sameSite);
	try {
		localStorage.setItem(KEY$1, JSON.stringify(next));
	} catch {}
	return next;
}
function readAttribution() {
	try {
		return JSON.parse(localStorage.getItem(KEY$1) ?? "null");
	} catch {
		return null;
	}
}
var KEY = "snaplogo.visitor.session";
var trackedPath = (pathname) => [
	"/",
	"/request-form",
	"/sourcing",
	"/designs",
	"/designs/flexible-pouches",
	"/designs/corrugated-boxes",
	"/sourcing/corrugated-boxes",
	"/sourcing/flexible-pouches",
	"/sourcing/sachets",
	"/sourcing/mailer-boxes",
	"/sourcing/cosmetic-packaging"
].includes(pathname);
var session;
var timer;
var dirty = false;
var attributionSent = /* @__PURE__ */ new Set();
try {
	captureAttribution();
} catch {}
function current() {
	if (session && Date.now() - session.last < 18e5) return session;
	try {
		const saved = JSON.parse(sessionStorage.getItem(KEY) ?? "null");
		if (saved?.id && saved.token && saved.snapshot && Date.now() - saved.last < 18e5) session = saved;
		else session = void 0;
	} catch {
		session = void 0;
	}
	session ??= {
		id: crypto.randomUUID(),
		token: crypto.randomUUID(),
		last: Date.now(),
		snapshot: {
			device: window.innerWidth < 768 ? "mobile" : window.innerWidth < 1024 ? "tablet" : "desktop",
			source: trafficSource(location.search, document.referrer, location.origin),
			steps: {},
			scroll_depth: {},
			viewed_designs: [],
			opened_designs: [],
			selected_designs: [],
			journey: []
		}
	};
	return session;
}
function changed() {
	const active = current();
	active.last = Date.now();
	try {
		sessionStorage.setItem(KEY, JSON.stringify(active));
	} catch {}
	dirty = true;
	if (timer === void 0) timer = window.setTimeout(() => {
		timer = void 0;
		flushVisitorTracking();
	}, 1500);
}
async function flushVisitorTracking() {
	if (!dirty || !session) return;
	dirty = false;
	const revision = Date.now();
	try {
		if (!(await fetch(`${{
			"BASE_URL": "/",
			"DEV": false,
			"MODE": "production",
			"PROD": true,
			"SSR": true,
			"TSS_DEV_SERVER": "false",
			"TSS_DEV_SSR_STYLES_BASEPATH": "/",
			"TSS_DEV_SSR_STYLES_ENABLED": "true",
			"TSS_DISABLE_CSRF_MIDDLEWARE_WARNING": "false",
			"TSS_INLINE_CSS_ENABLED": "false",
			"TSS_ROUTER_BASEPATH": "",
			"TSS_SERVER_FN_BASE": "/_serverFn/",
			"VITE_LOVABLE_CONNECTOR_GOOGLE_MAPS_BROWSER_KEY": "AIzaSyBmvJph4LmrbtW7skeczzpBIyb9WWzFKo4",
			"VITE_LOVABLE_CONNECTOR_GOOGLE_MAPS_TRACKING_ID": "ba8e6e1c5074aad4b30333923137374d",
			"VITE_SUPABASE_PROJECT_ID": "hzuyphifvqlvthkglwpn",
			"VITE_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_U3075pNJOsxNTzNfxkp_Iw_qiKgBv3j",
			"VITE_SUPABASE_URL": "https://c--183821e8-8ea2-441b-a704-3bab9c0246e6-prod.lovable.cloud"
		}["VITE_SUPABASE_URL"]}/rest/v1/rpc/save_visitor_behaviour`, {
			method: "POST",
			keepalive: true,
			headers: {
				"Content-Type": "application/json",
				apikey: {
					"BASE_URL": "/",
					"DEV": false,
					"MODE": "production",
					"PROD": true,
					"SSR": true,
					"TSS_DEV_SERVER": "false",
					"TSS_DEV_SSR_STYLES_BASEPATH": "/",
					"TSS_DEV_SSR_STYLES_ENABLED": "true",
					"TSS_DISABLE_CSRF_MIDDLEWARE_WARNING": "false",
					"TSS_INLINE_CSS_ENABLED": "false",
					"TSS_ROUTER_BASEPATH": "",
					"TSS_SERVER_FN_BASE": "/_serverFn/",
					"VITE_LOVABLE_CONNECTOR_GOOGLE_MAPS_BROWSER_KEY": "AIzaSyBmvJph4LmrbtW7skeczzpBIyb9WWzFKo4",
					"VITE_LOVABLE_CONNECTOR_GOOGLE_MAPS_TRACKING_ID": "ba8e6e1c5074aad4b30333923137374d",
					"VITE_SUPABASE_PROJECT_ID": "hzuyphifvqlvthkglwpn",
					"VITE_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_U3075pNJOsxNTzNfxkp_Iw_qiKgBv3j",
					"VITE_SUPABASE_URL": "https://c--183821e8-8ea2-441b-a704-3bab9c0246e6-prod.lovable.cloud"
				}["VITE_SUPABASE_PUBLISHABLE_KEY"],
				Authorization: `Bearer ${{
					"BASE_URL": "/",
					"DEV": false,
					"MODE": "production",
					"PROD": true,
					"SSR": true,
					"TSS_DEV_SERVER": "false",
					"TSS_DEV_SSR_STYLES_BASEPATH": "/",
					"TSS_DEV_SSR_STYLES_ENABLED": "true",
					"TSS_DISABLE_CSRF_MIDDLEWARE_WARNING": "false",
					"TSS_INLINE_CSS_ENABLED": "false",
					"TSS_ROUTER_BASEPATH": "",
					"TSS_SERVER_FN_BASE": "/_serverFn/",
					"VITE_LOVABLE_CONNECTOR_GOOGLE_MAPS_BROWSER_KEY": "AIzaSyBmvJph4LmrbtW7skeczzpBIyb9WWzFKo4",
					"VITE_LOVABLE_CONNECTOR_GOOGLE_MAPS_TRACKING_ID": "ba8e6e1c5074aad4b30333923137374d",
					"VITE_SUPABASE_PROJECT_ID": "hzuyphifvqlvthkglwpn",
					"VITE_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_U3075pNJOsxNTzNfxkp_Iw_qiKgBv3j",
					"VITE_SUPABASE_URL": "https://c--183821e8-8ea2-441b-a704-3bab9c0246e6-prod.lovable.cloud"
				}["VITE_SUPABASE_PUBLISHABLE_KEY"]}`
			},
			body: JSON.stringify({
				_id: session.id,
				_token: session.token,
				_revision: revision,
				_snapshot: session.snapshot
			})
		})).ok) dirty = true;
		else if (!attributionSent.has(session.id)) {
			const attributionSession = session;
			attributionSent.add(attributionSession.id);
			if (!(await fetch(`${{
				"BASE_URL": "/",
				"DEV": false,
				"MODE": "production",
				"PROD": true,
				"SSR": true,
				"TSS_DEV_SERVER": "false",
				"TSS_DEV_SSR_STYLES_BASEPATH": "/",
				"TSS_DEV_SSR_STYLES_ENABLED": "true",
				"TSS_DISABLE_CSRF_MIDDLEWARE_WARNING": "false",
				"TSS_INLINE_CSS_ENABLED": "false",
				"TSS_ROUTER_BASEPATH": "",
				"TSS_SERVER_FN_BASE": "/_serverFn/",
				"VITE_LOVABLE_CONNECTOR_GOOGLE_MAPS_BROWSER_KEY": "AIzaSyBmvJph4LmrbtW7skeczzpBIyb9WWzFKo4",
				"VITE_LOVABLE_CONNECTOR_GOOGLE_MAPS_TRACKING_ID": "ba8e6e1c5074aad4b30333923137374d",
				"VITE_SUPABASE_PROJECT_ID": "hzuyphifvqlvthkglwpn",
				"VITE_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_U3075pNJOsxNTzNfxkp_Iw_qiKgBv3j",
				"VITE_SUPABASE_URL": "https://c--183821e8-8ea2-441b-a704-3bab9c0246e6-prod.lovable.cloud"
			}["VITE_SUPABASE_URL"]}/rest/v1/rpc/save_visitor_attribution`, {
				method: "POST",
				keepalive: true,
				headers: {
					"Content-Type": "application/json",
					apikey: {
						"BASE_URL": "/",
						"DEV": false,
						"MODE": "production",
						"PROD": true,
						"SSR": true,
						"TSS_DEV_SERVER": "false",
						"TSS_DEV_SSR_STYLES_BASEPATH": "/",
						"TSS_DEV_SSR_STYLES_ENABLED": "true",
						"TSS_DISABLE_CSRF_MIDDLEWARE_WARNING": "false",
						"TSS_INLINE_CSS_ENABLED": "false",
						"TSS_ROUTER_BASEPATH": "",
						"TSS_SERVER_FN_BASE": "/_serverFn/",
						"VITE_LOVABLE_CONNECTOR_GOOGLE_MAPS_BROWSER_KEY": "AIzaSyBmvJph4LmrbtW7skeczzpBIyb9WWzFKo4",
						"VITE_LOVABLE_CONNECTOR_GOOGLE_MAPS_TRACKING_ID": "ba8e6e1c5074aad4b30333923137374d",
						"VITE_SUPABASE_PROJECT_ID": "hzuyphifvqlvthkglwpn",
						"VITE_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_U3075pNJOsxNTzNfxkp_Iw_qiKgBv3j",
						"VITE_SUPABASE_URL": "https://c--183821e8-8ea2-441b-a704-3bab9c0246e6-prod.lovable.cloud"
					}["VITE_SUPABASE_PUBLISHABLE_KEY"],
					Authorization: `Bearer ${{
						"BASE_URL": "/",
						"DEV": false,
						"MODE": "production",
						"PROD": true,
						"SSR": true,
						"TSS_DEV_SERVER": "false",
						"TSS_DEV_SSR_STYLES_BASEPATH": "/",
						"TSS_DEV_SSR_STYLES_ENABLED": "true",
						"TSS_DISABLE_CSRF_MIDDLEWARE_WARNING": "false",
						"TSS_INLINE_CSS_ENABLED": "false",
						"TSS_ROUTER_BASEPATH": "",
						"TSS_SERVER_FN_BASE": "/_serverFn/",
						"VITE_LOVABLE_CONNECTOR_GOOGLE_MAPS_BROWSER_KEY": "AIzaSyBmvJph4LmrbtW7skeczzpBIyb9WWzFKo4",
						"VITE_LOVABLE_CONNECTOR_GOOGLE_MAPS_TRACKING_ID": "ba8e6e1c5074aad4b30333923137374d",
						"VITE_SUPABASE_PROJECT_ID": "hzuyphifvqlvthkglwpn",
						"VITE_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_U3075pNJOsxNTzNfxkp_Iw_qiKgBv3j",
						"VITE_SUPABASE_URL": "https://c--183821e8-8ea2-441b-a704-3bab9c0246e6-prod.lovable.cloud"
					}["VITE_SUPABASE_PUBLISHABLE_KEY"]}`
				},
				body: JSON.stringify({
					_id: attributionSession.id,
					_token: attributionSession.token,
					_attribution: captureAttribution()
				})
			}).catch(() => null))?.ok) {
				attributionSent.delete(attributionSession.id);
				dirty = true;
			}
		}
	} catch {
		dirty = true;
	}
}
function trackFunnel(step) {
	const active = current();
	if (active.snapshot.steps[step] !== void 0) return;
	active.snapshot.steps[step] = Date.now();
	trackJourney({
		kind: "funnel",
		step
	});
	changed();
	const target = window;
	target.dataLayer ??= [];
	target.dataLayer.push({
		event: "sourcing_funnel_step",
		step
	});
}
function trackJourney(event) {
	if (!trackedPath(location.pathname)) return;
	if (addJourney(current().snapshot, {
		...event,
		at: Date.now(),
		path: location.pathname
	})) changed();
}
function trackFormField(field, filled, step) {
	const known = JOURNEY_FIELDS.find((value) => value === field);
	if (known) trackJourney({
		kind: "field",
		field: known,
		filled,
		step: String(step + 1)
	});
}
function trackDesign(kind, id, context) {
	if (!/^[a-zA-Z0-9_-]{1,100}$/.test(id)) return;
	if (addDesign(current().snapshot, kind, id)) changed();
	trackJourney({
		kind,
		design: id,
		...context
	});
}
function currentVisitorSessionId() {
	try {
		return current().id;
	} catch {
		return null;
	}
}
function useVisitorTracking() {
	const { pathname } = useLocation$1();
	(0, import_react.useEffect)(() => {
		if (!trackedPath(pathname) || /^(app|manufacturers|makers)\./.test(location.hostname)) return;
		trackJourney({ kind: "page" });
		if (pathname === "/" || pathname === "/request-form" || pathname.startsWith("/sourcing")) trackFunnel("page_opened");
		else changed();
		const onScroll = () => {
			const active = current();
			const depth = scrollDepth(window.scrollY, document.documentElement.scrollHeight, window.innerHeight);
			if (depth > (active.snapshot.scroll_depth[pathname] ?? 0)) {
				active.snapshot.scroll_depth[pathname] = depth;
				changed();
			}
		};
		const onHide = () => {
			if (document.visibilityState === "hidden") flushVisitorTracking();
		};
		const retry = window.setInterval(() => void flushVisitorTracking(), 15e3);
		window.addEventListener("scroll", onScroll, { passive: true });
		window.addEventListener("pagehide", flushVisitorTracking);
		document.addEventListener("visibilitychange", onHide);
		return () => {
			window.removeEventListener("scroll", onScroll);
			window.removeEventListener("pagehide", flushVisitorTracking);
			document.removeEventListener("visibilitychange", onHide);
			window.clearInterval(retry);
			flushVisitorTracking();
		};
	}, [pathname]);
}
//#endregion
export { trackFormField as a, useVisitorTracking as c, trackDesign as i, flushVisitorTracking as n, trackFunnel as o, readAttribution as r, trackJourney as s, currentVisitorSessionId as t };
