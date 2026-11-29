import { createFileRoute } from "@tanstack/react-router";
import { LpLandingPage } from "@/components/lp/LpLandingPage";
import { lpHead } from "@/components/lp/lp-head";
import { lpMetaText } from "@/components/lp/lp-personalization";
import boxPhoto from "@/assets/snaplogo-box-photo.webp.asset.json";

export const Route = createFileRoute("/lp/a")({
  head: ({ match }) => { const meta = lpMetaText((match.search as Record<string, unknown>)["bt"]); return lpHead(meta.title, meta.description, boxPhoto.url, true); },
  component: () => <LpLandingPage version="a" />,
});