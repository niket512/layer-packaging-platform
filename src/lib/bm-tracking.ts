import { useEffect } from "react";
import { isInternal, lpParams } from "./lp-tracking";
import { trafficSource } from "./visitor-metrics";

/**
 * Browsing events for /lp/box-makers: one visitor_behaviour row per tab session with landing_version "bm", written
 * through the same save_lp_behaviour RPC and event names as /lp/a and /lp/b, so its allowlist stays small.
 * It keeps its own session key, so a visit that moves on to /lp/a is not mixed into this page's rows.
 * Contact-free: only filter values, maker ids and actions are recorded, never what the buyer types.
 */
export type BmEventName = "page_view" | "first_interaction" | "scroll_depth" | "section_viewed" | "cta_click" | "box_selected" | "whatsapp_click" | "call_click" | "heartbeat" | "page_hidden" | "page_error";
type Props = Record<string, string | number | boolean>;
type Session = {
  id: string; token: string; internal: boolean; revision: number; device: "mobile" | "tablet" | "desktop"; source: string;
  steps: { page_opened?: number }; events: (Props & { name: BmEventName; t: number; v: "bm" })[]; perf: Record<string, number>; attribution: Record<string, string>;
};
const KEY = "snaplogo.bm.session";
const MAX = 1500;
let session: Session | undefined;
let timer: number | undefined;
let stopped = false;
let lastView = 0;

function current(): Session {
  if (!session) {
    try { const saved = JSON.parse(sessionStorage.getItem(KEY) ?? "null") as Session | null; if (saved?.id && saved.token) session = saved; } catch { /* fresh */ }
  }
  const params = lpParams();
  if (!session) {
    const w = window.innerWidth;
    session = { id: crypto.randomUUID(), token: crypto.randomUUID(), internal: false, revision: 0, device: w < 768 ? "mobile" : w < 1024 ? "tablet" : "desktop",
      source: trafficSource(location.search, document.referrer, location.origin), steps: {}, events: [], perf: {}, attribution: {} };
  }
  session.internal = session.internal || isInternal(params);
  session.attribution = { ...params, landing_page: (session.attribution["landing_page"] ?? location.pathname + location.search).slice(0, 300), referrer: (session.attribution["referrer"] ?? document.referrer).slice(0, 300) };
  return session;
}
const persist = () => { try { if (session) sessionStorage.setItem(KEY, JSON.stringify(session)); } catch { /* memory only */ } };
function schedule() { persist(); if (!stopped && timer === undefined) timer = window.setTimeout(() => { timer = undefined; void flushBm(); }, 1500); }

export async function flushBm() {
  if (!session || stopped) return;
  session.revision = Math.max(session.revision + 1, Date.now());
  persist();
  const s = session;
  try {
    const response = await fetch(`${import.meta.env["VITE_SUPABASE_URL"]}/rest/v1/rpc/save_lp_behaviour`, {
      method: "POST", keepalive: true,
      headers: { "Content-Type": "application/json", apikey: import.meta.env["VITE_SUPABASE_PUBLISHABLE_KEY"], Authorization: `Bearer ${import.meta.env["VITE_SUPABASE_PUBLISHABLE_KEY"]}` },
      body: JSON.stringify({ _id: s.id, _token: s.token, _revision: s.revision, _snapshot: { version: "bm", internal: s.internal, device: s.device, source: s.source, steps: s.steps, events: s.events.slice(-MAX), perf: s.perf, attribution: s.attribution } }),
    });
    /* A rejected snapshot (for example before the database accepts "bm") is not retried; server errors are. */
    if (response.status >= 400 && response.status < 500) stopped = true;
    else if (!response.ok) schedule();
  } catch { /* next flush retries */ }
}

export function bmTrack(name: BmEventName, props: Props = {}) {
  try {
    const s = current();
    if (s.events.length >= MAX) return;
    const clean: Props = {};
    for (const [k, v] of Object.entries(props)) clean[k] = typeof v === "string" ? v.slice(0, 80) : v;
    s.events.push({ ...clean, name, t: Date.now(), v: "bm" });
    schedule();
  } catch { /* tracking never blocks the page */ }
}

/** Page-level events: view, first interaction, scroll depth, heartbeat, leaving, script errors and speed. */
export function useBmTracking() {
  useEffect(() => {
    const s = current();
    const loaded = performance.now();
    if (Date.now() - lastView > 2000) bmTrack("page_view", { page: "/lp/box-makers" }); // effects run twice in dev
    lastView = Date.now();
    if (!s.steps.page_opened) s.steps.page_opened = Date.now();
    const observers: PerformanceObserver[] = [];
    const observe = (type: string, cb: (list: PerformanceObserverEntryList) => void) => { try { const o = new PerformanceObserver(cb); o.observe({ type, buffered: true }); observers.push(o); } catch { /* unsupported */ } };
    observe("paint", l => { for (const e of l.getEntries()) if (e.name === "first-contentful-paint") s.perf["fcp"] = Math.round(e.startTime); });
    observe("largest-contentful-paint", l => { const last = l.getEntries().at(-1); if (last) s.perf["lcp"] = Math.round(last.startTime); });
    let interacted = false;
    const onInteract = () => { if (interacted) return; interacted = true; bmTrack("first_interaction", { seconds: Math.round((performance.now() - loaded) / 100) / 10 }); };
    const marks = new Set<number>();
    const onScroll = () => {
      const h = document.documentElement.scrollHeight - window.innerHeight;
      const pct = h <= 0 ? 100 : Math.round((window.scrollY / h) * 100);
      for (const m of [25, 50, 75, 100]) if (pct >= m && !marks.has(m)) { marks.add(m); bmTrack("scroll_depth", { percent: m }); }
    };
    const beat = window.setInterval(() => { if (document.visibilityState === "visible") bmTrack("heartbeat", { seconds: Math.round((performance.now() - loaded) / 1000) }); }, 15000);
    const onHide = () => { if (document.visibilityState !== "hidden") return; bmTrack("page_hidden", { time_on_page: Math.round((performance.now() - loaded) / 1000) }); void flushBm(); };
    let errors = 0;
    const onError = (kind: string) => () => { if (errors++ < 10) bmTrack("page_error", { kind }); };
    const onJsError = onError("script"), onRejection = onError("promise");
    window.addEventListener("error", onJsError);
    window.addEventListener("unhandledrejection", onRejection);
    window.addEventListener("pointerdown", onInteract, { passive: true });
    window.addEventListener("keydown", onInteract);
    window.addEventListener("scroll", onScroll, { passive: true });
    document.addEventListener("visibilitychange", onHide);
    return () => {
      observers.forEach(o => o.disconnect()); window.clearInterval(beat);
      window.removeEventListener("error", onJsError); window.removeEventListener("unhandledrejection", onRejection);
      window.removeEventListener("pointerdown", onInteract); window.removeEventListener("keydown", onInteract);
      window.removeEventListener("scroll", onScroll); document.removeEventListener("visibilitychange", onHide);
      void flushBm();
    };
  }, []);
}
