import { createFileRoute } from "@tanstack/react-router";
import { LpLandingPage } from "@/components/lp/LpLandingPage";
import { lpHead } from "@/components/lp/lp-head";
import boxPhoto from "@/assets/snaplogo-box-photo.webp.asset.json";

export const Route = createFileRoute("/lp/b")({
  head: () => lpHead("Box Manufacturer Quotes — Version B | Snaplogo", "Choose a box type and compare manufacturer quotes on WhatsApp. Isolated Snaplogo landing-page review.", boxPhoto.url),
  component: () => <LpLandingPage version="b" />,
});