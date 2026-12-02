import { i as __toESM } from "../_runtime.mjs";
import { u as performance_default } from "../_libs/h3-v2+rou3+srvx+unenv.mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
import { o as trafficSource } from "./visitor-metrics-lPaoJkG6.mjs";
import { t as PerformanceObserver } from "../_libs/unenv.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/lp-tracking-Dyj6bb6L.js
var import_react = /* @__PURE__ */ __toESM(require_react());
var KEY = "snaplogo.lp.session";
var PARAMS_KEY = "snaplogo.lp.params";
var KEPT = [
	"gclid",
	"gbraid",
	"wbraid",
	"kw",
	"mt",
	"net",
	"dev",
	"cmp",
	"adg",
	"ad",
	"test",
	"bt",
	"city"
];
var session;
var timer;
/** Ad/UTM params from the URL, merged over earlier ones from this session, so they survive to the thank-you page. */
function lpParams(search = typeof location === "undefined" ? "" : location.search) {
	let saved = {};
	try {
		saved = JSON.parse(sessionStorage.getItem(PARAMS_KEY) ?? "{}") ?? {};
	} catch {}
	const found = {};
	new URLSearchParams(search).forEach((value, key) => {
		if ((KEPT.includes(key) || key.startsWith("utm_")) && value.trim() && !/[{}]/.test(value)) found[key] = value.trim().slice(0, 200);
	});
	const next = Object.keys(found).length ? {
		...saved,
		...found
	} : saved;
	try {
		sessionStorage.setItem(PARAMS_KEY, JSON.stringify(next));
	} catch {}
	return next;
}
var isInternal = (params) => params["test"] === "1" || params["utm_source"]?.toLowerCase() === "internal";
var lpQuery = () => {
	const p = new URLSearchParams(lpParams()).toString();
	return p ? `?${p}` : "";
};
function current(version) {
	if (!session) try {
		const saved = JSON.parse(sessionStorage.getItem(KEY) ?? "null");
		if (saved?.id && saved.token) session = saved;
	} catch {}
	const params = lpParams();
	if (!session) {
		const w = window.innerWidth;
		session = {
			id: crypto.randomUUID(),
			token: crypto.randomUUID(),
			version: version ?? "a",
			internal: false,
			revision: 0,
			device: w < 768 ? "mobile" : w < 1024 ? "tablet" : "desktop",
			source: trafficSource(location.search, document.referrer, location.origin),
			steps: {},
			events: [],
			perf: {},
			attribution: {}
		};
	}
	session.internal = session.internal || isInternal(params);
	session.attribution = {
		...params,
		landing_page: (session.attribution["landing_page"] ?? location.pathname + location.search).slice(0, 300),
		referrer: (session.attribution["referrer"] ?? document.referrer).slice(0, 300)
	};
	return session;
}
function persist() {
	try {
		if (session) sessionStorage.setItem(KEY, JSON.stringify(session));
	} catch {}
}
function schedule() {
	persist();
	if (timer === void 0) timer = window.setTimeout(() => {
		timer = void 0;
		flushLp();
	}, 1500);
}
async function flushLp() {
	if (!session) return;
	session.revision = Math.max(session.revision + 1, Date.now());
	persist();
	const s = session;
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
		}["VITE_SUPABASE_URL"]}/rest/v1/rpc/save_lp_behaviour`, {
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
				_id: s.id,
				_token: s.token,
				_revision: s.revision,
				_snapshot: {
					version: s.version,
					internal: s.internal,
					device: s.device,
					source: s.source,
					steps: s.steps,
					events: s.events.slice(-1500),
					perf: s.perf,
					attribution: s.attribution
				}
			})
		})).ok) schedule();
	} catch {}
}
function lpTrack(name, props = {}) {
	try {
		const s = current();
		if (s.events.length >= 1500) return;
		s.events.push({
			...props,
			name,
			t: Date.now(),
			v: s.version
		});
		schedule();
	} catch {}
}
function lpStep(step) {
	try {
		const s = current();
		if (s.steps[step] === void 0) {
			s.steps[step] = Date.now();
			schedule();
		}
	} catch {}
}
var lpSessionId = () => {
	try {
		return current().id;
	} catch {
		return null;
	}
};
var lpSession = () => {
	try {
		return current();
	} catch {
		return null;
	}
};
/** Page-level events: view, first interaction, scroll depth, sections, heartbeat, hide, and web-vitals. */
function useLpTracking(version, page, lastStep) {
	(0, import_react.useEffect)(() => {
		const s = current(version);
		if (page !== "/lp/thanks") s.version = version;
		const loaded = performance_default.now();
		lpTrack("page_view", { page });
		lpStep("page_opened");
		const nav = performance_default.getEntriesByType("navigation")[0];
		if (nav) s.perf["ttfb"] = Math.round(nav.responseStart);
		const fcp = performance_default.getEntriesByName("first-contentful-paint")[0];
		if (fcp) s.perf["fcp"] = Math.round(fcp.startTime);
		const observers = [];
		const observe = (type, cb) => {
			try {
				const o = new PerformanceObserver(cb);
				o.observe({
					type,
					buffered: true
				});
				observers.push(o);
			} catch {}
		};
		observe("paint", (l) => {
			for (const e of l.getEntries()) if (e.name === "first-contentful-paint") s.perf["fcp"] = Math.round(e.startTime);
		});
		observe("largest-contentful-paint", (l) => {
			const last = l.getEntries().at(-1);
			if (last) s.perf["lcp"] = Math.round(last.startTime);
		});
		let cls = 0;
		observe("layout-shift", (l) => {
			for (const e of l.getEntries()) if (!e.hadRecentInput) cls += e.value;
			s.perf["cls"] = Math.round(cls * 1e3) / 1e3;
		});
		let interacted = false;
		const onInteract = () => {
			if (interacted) return;
			interacted = true;
			lpTrack("first_interaction", { seconds: Math.round((performance_default.now() - loaded) / 100) / 10 });
		};
		const marks = /* @__PURE__ */ new Set();
		const onScroll = () => {
			const h = document.documentElement.scrollHeight - window.innerHeight;
			const pct = h <= 0 ? 100 : Math.round(window.scrollY / h * 100);
			for (const m of [
				25,
				50,
				75,
				100
			]) if (pct >= m && !marks.has(m)) {
				marks.add(m);
				lpTrack("scroll_depth", { percent: m });
			}
		};
		const seen = /* @__PURE__ */ new Set();
		const io = new IntersectionObserver((entries) => {
			for (const e of entries) {
				const id = e.target.dataset["lpSection"];
				if (e.isIntersecting && id && !seen.has(id)) {
					seen.add(id);
					lpTrack("section_viewed", { section: id });
				}
			}
		}, { threshold: .3 });
		document.querySelectorAll("[data-lp-section]").forEach((el) => io.observe(el));
		const beat = window.setInterval(() => {
			if (document.visibilityState === "visible") lpTrack("heartbeat", { seconds: Math.round((performance_default.now() - loaded) / 1e3) });
		}, 15e3);
		const onHide = () => {
			if (document.visibilityState !== "hidden") return;
			lpTrack("page_hidden", {
				time_on_page: Math.round((performance_default.now() - loaded) / 1e3),
				last_step: lastStep()
			});
			flushLp();
		};
		let errors = 0;
		const onError = (kind) => () => {
			if (errors++ < 10) lpTrack("page_error", { kind });
		};
		const onJsError = onError("script"), onRejection = onError("promise");
		window.addEventListener("error", onJsError);
		window.addEventListener("unhandledrejection", onRejection);
		window.addEventListener("pointerdown", onInteract, { passive: true });
		window.addEventListener("keydown", onInteract);
		window.addEventListener("scroll", onScroll, { passive: true });
		document.addEventListener("visibilitychange", onHide);
		return () => {
			observers.forEach((o) => o.disconnect());
			io.disconnect();
			window.clearInterval(beat);
			window.removeEventListener("pointerdown", onInteract);
			window.removeEventListener("keydown", onInteract);
			window.removeEventListener("scroll", onScroll);
			document.removeEventListener("visibilitychange", onHide);
			window.removeEventListener("error", onJsError);
			window.removeEventListener("unhandledrejection", onRejection);
			flushLp();
		};
	}, [version, page]);
}
//#endregion
export { lpSessionId as a, useLpTracking as c, lpSession as i, lpParams as n, lpStep as o, lpQuery as r, lpTrack as s, flushLp as t };
