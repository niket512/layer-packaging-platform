import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { lpHead } from "@/components/lp/lp-head";
import { captureAttribution } from "@/lib/attribution";

/**
 * Snaplogo Quote Studio for one factory, shown full screen at /lp/studio/<factory> (e.g. /lp/studio/kaveri).
 * The studio itself runs on its own host (quote-studio/ in this repo, deployed on Railway); this page frames it
 * and hands it the visit's first-touch attribution, so the studio's funnel data matches the website's.
 */
const STUDIO_ORIGIN: string = (import.meta.env["VITE_STUDIO_ORIGIN"] as string | undefined) || "https://studio.snaplogo.in";

const PASS: Record<string, string> = {           // site attribution key -> studio query param
  utm_source: "utm_source", utm_medium: "utm_medium", utm_campaign: "utm_campaign", utm_term: "utm_term",
  utm_content: "utm_content", gclid: "gclid", referrer: "ref", landing_page: "landing",
};

export const Route = createFileRoute("/lp/studio/$maker")({
  head: () => lpHead("Box studio | Snaplogo", "Design your box and see the price instantly. The factory confirms your quote."),
  component: StudioPage,
});

function StudioPage() {
  const { maker } = Route.useParams();
  const [src, setSrc] = useState<string | null>(null);

  useEffect(() => {                               // client only: attribution lives in this browser
    const slug = encodeURIComponent(maker.toLowerCase().replace(/[^a-z0-9-]/g, ""));
    const url = new URL(`/b/${slug}`, STUDIO_ORIGIN);
    let a: Record<string, string> = {};
    try { a = captureAttribution(); } catch { /* storage blocked: the studio still opens */ }
    for (const [key, param] of Object.entries(PASS)) if (a[key]) url.searchParams.set(param, a[key]);
    if (!url.searchParams.get("ref") && document.referrer) url.searchParams.set("ref", document.referrer.slice(0, 300));
    if (!url.searchParams.get("landing")) url.searchParams.set("landing", (location.pathname + location.search).slice(0, 300));
    url.searchParams.set("via", `lp/studio/${slug}`);
    const here = new URLSearchParams(location.search);
    if (here.get("internal") === "1") url.searchParams.set("internal", "1");   // our own testing stays out of the numbers
    setSrc(url.toString());
  }, [maker]);

  return (
    <main style={{ position: "fixed", inset: 0, background: "#f6f5f1" }}>
      {src ? (
        <iframe
          title="Snaplogo box studio"
          src={src}
          style={{ width: "100%", height: "100dvh", border: 0, display: "block" }}
          allow="camera; clipboard-write"
        />
      ) : null}
    </main>
  );
}
