import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { lpHead } from "@/components/lp/lp-head";

/**
 * The box marketplace, full screen at /lp/boxes: say what you pack, get a recommended box and board with reasons,
 * pick a design and see which factories can make it. It runs on the Quote Studio host (quote-studio/web/find on the
 * quote-studio branch) and this page frames it, like /lp/studio/$maker. Demo factories only and nothing is sent, so
 * it stays noindex and records no lead or conversion.
 */
const STUDIO_ORIGIN: string = (import.meta.env["VITE_STUDIO_ORIGIN"] as string | undefined) || "https://studio.snaplogo.in";

export const Route = createFileRoute("/lp/boxes")({
  head: () => lpHead("Source your box | Snaplogo", "Say what you are packing. Get a box and board recommendation with reasons, and see which factories can make it."),
  component: BoxesPage,
});

function BoxesPage() {
  const [src, setSrc] = useState<string | null>(null);

  useEffect(() => {                               // client only, as the studio page does
    setSrc(new URL("/find/", STUDIO_ORIGIN).toString());
  }, []);

  return (
    <main style={{ position: "fixed", inset: 0, background: "#fff" }}>
      {src ? (
        <iframe title="Snaplogo box marketplace" src={src} style={{ width: "100%", height: "100dvh", border: 0, display: "block" }} />
      ) : null}
    </main>
  );
}
